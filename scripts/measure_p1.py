"""Measure the isolated P1 stack with cached images and synthetic inputs."""

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from typing import TypedDict
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-p", "resolvedesk-p1-1", "-f", str(ROOT / "compose.yaml")]
WAIT = [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "90"]
MONGO_URI = "mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true"


class Timing(TypedDict):
    """Time samples reported in milliseconds."""

    samples: int
    median_ms: float
    max_ms: float


def summary(samples: list[float]) -> Timing:
    return {
        "samples": len(samples),
        "median_ms": round(median(samples) * 1000, 2),
        "max_ms": round(max(samples) * 1000, 2),
    }


def run(*args: str) -> str:
    """Run one bounded setup or sampling command, with stdout reserved for data."""
    return subprocess.run(args, check=True, timeout=120, text=True, stdout=subprocess.PIPE).stdout


def rss_kib(pid: int) -> int:
    """Sample resident memory using the host process table."""
    return int(run("ps", "-o", "rss=", "-p", str(pid)).strip())


def service_rss() -> dict[str, int]:
    """Sample the two service processes inside their Linux containers."""
    find_rss = """
for process in /proc/[0-9]*; do
    if read -r name < "$process/comm" && [ "$name" = "$1" ]; then
        grep '^VmRSS:' "$process/status"
        exit
    fi
done
exit 1
"""
    result = {}
    for service, process in (("mongo", "mongod"), ("qdrant", "qdrant")):
        status = run(*COMPOSE, "exec", "-T", service, "sh", "-c", find_rss, "sh", process)
        result[service] = int(status.split()[1])
    return result


def measure_encoder(samples: int) -> dict[str, object]:
    """Measure one fresh CPU encoder process and its warm query timings."""
    baseline = rss_kib(os.getpid())
    started = perf_counter()
    from resolvedesk.adapters.encoder import load_cpu_encoder

    encoder = load_cpu_encoder()
    load_seconds = perf_counter() - started

    def embed_once() -> float:
        started = perf_counter()
        (vector,) = encoder.embed(["Is the receipt for the final ten units available?"])
        assert vector.shape == (384,)
        return perf_counter() - started

    first = embed_once()
    first_rss = rss_kib(os.getpid())
    warm = [embed_once() for _ in range(samples)]
    return {
        "baseline_rss_kib": baseline,
        "first_query_rss_kib": first_rss,
        "warm_rss_kib": rss_kib(os.getpid()),
        "load": summary([load_seconds]),
        "cold_query": summary([first]),
        "warm_queries": summary(warm),
    }


def measure_api(samples: int) -> dict[str, object]:
    """Measure loopback API time to readiness and serial warm readiness calls."""
    from httpx2 import Client, TransportError

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        fd = listener.fileno()
        started = perf_counter()
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "resolvedesk.api.app:create_app",
                "--factory",
                "--app-dir",
                str(ROOT / "backend/src"),
                "--fd",
                str(fd),
                "--no-access-log",
                "--log-level",
                "warning",
            ],
            pass_fds=(fd,),
            env={
                **os.environ,
                "RESOLVEDESK_ORIGIN": origin,
                "RESOLVEDESK_MONGO_URI": MONGO_URI,
                "RESOLVEDESK_MONGO_DATABASE": f"p1_measure_{uuid4().hex}",
            },
        )
        try:
            with Client(base_url=origin, trust_env=False, timeout=1) as client:
                while True:
                    if process.poll() is not None or perf_counter() - started > 15:
                        raise RuntimeError("The API did not reach readiness")
                    try:
                        if client.get("/health/ready").status_code == 200:
                            break
                    except TransportError:
                        pass
                    sleep(0.02)
                startup_s = perf_counter() - started
                cold_rss = rss_kib(process.pid)
                ready_samples = []
                for _ in range(samples):
                    before = perf_counter()
                    assert client.get("/health/ready").status_code == 200
                    ready_samples.append(perf_counter() - before)
                warm_rss = rss_kib(process.pid)
        finally:
            process.terminate()
            process.wait(timeout=10)
    return {
        "startup": summary([startup_s]),
        "warm_readiness": summary(ready_samples),
        "cold_rss_kib": cold_rss,
        "warm_rss_kib": warm_rss,
    }


def measure_checkpoint(samples: int) -> dict[str, object]:
    """Persist an interrupt, restart MongoDB, then time fresh and warm reads."""
    from langchain_core.runnables import RunnableConfig
    from langgraph.checkpoint.mongodb import MongoDBSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.graph.state import CompiledStateGraph
    from langgraph.types import interrupt
    from pydantic import BaseModel
    from pymongo import MongoClient

    class ProbeState(BaseModel):
        receipt: str

    def review(state: ProbeState) -> dict[str, str]:
        interrupt(state.receipt)
        return {}

    def graph(saver: MongoDBSaver) -> CompiledStateGraph:
        builder = StateGraph(ProbeState)
        builder.add_node("review", review)
        builder.add_edge(START, "review")
        builder.add_edge("review", END)
        return builder.compile(checkpointer=saver)

    database = f"p1_measure_{uuid4().hex}"
    config: RunnableConfig = {"configurable": {"thread_id": "synthetic-p1"}}
    try:
        with MongoClient(MONGO_URI, timeoutMS=5_000) as client:
            graph(MongoDBSaver(client, db_name=database)).invoke({"receipt": "GRN-77"}, config)
        restart = perf_counter()
        run(*COMPOSE, "restart", "mongo")
        run(*WAIT, "mongo")
        restart_s = perf_counter() - restart
        started = perf_counter()
        with MongoClient(MONGO_URI, timeoutMS=5_000) as client:
            compiled = graph(MongoDBSaver(client, db_name=database))
            restored = compiled.get_state(config)
            first_s = perf_counter() - started
            assert restored.values == {"receipt": "GRN-77"} and restored.next == ("review",)
            warm = []
            for _ in range(samples):
                before = perf_counter()
                assert compiled.get_state(config).values == {"receipt": "GRN-77"}
                warm.append(perf_counter() - before)
        return {
            "mongo_restart_to_ready": summary([restart_s]),
            "fresh_restore": summary([first_s]),
            "warm_restores": summary(warm),
        }
    finally:
        with MongoClient(MONGO_URI, timeoutMS=5_000) as client:
            client.drop_database(database)


def sample_warm_services() -> dict[str, int]:
    """Exercise one synthetic query before the warm Qdrant RSS sample."""
    from contextlib import closing

    from qdrant_client import QdrantClient, models

    name = f"p1_measure_{uuid4().hex}"
    vector = [1.0] + [0.0] * 383
    with closing(QdrantClient(url="http://127.0.0.1:6337", timeout=5)) as client:
        client.create_collection(
            name, vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE)
        )
        try:
            client.upsert(name, [models.PointStruct(id=1, vector=vector)], wait=True)
            assert client.query_points(name, query=vector, limit=1).points[0].id == 1
            return service_rss()
        finally:
            client.delete_collection(name)


def main() -> None:
    """Run the baseline and write one machine-readable report to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=20, choices=range(2, 101), metavar="2..100")
    parser.add_argument("--encoder-only", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.encoder_only:
        print(json.dumps(measure_encoder(options.samples)))
        return

    run(*COMPOSE, "stop", "mongo", "qdrant")
    start = perf_counter()
    run(*WAIT)
    stack_start = summary([perf_counter() - start])
    cold = service_rss()
    api = measure_api(options.samples)
    checkpoint = measure_checkpoint(options.samples)
    warm = sample_warm_services()
    encoder = json.loads(
        run(sys.executable, __file__, "--encoder-only", "--samples", str(options.samples))
    )
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "stack_startup": stack_start,
                "cold_service_rss_kib": cold,
                "warm_service_rss_kib": warm,
                "api": api,
                "checkpoint": checkpoint,
                "encoder": encoder,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
