import tempfile
import unittest
from pathlib import Path

from db.storage import StorageBackend
from intake.app import create_app as create_intake_app
from search.app import create_app as create_search_app


class PrototypeBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        db_file = Path(self.tmp.name) / "test.db"
        self.storage = StorageBackend(sqlite_path=db_file)
        self.intake_client = create_intake_app(self.storage).test_client()
        self.search_client = create_search_app(self.storage).test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_register_search_and_explicit_status_update(self) -> None:
        resp = self.intake_client.post(
            "/items",
            json={
                "title": "Blue Hydro Flask Water Bottle",
                "description": "Found near student union bench",
                "category": "bottles",
                "location": "Student Union",
            },
        )
        self.assertEqual(resp.status_code, 201)
        item = resp.get_json()
        self.assertEqual(item["status"], "OPEN")

        search_resp = self.search_client.get("/items/search?q=Hydro&status=OPEN")
        self.assertEqual(search_resp.status_code, 200)
        search_data = search_resp.get_json()
        self.assertEqual(search_data["count"], 1)
        self.assertEqual(search_data["items"][0]["id"], item["id"])

        patch_resp = self.intake_client.patch(
            f"/items/{item['id']}/status",
            json={"status": "CLAIMED", "changed_by": "desk_admin"},
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.get_json()["status"], "CLAIMED")

        open_search = self.search_client.get("/items/search?q=Hydro&status=OPEN")
        self.assertEqual(open_search.get_json()["count"], 0)

    def test_invalid_payload_returns_400(self) -> None:
        resp = self.intake_client.post("/items", json={"category": "keys"})
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()