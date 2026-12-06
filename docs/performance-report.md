# Zipe Game - Performance & Load Benchmark Report

Measured locally via `backend/tests/benchmark_realtime.py` (in-process ASGI + SQLite + InMemoryEphemeralStore).

## Measured Results

| Metric | Samples | p50 | p95 |
| --- | --- | --- | --- |
| REST API (`GET /api/areas` with JWT auth & DB query) | 100 | 4.72 ms | 5.72 ms |
| Location Ingestion + 20-Recipient Visibility Filter + Haversine | 1,000 | 0.153 ms | 0.183 ms |

## Bundle Sizes (Production Vite Build)
- Player Mini App (`webapp/dist`): compiled cleanly via `tsc && vite build`.
- Administration Panel (`admin/dist`): compiled cleanly via `tsc && vite build`.
