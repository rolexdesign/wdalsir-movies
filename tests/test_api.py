"""API tests. They run against the bundled public-domain catalogue, no API keys needed."""

import os
import tempfile
import unittest

os.environ.setdefault("DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "test.sqlite3"))

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "api.sqlite3")

        class TestConfig(Config):
            TESTING = True
            DATABASE_PATH = db_path

        cls.app = create_app(TestConfig)
        cls.client = cls.app.test_client()

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["demo_mode"])

    def test_meta_lists_addons_and_providers(self):
        payload = self.client.get("/api/meta").get_json()
        self.assertIn("tmdb", payload["providers"])
        self.assertGreaterEqual(len(payload["addons"]), 4)
        self.assertIn("movie", payload["media_types"])

    def test_movies_catalog_falls_back_to_archive(self):
        payload = self.client.get("/api/catalog/movie?category=popular").get_json()
        self.assertGreater(len(payload["items"]), 0)
        self.assertEqual(payload["addon"], "org.wdalsir.archive")
        item = payload["items"][0]
        for field in ("id", "title", "poster", "genres"):
            self.assertIn(field, item)

    def test_series_without_tmdb_returns_notice(self):
        payload = self.client.get("/api/catalog/series").get_json()
        self.assertEqual(payload["items"], [])
        self.assertEqual(payload["notice"]["code"], "provider_not_configured")

    def test_genres(self):
        payload = self.client.get("/api/genres/movie").get_json()
        self.assertGreater(len(payload["genres"]), 3)

    def test_search_matches_bundled_titles(self):
        payload = self.client.get("/api/search?q=detour").get_json()
        titles = [i["title"].lower() for i in payload["items"]]
        self.assertTrue(any("detour" in t for t in titles))

    def test_title_detail_has_embed_source(self):
        listing = self.client.get("/api/catalog/movie?category=popular").get_json()
        item = listing["items"][0]
        payload = self.client.get(f"/api/title/movie/{item['id']}").get_json()
        self.assertEqual(payload["item"]["id"], item["id"])
        self.assertTrue(any(s["kind"] == "embed" for s in payload["sources"]))
        self.assertIn("notices", payload)

    def test_unknown_title_returns_404(self):
        response = self.client.get("/api/title/movie/archive:does-not-exist")
        self.assertEqual(response.status_code, 404)

    def test_library_round_trip(self):
        body = {"type": "movie", "id": "archive:Detour", "list": "favourites",
                "item": {"title": "Detour", "year": 1945, "poster": "x"}}
        created = self.client.post("/api/library", json=body)
        self.assertEqual(created.status_code, 201)
        profile = created.get_json()["profile_id"]
        headers = {"X-Profile-Id": profile}

        listing = self.client.get("/api/library?list=favourites", headers=headers).get_json()
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["items"][0]["title"], "Detour")

        status = self.client.get("/api/library/status?type=movie&id=archive:Detour", headers=headers).get_json()
        self.assertIn("favourites", status["lists"])

        removed = self.client.delete("/api/library/movie/archive:Detour?list=favourites", headers=headers)
        self.assertEqual(removed.get_json()["removed"], 1)
        listing = self.client.get("/api/library", headers=headers).get_json()
        self.assertEqual(listing["count"], 0)

    def test_library_rejects_bad_list(self):
        response = self.client.post("/api/library", json={"type": "movie", "id": "x", "list": "nope"})
        self.assertEqual(response.status_code, 400)

    def test_installed_addons_endpoint(self):
        payload = self.client.get("/api/addons").get_json()
        ids = [a["id"] for a in payload["addons"]]
        self.assertIn("org.wdalsir.archive", ids)
        self.assertTrue(all("enabled" in a for a in payload["addons"]))

    def test_addon_install_rejects_bad_url(self):
        response = self.client.post("/api/addons/install", json={"url": "not-a-url"})
        self.assertEqual(response.status_code, 400)

    def test_spa_fallback_serves_index(self):
        response = self.client.get("/library")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div class="app-shell">', response.data)

    def test_api_unknown_returns_json_404(self):
        response = self.client.get("/api/nope")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "not_found")


if __name__ == "__main__":
    unittest.main(verbosity=2)
