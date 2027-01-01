# 006 · Synthetic staging and resource budget

Proposed · 1 January 2027 · [P1.4 and P6.3](../PLAN.md)

## Decision

Rehearse synthetic staging on a single Linux x86-64 host with 4 vCPUs and 8 GiB RAM. Run the API, a bounded worker, a transaction-capable MongoDB replica set and Qdrant on the same host. Use persistent database and vector volumes and keep storage endpoints private. Configure HTTPS, recovery, quotas and external smoke checks during P6.3 before opening any traffic. The private pilot keeps its separate environment and entry controls.

A sleeping host would need a persisted work strategy and measured wake delays. Independent managed services would reduce shared-host failure risk but add operational cost and network dependencies. The single-host option gives P6.3 a concrete capacity to rehearse. Host loss still requires a restore. The chosen staging class is a sizing hypothesis from an Apple Silicon development run. Measure it on the Linux candidate with representative input, concurrency, restart and cleanup before launch.

## Local evidence

One synthetic run on 1 January 2027 used an Apple M1 with 8 logical CPUs and 8 GiB RAM, macOS 27.3.1, Docker 28.0.4 ARM64 with 8 vCPUs and 5.79 GiB assigned, Compose 2.34.0, Python 3.13.15 and the [locked stack](../../README.md#dependency-choices). MiniLM used revision `d13954661f83248295ba75c1ed411eef3b7b936e` and two CPU threads. Images, named volumes and model files were already local.

| Timing | Median | Max | Samples |
| --- | ---: | ---: | ---: |
| Compose start from stopped services to healthy | 3,787.11 ms | 3,787.11 ms | 1 |
| New Uvicorn process to MongoDB-backed readiness | 1,676.63 ms | 1,676.63 ms | 1 |
| Warm API readiness request | 4.12 ms | 8.62 ms | 20 |
| MongoDB restart to healthy | 4,450.47 ms | 4,450.47 ms | 1 |
| Restore paused graph state with a fresh client and graph after restart | 23.46 ms | 23.46 ms | 1 |
| Read checkpoint state with a warm client and graph | 1.63 ms | 3.33 ms | 20 |
| Import and load MiniLM in a new process | 1,046.94 ms | 1,046.94 ms | 1 |
| First query embedding after model load | 7.87 ms | 7.87 ms | 1 |
| Warm query embedding | 2.56 ms | 3.18 ms | 20 |

| Process | First ready or first query RSS | Warm RSS |
| --- | ---: | ---: |
| MongoDB | 198,660 KiB | 197,916 KiB |
| Qdrant | 183,860 KiB | 217,352 KiB |
| Uvicorn | 65,792 KiB | 64,928 KiB |
| Encoder | 241,232 KiB | 241,232 KiB |

The fresh encoder process was 20,800 KiB before loading. RSS is a per-process snapshot from the host or the actual database daemon inside the container. Shared pages can appear in multiple processes, and these samples exclude OS and Docker VM overhead. Service readiness times include Compose health polling. The warm measurements are serial and use one synthetic checkpoint, one 384-dimensional Qdrant point, one short embedding query and the API readiness endpoint. This run does not size document parsing, larger indexes, concurrent sessions or provider workloads.

Reproduce from the repository root with the dedicated local services available. The script restarts those services, uses separate synthetic namespaces, then leaves the services running. Omit `HF_HUB_OFFLINE=1` if the pinned model is not cached.

```sh
PYTHONPATH=backend/src HF_HUB_OFFLINE=1 LANGSMITH_TRACING=false uv run --locked python scripts/measure_p1.py
```

## Admission budget

The enabled maximum remains **zero live provider attempts per session and zero per deployment per day**. Retain the [ADR 005 test envelope](005-synthetic-demo-scope.md#initial-resource-limits) for P3.4 rehearsal. A separately authorised synthetic provider route may allow at most 2 attempts per case revision, 6 per 24-hour demo session and 24 per deployment per UTC day, counting retries and timeouts. Keep one provider request in flight, 4,000 input tokens, 600 output tokens and a 20-second total deadline. The CPU-only baseline gives no evidence for increasing provider or parser limits. P2 and P6 exercise and remeasure parsing and staging before admission changes.
