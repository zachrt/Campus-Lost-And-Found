import logging
import os
import time
from typing import Any

from flask import Flask, jsonify, request

from db.storage import StorageBackend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] search-module: %(message)s",
)
logger = logging.getLogger("search")


def create_app(storage: StorageBackend | None = None) -> Flask:
    app = Flask(__name__)
    db = storage or StorageBackend()

    @app.get("/health")
    def health() -> Any:
        return jsonify({"service": "search", "status": "ok"}), 200

    @app.get("/items/search")
    def search_items() -> Any:
        start = time.perf_counter()
        query = request.args.get("q", "")
        category = request.args.get("category", "")
        location = request.args.get("location", "")
        status = request.args.get("status", "")

        try:
            limit = int(request.args.get("limit", "50"))
            offset = int(request.args.get("offset", "0"))
        except ValueError:
            return (
                jsonify({"error": "Query parameters 'limit' and 'offset' must be integers", "code": "BAD_QUERY_PARAM"}),
                400,
            )

        try:
            results = db.search_items(
                query=query,
                category=category,
                location=location,
                status=status,
                limit=limit,
                offset=offset,
            )
            elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
            logger.info(
                "Search q=%r category=%r status=%r count=%d latency_ms=%s",
                query,
                category,
                status,
                len(results),
                elapsed_ms,
            )
            return jsonify({"count": len(results), "latency_ms": elapsed_ms, "items": results}), 200
        except Exception as exc:
            logger.exception("Search query failed: %s", exc)
            return jsonify({"error": "Search execution error", "code": "SEARCH_ERROR"}), 500

    return app


if __name__ == "__main__":
    port = int(os.getenv("SEARCH_PORT", "5002"))
    flask_app = create_app()
    flask_app.run(host="0.0.0.0", port=port)