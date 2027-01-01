# ResolveDesk

ResolveDesk is designed to help suppliers investigate a disputed invoice, inspect the evidence and prepare a response for human review. The [delivery plan](docs/PLAN.md) tracks implementation.

## Local development

The P1.1 environment uses Python 3.13.15, uv, and Docker with Compose v2. The probes were verified on Apple Silicon. The locked ONNX Runtime wheel for macOS requires Apple Silicon and macOS 14 or later. Linux wheels are available for ARM64 and x86-64 with glibc 2.28 or later. The initial run downloads the pinned service images and the public encoder artifacts. The probes use synthetic data and run embeddings on the CPU.

From the repository root with Docker running:

```sh
uv sync --locked
uv run --locked pytest -v
```

Pytest starts the dedicated `resolvedesk-p1-1` Compose project and waits for both services to be healthy. It restarts MongoDB for the rollback and checkpoint probes and Qdrant for the vector probe. Avoid running the probes concurrently against the same Compose project. The first run downloads the encoder into the Hugging Face cache. Set `HF_HUB_OFFLINE=1` to reuse a complete cached snapshot.

| Local service | Endpoint | Persistent storage |
| --- | --- | --- |
| MongoDB 8.0.20 | `mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true` | `mongo-data` |
| Qdrant 1.16.3 | `http://127.0.0.1:6337` | `qdrant-data` |

The Compose health check initialises the single-node MongoDB replica set on its first start and waits for primary election. Both services bind published ports to loopback, run without authentication, and are for local synthetic use. Each probe gets its own database or collection and removes that data on teardown. The services stay running after the tests.

Check service health with `docker compose ps` and inspect startup with `docker compose logs mongo qdrant`. If either port is occupied, free it before running the probes. Run `docker compose down` to remove the local containers and network while retaining the named volumes.

## What the probes verify

- **MongoDB rollback.** PyMongo Async writes a synthetic case and event inside one transaction, aborts it, and checks that both writes are absent before and after restart. A committed control record survives.
- **LangGraph checkpoint restore.** A synthetic review pauses at an interrupt with a goods receipt reference. A freshly compiled graph and new MongoDB client restore the pending review and resume it to completion after MongoDB restarts.
- **Qdrant filtering.** FastEmbed produces 384-dimensional vectors on the CPU. After Qdrant restarts, an unfiltered query finds three closer distractors. The filtered query returns only the record in the requested tenant, case and index generation.

## Run the local API

From the repository root, install the locked environment and start MongoDB and the API.

```sh
uv sync --locked
docker compose up -d --wait mongo
uv run --locked uvicorn resolvedesk.api.app:create_app --factory --app-dir backend/src \
  --host 127.0.0.1 --port 8000 --log-config backend/logging.json --no-access-log
```

Open `http://127.0.0.1:8000/docs` to inspect the contract. The settings below are optional environment variables. The browser and API use the same origin.

| Variable | Local default |
| --- | --- |
| `RESOLVEDESK_ORIGIN` | `http://127.0.0.1:8000` |
| `RESOLVEDESK_MONGO_URI` | `mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true` |
| `RESOLVEDESK_MONGO_DATABASE` | `resolvedesk_demo` |
| `RESOLVEDESK_MONGO_TIMEOUT_MS` | `1500` |

Send `POST /v1/demo/sessions` with a JSON object `{}` and the configured `Origin`. Keep the issued cookie and the returned `csrf_token`. Send `POST /v1/cases` with the same origin, cookie, token in `X-CSRF-Token`, a fresh `Idempotency-Key` such as a UUID, and a body such as `{"scenario_id":"grn"}`. Reuse that key and body when retrying the same create. Fetch the returned `Location` with the same cookie. `GET /v1/me` returns expiry and the CSRF token for the current session. The cookie travels automatically in a same-origin browser. When using a separate HTTP client, use a separate cookie jar for each demo session.

An active second session gets `404 case_not_found` when it requests that location. A missing or expired session gets `401 session_required`. The case starts in `collecting` at evidence revision 0. [The API boundary contract](docs/architecture.md#implemented-api-boundary-p12) records the endpoints, settings and readiness behavior.

Run `uv run --locked pytest -v tests/integration/test_api_boundary.py` for the MongoDB-backed API checks.

### Run the case worker locally

With MongoDB running, apply the additive queue indexes before running the worker. Repeat `run-once` to process one due job at a time.

```sh
PYTHONPATH=backend/src uv run --locked python -m resolvedesk.worker migrate
PYTHONPATH=backend/src uv run --locked python -m resolvedesk.worker run-once
```

The worker uses the API's MongoDB settings. Case creation records the work even when the worker is stopped. The first job initialises the case record and appends a correlated event. Read the [durable command contract](docs/architecture.md#durable-case-creation-p13) for retry and recovery behavior.

## Quality checks and resource measurements

The read-only [GitHub Actions workflow](.github/workflows/quality.yml) runs these checks on Ubuntu 24.04 for pull requests and pushes to integration and release branches. The integration tests use the Docker replica set, Qdrant and local CPU MiniLM.

```sh
uv sync --locked
uv run --locked ruff format --check backend tests scripts
uv run --locked ruff check backend tests scripts
uv run --locked ty check backend tests scripts
uv run --locked pytest -q tests/unit
uv run --locked pytest -q tests/integration
```

The local Apple M1 run measured 3.79 seconds for Compose readiness, 2.56 ms median for a warm embedding, and 23.46 ms for fresh checkpoint recovery after MongoDB was healthy. The [resource report](docs/adr/006-synthetic-staging-budget.md) records RSS, measurement instructions, the proposed staging host and the zero live-call budget.

## Dependency choices

`uv.lock` pins the Python packages and `compose.yaml` pins both service images by digest.

| Components | Role | License |
| --- | --- | --- |
| FastAPI, Pydantic | API boundary and typed schemas | MIT |
| Uvicorn, HTTPX2 | Local ASGI server and HTTP integration test client | BSD-3-Clause for Uvicorn, BSD-3-Clause and MIT for HTTPX2 |
| PyMongo Async, MongoDB Community | Transaction client and replica-set storage | Apache-2.0 for the driver, [SSPL v1](https://www.mongodb.com/legal/licensing/community-edition) for the server |
| LangGraph, MongoDBSaver | Interrupts and durable execution checkpoints | MIT, including the [MongoDB adapter](https://github.com/langchain-ai/langchain-mongodb) |
| Qdrant, Qdrant client | Persistent filtered vector queries | [Apache-2.0](https://github.com/qdrant/qdrant) |
| FastEmbed, Hugging Face Hub, ONNX Runtime | Local CPU encoding and pinned model download | Apache-2.0 for FastEmbed and Hugging Face Hub, MIT for ONNX Runtime |
| Qdrant MiniLM ONNX model | English 384-dimensional encoder baseline | [Apache-2.0](https://huggingface.co/Qdrant/all-MiniLM-L6-v2-onnx/tree/d13954661f83248295ba75c1ed411eef3b7b936e) |
| ty | Locked development and CI type checker | [MIT](https://github.com/astral-sh/ty) |

The encoder and tokenizer are loaded from MiniLM revision `d13954661f83248295ba75c1ed411eef3b7b936e` using ONNX Runtime's CPU provider with two threads. The LangGraph probe uses the checkpointer's synchronous client. The transaction probe uses PyMongo Async.
