import logging
import os
from typing import Any, Dict

from flask import Flask, jsonify, request

from db.storage import ALLOWED_STATUSES, StorageBackend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] intake-module: %(message)s",
)
logger = logging.getLogger("intake")


def create_app(storage: StorageBackend | None = None) -> Flask:
    app = Flask(__name__)
    db = storage or StorageBackend()

    @app.get("/health")
    def health() -> Any:
        return jsonify({"service": "intake", "status": "ok"}), 200

    @app.get("/items/<item_id>")
    def get_item(item_id: str) -> Any:
        item = db.get_item(item_id)
        if not item:
            return jsonify({"error": "Item not found", "code": "ITEM_NOT_FOUND"}), 404
        return jsonify(item), 200

    @app.post("/items")
    def register_item() -> Any:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()
        if not title:
            logger.warning("Rejected item registration: missing title")
            return jsonify({"error": "Field 'title' is required", "code": "VALIDATION_ERROR"}), 400

        try:
            created = db.create_item(data)
            logger.info("Registered item id=%s status=%s", created["id"], created["status"])
            return jsonify(created), 201
        except ValueError as exc:
            logger.warning("Rejected item registration: %s", exc)
            return jsonify({"error": str(exc), "code": "INVALID_STATUS"}), 400
        except Exception as exc:
            logger.exception("Failed to register item: %s", exc)
            return jsonify({"error": "Internal error registering item", "code": "INTERNAL_ERROR"}), 500

    @app.patch("/items/<item_id>/status")
    def update_item_status(item_id: str) -> Any:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        new_status = str(data.get("status", "")).strip().upper()
        changed_by = str(data.get("changed_by", "campus_admin")).strip()
        enforce_transitions = bool(data.get("enforce_transitions", True))

        if not new_status or new_status not in ALLOWED_STATUSES:
            return (
                jsonify(
                    {
                        "error": f"Valid 'status' required ({sorted(ALLOWED_STATUSES)})",
                        "code": "INVALID_STATUS",
                    }
                ),
                400,
            )

        updated, err = db.update_status(
            item_id=item_id,
            new_status=new_status,
            changed_by=changed_by,
            enforce_transitions=enforce_transitions,
        )
        if err == "NOT_FOUND":
            return jsonify({"error": "Item not found", "code": "ITEM_NOT_FOUND"}), 404
        if err:
            return jsonify({"error": err, "code": "INVALID_TRANSITION"}), 409

        logger.info("Updated item id=%s -> status=%s by=%s", item_id, new_status, changed_by)
        return jsonify(updated), 200

    return app


if __name__ == "__main__":
    port = int(os.getenv("INTAKE_PORT", "5001"))
    flask_app = create_app()
    flask_app.run(host="0.0.0.0", port=port)