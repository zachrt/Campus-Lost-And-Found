import csv
import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = BASE_DIR / "data" / "lost_and_found.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

ALLOWED_STATUSES = {"OPEN", "MATCHED", "CLAIMED", "ARCHIVED"}
ALLOWED_TRANSITIONS = {
    "OPEN": {"MATCHED", "CLAIMED", "ARCHIVED"},
    "MATCHED": {"OPEN", "CLAIMED", "ARCHIVED"},
    "CLAIMED": {"ARCHIVED"},
    "ARCHIVED": {"OPEN"},
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StorageBackend:
    def __init__(self, database_url: Optional[str] = None, sqlite_path: Optional[Path] = None):
        self.database_url = database_url or os.getenv("DATABASE_URL")
        self.sqlite_path = Path(sqlite_path) if sqlite_path else Path(
            os.getenv("SQLITE_PATH", str(DEFAULT_SQLITE_PATH))
        )
        self.use_postgres = bool(self.database_url and self.database_url.startswith("postgres"))
        if self.use_postgres and psycopg is None:
            raise RuntimeError("DATABASE_URL is set to Postgres, but psycopg is not installed.")
        if not self.use_postgres:
            self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect_sqlite(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.sqlite_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _connect_pg(self):
        return psycopg.connect(self.database_url, row_factory=dict_row)

    def init_db(self) -> None:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        if self.use_postgres:
            pg_sql = schema_sql.replace(
                "audit_id INTEGER PRIMARY KEY AUTOINCREMENT",
                "audit_id SERIAL PRIMARY KEY",
            )
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    for stmt in [s.strip() for s in pg_sql.split(";") if s.strip()]:
                        cur.execute(stmt)
                conn.commit()
        else:
            with closing(self._connect_sqlite()) as conn:
                with conn:
                    conn.executescript(schema_sql)

    def create_item(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        item_id = str(payload.get("id") or uuid.uuid4())
        status = str(payload.get("status", "OPEN")).upper()
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid initial status '{status}'. Allowed: {sorted(ALLOWED_STATUSES)}")

        record = {
            "id": item_id,
            "title": str(payload["title"]).strip(),
            "description": str(payload.get("description", "")).strip(),
            "category": str(payload.get("category", "general")).strip().lower(),
            "location": str(payload.get("location", "unknown")).strip(),
            "status": status,
            "reported_by": str(payload.get("reported_by", "student")).strip(),
            "created_at": now,
            "updated_at": now,
        }

        if self.use_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO items (id, title, description, category, location, status, reported_by, created_at, updated_at)
                        VALUES (%(id)s, %(title)s, %(description)s, %(category)s, %(location)s, %(status)s, %(reported_by)s, %(created_at)s, %(updated_at)s)
                        """,
                        record,
                    )
                    cur.execute(
                        """
                        INSERT INTO status_audit_log (item_id, old_status, new_status, changed_by, changed_at)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (item_id, None, status, record["reported_by"], now),
                    )
                conn.commit()
        else:
            with closing(self._connect_sqlite()) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO items (id, title, description, category, location, status, reported_by, created_at, updated_at)
                        VALUES (:id, :title, :description, :category, :location, :status, :reported_by, :created_at, :updated_at)
                        """,
                        record,
                    )
                    conn.execute(
                        """
                        INSERT INTO status_audit_log (item_id, old_status, new_status, changed_by, changed_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (item_id, None, status, record["reported_by"], now),
                    )

        return record

    def get_item(self, item_id: str) -> Optional[Dict[str, Any]]:
        if self.use_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM items WHERE id = %s", (item_id,))
                    row = cur.fetchone()
                    return dict(row) if row else None
        else:
            with closing(self._connect_sqlite()) as conn:
                row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
                return dict(row) if row else None

    def update_status(
        self,
        item_id: str,
        new_status: str,
        changed_by: str = "admin",
        enforce_transitions: bool = True,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        target_status = str(new_status).upper().strip()
        if target_status not in ALLOWED_STATUSES:
            return None, f"Invalid status '{target_status}'. Allowed: {sorted(ALLOWED_STATUSES)}"

        existing = self.get_item(item_id)
        if not existing:
            return None, "NOT_FOUND"

        current_status = existing["status"]
        if current_status != target_status and enforce_transitions:
            allowed_next = ALLOWED_TRANSITIONS.get(current_status, set())
            if target_status not in allowed_next:
                return None, f"Transition from {current_status} to {target_status} is not permitted."

        now = utc_now_iso()
        if self.use_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE items SET status = %s, updated_at = %s WHERE id = %s",
                        (target_status, now, item_id),
                    )
                    cur.execute(
                        """
                        INSERT INTO status_audit_log (item_id, old_status, new_status, changed_by, changed_at)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (item_id, current_status, target_status, changed_by, now),
                    )
                conn.commit()
        else:
            with closing(self._connect_sqlite()) as conn:
                with conn:
                    conn.execute(
                        "UPDATE items SET status = ?, updated_at = ? WHERE id = ?",
                        (target_status, now, item_id),
                    )
                    conn.execute(
                        """
                        INSERT INTO status_audit_log (item_id, old_status, new_status, changed_by, changed_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (item_id, current_status, target_status, changed_by, now),
                    )

        return self.get_item(item_id), None

    def search_items(
        self,
        query: str = "",
        category: str = "",
        location: str = "",
        status: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        ph = "%s" if self.use_postgres else "?"

        if query.strip():
            like_val = f"%{query.strip().lower()}%"
            clauses.append(f"(LOWER(title) LIKE {ph} OR LOWER(description) LIKE {ph})")
            params.extend([like_val, like_val])

        if category.strip():
            clauses.append(f"LOWER(category) = {ph}")
            params.append(category.strip().lower())

        if location.strip():
            clauses.append(f"LOWER(location) LIKE {ph}")
            params.append(f"%{location.strip().lower()}%")

        if status.strip():
            clauses.append(f"UPPER(status) = {ph}")
            params.append(status.strip().upper())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM items {where_sql} ORDER BY created_at DESC LIMIT {ph} OFFSET {ph}"
        params.extend([max(1, min(limit, 500)), max(0, offset)])

        if self.use_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, params)
                    return [dict(r) for r in cur.fetchall()]
        else:
            with closing(self._connect_sqlite()) as conn:
                rows = conn.execute(sql, params).fetchall()
                return [dict(r) for r in rows]

    def bulk_load_csv(self, csv_path: Path) -> int:
        inserted = 0
        with open(csv_path, mode="r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                title = (
                    row.get("title")
                    or row.get("item_name")
                    or row.get("name")
                    or f"Synthetic Item #{idx + 1}"
                )
                description = row.get("description") or row.get("details") or ""
                category = row.get("category") or "general"
                location = row.get("location") or row.get("found_location") or "Campus Center"
                status = (row.get("status") or "OPEN").upper()
                if status not in ALLOWED_STATUSES:
                    status = "OPEN"

                item_id = str(row.get("id") or f"fixture-{idx + 1:05d}")
                if self.get_item(item_id) is None:
                    self.create_item(
                        {
                            "id": item_id,
                            "title": title,
                            "description": description,
                            "category": category,
                            "location": location,
                            "status": status,
                            "reported_by": "fixture_loader",
                        }
                    )
                    inserted += 1
        return inserted