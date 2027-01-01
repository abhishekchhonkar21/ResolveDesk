"""Exercise the P1.1 contracts against the real local Compose services."""

import asyncio
import subprocess
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

import pytest
from fastembed import TextEmbedding
from huggingface_hub import snapshot_download
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pymongo import AsyncMongoClient, MongoClient
from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = [
    "docker",
    "compose",
    "--project-name",
    "resolvedesk-p1-1",
    "-f",
    str(ROOT / "compose.yaml"),
]
MONGO_URI = "mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true"
QDRANT_URL = "http://127.0.0.1:6337"
MODEL_REVISION = "d13954661f83248295ba75c1ed411eef3b7b936e"


@pytest.fixture(scope="module", autouse=True)
def local_services() -> None:
    """Require both services to become healthy before running probes."""
    subprocess.run(
        [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "90"], check=True, timeout=120
    )


def restart_service(service: str) -> None:
    """Restart one container and wait for its service health check."""
    subprocess.run([*COMPOSE, "restart", service], check=True, timeout=45)
    subprocess.run(
        [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "90", service],
        check=True,
        timeout=120,
    )


@pytest.fixture
def mongo_database() -> Iterator[str]:
    name = f"p1_1_{uuid4().hex}"
    try:
        yield name
    finally:
        with MongoClient(MONGO_URI, timeoutMS=10_000) as client:
            client.drop_database(name)


class AbortProbe(Exception):
    """Abort the test transaction after both writes complete."""


def test_mongodb_rollback_survives_restart(mongo_database: str) -> None:
    async def abort_writes() -> None:
        async with AsyncMongoClient(MONGO_URI, timeoutMS=10_000) as client:
            db = client[mongo_database]
            await db.cases.insert_one({"_id": "committed"})
            await db.create_collection("events")
            with pytest.raises(AbortProbe):
                async with (
                    client.start_session() as session,
                    await session.start_transaction(),
                ):
                    await db.cases.insert_one({"_id": "aborted"}, session=session)
                    await db.events.insert_one({"_id": "aborted"}, session=session)
                    assert await db.events.find_one({"_id": "aborted"}, session=session)
                    raise AbortProbe

    async def assert_state() -> None:
        async with AsyncMongoClient(MONGO_URI, timeoutMS=10_000) as client:
            db = client[mongo_database]
            assert await db.cases.find_one({"_id": "committed"})
            assert await db.cases.find_one({"_id": "aborted"}) is None
            assert await db.events.find_one({"_id": "aborted"}) is None

    asyncio.run(abort_writes())
    asyncio.run(assert_state())
    restart_service("mongo")
    asyncio.run(assert_state())


class ReviewState(TypedDict, total=False):
    receipt: str
    decision: str


def review(state: ReviewState) -> ReviewState:
    """Pause with the receipt reference and record the test decision on resume."""
    return {"decision": interrupt({"receipt": state["receipt"]})}


def review_graph(checkpointer: MongoDBSaver) -> CompiledStateGraph:
    """Compile the smallest graph that can persist and resume a review."""
    graph = StateGraph(ReviewState)
    graph.add_node("review", review)
    graph.add_edge(START, "review")
    graph.add_edge("review", END)
    return graph.compile(checkpointer=checkpointer)


def test_langgraph_restores_and_resumes_checkpoint_after_restart(mongo_database: str) -> None:
    config = {"configurable": {"thread_id": "synthetic-review"}}
    with MongoClient(MONGO_URI, timeoutMS=10_000) as client:
        saver = MongoDBSaver(client, db_name=mongo_database)
        graph = review_graph(saver)
        graph.invoke({"receipt": "GRN-77"}, config)
        assert graph.get_state(config).interrupts[0].value == {"receipt": "GRN-77"}

    restart_service("mongo")

    with MongoClient(MONGO_URI, timeoutMS=10_000) as client:
        saver = MongoDBSaver(client, db_name=mongo_database)
        graph = review_graph(saver)
        snapshot = graph.get_state(config)
        assert snapshot.values == {"receipt": "GRN-77"}
        assert snapshot.next == ("review",)
        graph.invoke(Command(resume="approved"), config)
        finished = graph.get_state(config)
        assert finished.values == {"receipt": "GRN-77", "decision": "approved"}
        assert finished.next == ()


@pytest.fixture(scope="module")
def vectors() -> tuple[list[float], list[float]]:
    snapshot = snapshot_download(
        repo_id="Qdrant/all-MiniLM-L6-v2-onnx",
        revision=MODEL_REVISION,
        allow_patterns=["*.json", "model.onnx"],
        token=False,
        etag_timeout=15,
    )
    encoder = TextEmbedding(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        specific_model_path=snapshot,
        local_files_only=True,
        providers=["CPUExecutionProvider"],
        threads=2,
    )
    query, evidence = encoder.embed(
        [
            "Missing goods receipt note",
            "The receiving team is still inspecting the final ten units.",
        ]
    )
    assert query.shape == evidence.shape == (384,)
    return query.tolist(), evidence.tolist()


@pytest.fixture
def qdrant_collection() -> Iterator[str]:
    collection = f"p1_1_retrieval_{uuid4().hex}"
    with closing(QdrantClient(url=QDRANT_URL, timeout=10)) as client:
        client.create_collection(
            collection_name=collection,
            vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
        )
    try:
        yield collection
    finally:
        with closing(QdrantClient(url=QDRANT_URL, timeout=10)) as client:
            client.delete_collection(collection_name=collection)


def test_qdrant_filtered_vector_query_survives_restart(
    qdrant_collection: str, vectors: tuple[list[float], list[float]]
) -> None:
    query, evidence = vectors
    scope = {"tenant_id": "tenant-a", "case_id": "case-a", "generation": "active"}
    distractors = [
        {**scope, "tenant_id": "tenant-b"},
        {**scope, "case_id": "case-b"},
        {**scope, "generation": "superseded"},
    ]
    with closing(QdrantClient(url=QDRANT_URL, timeout=10)) as client:
        for field in scope:
            client.create_payload_index(
                qdrant_collection, field, field_schema=models.PayloadSchemaType.KEYWORD, wait=True
            )
        client.upsert(
            qdrant_collection,
            [
                models.PointStruct(id=1, vector=evidence, payload=scope),
                *(
                    models.PointStruct(id=index, vector=query, payload=payload)
                    for index, payload in enumerate(distractors, start=2)
                ),
            ],
            wait=True,
        )

    restart_service("qdrant")

    with closing(QdrantClient(url=QDRANT_URL, timeout=10)) as client:
        unfiltered = client.query_points(qdrant_collection, query=query, limit=3).points
        assert {point.id for point in unfiltered} == {2, 3, 4}
        filtered = client.query_points(
            qdrant_collection,
            query=query,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(key=field, match=models.MatchValue(value=value))
                    for field, value in scope.items()
                ],
            ),
            limit=4,
            with_payload=True,
        ).points
        assert [point.id for point in filtered] == [1]
        assert filtered[0].payload == scope
