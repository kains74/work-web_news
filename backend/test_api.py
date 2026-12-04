import os
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
import storage
from main import app

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previous_dir = storage.DATA_DIR
        storage.DATA_DIR = Path(self.tmp.name)
        os.environ["ADMIN_PASSWORD"] = "test-admin"
        os.environ["USER_PASSWORD"] = "test-user"
        self.admin, self.user = TestClient(app), TestClient(app)
    def tearDown(self):
        self.admin.close()
        self.user.close()
        storage.DATA_DIR = self.previous_dir
        self.tmp.cleanup()
    def login(self, client, name, password):
        csrf = client.get("/api/session").json()["csrf"]
        res = client.post("/api/login", json={"login": name, "password": password}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(res.status_code, 200)
        return res.json()
    def test_roles_dates_publication_and_sources(self):
        self.assertEqual(self.user.get("/api/news").status_code, 401)
        u = self.login(self.user, "User", "test-user")
        a = self.login(self.admin, "Admin", "test-admin")
        day = a["today"]
        self.assertEqual(self.user.get("/api/sources").status_code, 403)
        self.assertEqual(self.user.get("/api/news", params={"include_unpublished": True}).status_code, 403)
        all_news = self.admin.get("/api/news", params={"date": day, "include_unpublished": True}).json()["items"]
        self.assertEqual(len(all_news), 8)
        pending = next(n for n in all_news if n["status"] == "pending")
        route = f"/api/news/{pending['id']}/status"
        payload = {"date": day, "operation": "publish"}
        self.assertEqual(self.user.post(route, json=payload, headers={"X-CSRF-Token": u["csrf"]}).status_code, 403)
        self.assertEqual(self.admin.post(route, json=payload).status_code, 403)
        h = {"X-CSRF-Token": a["csrf"]}
        self.assertEqual(self.admin.post(route, json=payload, headers=h).status_code, 200)
        self.assertEqual(self.admin.post(route, json=payload, headers=h).status_code, 409)
        self.assertIn(pending["id"], [n["id"] for n in self.user.get("/api/news", params={"date": day}).json()["items"]])
        self.assertEqual(self.admin.post(route, json={"date": day, "operation": "withdraw"}, headers=h).status_code, 200)
        self.assertNotIn(pending["id"], [n["id"] for n in self.user.get("/api/news", params={"date": day}).json()["items"]])
        self.assertEqual(self.user.get("/api/news", params={"date": "2000-01-01"}).json()["items"], [])
        self.assertEqual(self.admin.post("/api/sources/1/status", json={"enabled": False}, headers=h).status_code, 200)
        self.assertFalse(self.admin.get("/api/sources").json()["items"][0]["enabled"])
        self.assertEqual(self.admin.post("/api/logout", json={}, headers=h).status_code, 200)
        self.assertEqual(self.admin.get("/api/sources").status_code, 401)
if __name__ == "__main__":
    unittest.main()
