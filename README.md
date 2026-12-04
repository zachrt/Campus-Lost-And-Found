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

- **Python 3** (with `pip` and `unittest`)
- **Node.js** (with `npm`)

### 2. Install Python Dependencies

From the repository root, install Flask:

```bash
pip install flask
```

_(Optional)_ Only if connecting to PostgreSQL instead of using the default local SQLite database, also install `psycopg`:

```bash
pip install "psycopg[binary]"
```

### 3. Install Node.js Dependencies (API Gateway)

From the repository root, install dependencies for `gateway/`:

```bash
npm --prefix gateway ci || npm --prefix gateway install
```

---

## Validate, Load Data, and Collect Metrics

Run all commands below from the repository root (`Campus-Lost-And-Found/`):

### 1. Run Unit and Boundary Tests

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```

### 2. Load Synthetic Fixtures

Load `synthetic_items.csv` into the database (or pass `--generate-if-missing` to generate fixture data first if the CSV is absent):

```bash
PYTHONPATH=. python scripts/load_fixtures.py --generate-if-missing
```

### 3. Collect Baseline AST & LOC Metrics

```bash
PYTHONPATH=. python scripts/ast_metrics.py
```

### 4. Run Latency & Throughput Benchmarks

```bash
PYTHONPATH=. python scripts/benchmark.py --iterations 50
```

---

## GitHub Actions CI & Repository Hygiene

- **Automated CI Workflow (`.github/workflows/ci.yml`)**: Runs on `push` and `pull_request` events in GitHub Actions to install Python and Node dependencies, run unit and boundary tests, load synthetic fixtures, and output AST and benchmark metrics in the **Actions** tab.
- **Repository Exclusions (`.gitignore`)**: Keeps local SQLite files (`data/*.db`), `node_modules/`, `gateway/node_modules/`, and Python caches (`__pycache__/`) out of version control while letting CI generate fresh data and caches on each run.
- **CI vs. Local Execution**: GitHub Actions runs automated CI checks and metric scripts on ephemeral runners on every push/PR, while live interactive API testing and demos are run locally.

---

## Run the Services Locally

Start each module in its own terminal from the repository root:

```bash
# Terminal 1: Intake Module (default port 5001)
PYTHONPATH=. python intake/app.py
```

```bash
# Terminal 2: Search Module (default port 5002)
PYTHONPATH=. python search/app.py
```

```bash
# Terminal 3: API Gateway (default port 3000)
node gateway/server.js
```

### Live Local API Smoke Test (Through Gateway on Port 3000)

With all three services running, test item registration (`POST`), text search (`GET`), and explicit status updates (`PATCH`) through `http://127.0.0.1:3000`:

```bash
# 1. Register a found item (201 Created)
curl -s -X POST [http://127.0.0.1:3000/api/items](http://127.0.0.1:3000/api/items) \
  -H "Content-Type: application/json" \
  -d '{"title":"Blue Hydro Flask","description":"Stainless bottle with stickers","category":"Bottle","location":"Library 2nd Floor","status":"OPEN"}'
```

```bash
# 2. Search items by keyword and status (200 OK)
curl -s "[http://127.0.0.1:3000/api/items/search?q=Hydro&status=OPEN](http://127.0.0.1:3000/api/items/search?q=Hydro&status=OPEN)"
```

```bash
# 3. Explicitly update item status (replace <ITEM_ID> with the id returned above)
curl -s -X PATCH [http://127.0.0.1:3000/api/items/](http://127.0.0.1:3000/api/items/)<ITEM_ID>/status \
  -H "Content-Type: application/json" \
  -d '{"status":"CLAIMED","updated_by":"desk_admin"}'
```

### Optional Environment Variables

- `DATABASE_URL`: Set to a `postgres://` or `postgresql://` connection string to use PostgreSQL instead of SQLite.
- `SQLITE_PATH`: Override the default SQLite path (`data/lost_and_found.db`).
- `INTAKE_PORT`: Override the Intake service port (default `5001`).
- `SEARCH_PORT`: Override the Search service port (default `5002`).
- `GATEWAY_PORT`, `INTAKE_URL`, `SEARCH_URL`: Configure API Gateway port and upstream module URLs (defaults `3000`, `http://127.0.0.1:5001`, and `http://127.0.0.1:5002`).
