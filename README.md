# Campus Lost-and-Found System — Phase 3 Prototype

Runnable modular prototype for the Campus Lost-and-Found System aligned with the Phase 2 architecture and scope cap (**basic text-based search** and **explicit status updates**, without automated fuzzy matching).

---

## Architecture & Modules

- **API Gateway (`gateway/server.js`)**: Node.js/Express HTTP gateway routing `/api/items`, `/api/items/:id`, `/api/items/:id/status`, and `/api/items/search` with request logging, request timeouts, and standardized error responses.
- **Intake Module (`intake/app.py`)**: Python/Flask service handling item registration (`POST /items`), item lookup (`GET /items/<id>`), and explicit status updates (`PATCH /items/<id>/status`) across `OPEN`, `MATCHED`, `CLAIMED`, and `ARCHIVED`.
- **Search Module (`search/app.py`)**: Python/Flask service providing basic text, category, location, and status filtering (`GET /items/search`) with latency measurement.
- **Persistence Layer (`db/schema.sql`, `db/storage.py`)**: Relational schema and storage backend supporting PostgreSQL when `DATABASE_URL` is set, and defaulting to a local SQLite database (`data/lost_and_found.db`) when unset.
- **Evaluation & Fixture Scripts (`scripts/`, `tests/`)**: Scripts to load synthetic fixtures (`load_fixtures.py`), run multi-iteration latency/throughput benchmarks (`benchmark.py`), inspect AST metrics and code LOC (`ast_metrics.py`), and run boundary/integration tests (`test_prototype.py`).

---

## Setup After Cloning

### 1. Prerequisites

- **Python 3.15** (latest stable release; with `pip`)
- **Node.js 26** (latest LTS release, `26.14.0`; with `npm`)

### 2. Install Python Dependencies

From the cloned repository root, install Flask:

```text
pip install flask
```
