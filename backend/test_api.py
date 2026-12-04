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
        os.environ["SERVER_ADMIN_PASSWORD"] = "test-server-admin-long"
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
        self.assertEqual(self.admin.post("/api/sources/1/status", json={"enabled": False, "details": "Тестовое отключение"}, headers=h).status_code, 200)
        self.assertFalse(self.admin.get("/api/sources").json()["items"][0]["enabled"])
        self.assertEqual(self.admin.post("/api/logout", json={}, headers=h).status_code, 200)
        self.assertEqual(self.admin.get("/api/sources").status_code, 401)
    def test_users_favorites_and_server_role(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        self.assertEqual(self.user.get("/api/users").status_code, 403)
        self.assertEqual(self.admin.get("/api/server/update").status_code, 403)
        self.assertEqual(self.admin.post("/api/server/update", json={}, headers=ah).status_code, 403)
        self.assertEqual(self.admin.post("/api/users", json={"login":"other-server","role":"ServerAdmin","password":"password-long-123"}, headers=ah).status_code, 403)
        created = self.admin.post("/api/users", json={"login":"reader","role":"User","password":"password-long-123"}, headers=ah)
        self.assertEqual(created.status_code, 200)
        self.assertNotIn("password_hash", created.json()["item"])
        items = self.user.get("/api/news").json()["items"]
        news_id = items[0]["id"]
        self.assertEqual(self.user.post(f"/api/favorites/{news_id}",json={"enabled":True},headers=uh).status_code,200)
        self.assertEqual([n["id"] for n in self.user.get("/api/favorites").json()["items"]],[news_id])
        self.assertEqual(self.admin.get("/api/favorites").json()["items"],[])
        self.assertEqual(self.user.post(f"/api/favorites/{news_id}",json={"enabled":False},headers=uh).status_code,200)
        self.assertEqual(self.user.get("/api/favorites").json()["items"],[])
        user_id=u["user"]["id"]
        self.assertEqual(self.admin.post(f"/api/users/{user_id}",json={"role":"User","enabled":False},headers=ah).status_code,200)
        self.assertEqual(self.user.get("/api/news").status_code,401)
        with TestClient(app) as server:
            s=self.login(server,"ServerAdmin","test-server-admin-long")
            self.assertEqual(server.get("/api/server/update").status_code,200)
            self.assertEqual(server.post(f"/api/users/{s['user']['id']}",json={"role":"User","enabled":True},headers={"X-CSRF-Token":s["csrf"]}).status_code,409)
    def test_source_priorities_metadata_and_favorites_order(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        day = a["today"]
        # Simulate legacy source and news JSON from the earlier MVP.
        with storage.locked("sources") as path:
            storage.atomic_write(path, [
                {"id": 1, "name": "Канал A", "enabled": True},
                {"id": 2, "name": "Канал B", "enabled": False},
            ])
        with storage.locked("news") as path:
            storage.atomic_write(path, [
                {"id": i, "source": channel, "date": day, "time": time, "title": str(i),
                 "text": "Тест", "status": "published", "audio_url": None, "published_at": None,
                 **meta}
                for i, channel, time, meta in [
                    (1, "Канал A", "12:00", {"topic":"Медицина", "author":"А"}),
                    (2, "Канал A", "11:00", {"topic":"Медицина", "author":"Б"}),
                    (3, "Канал A", "10:00", {"topic":"Наука", "author":"А"}),
                    (4, "Канал B", "09:00", {"topic":"Медицина", "author":"В"}),
                    (5, "Канал B", "08:00", {"topic":"Наука", "author":"В"}),
                    (6, "Старый канал", "13:00", {}),
                ]
            ])
        get = self.admin.get("/api/sources").json()["items"]
        self.assertEqual([s["priority"] for s in get], [1,2])
        self.assertEqual(get[0]["topics"], [])
        self.assertFalse(get[1]["enabled"])
        config = {"topics":["Наука","Медицина"], "authors":["Б","А"]}
        self.assertEqual(self.user.post("/api/sources/1/config",json=config,headers=uh).status_code,403)
        self.assertEqual(self.admin.post("/api/sources/1/config",json=config).status_code,403)
        self.assertEqual(self.admin.post("/api/sources/1/config",json=config,headers=ah).status_code,200)
        self.assertEqual(self.admin.post("/api/sources/2/config",json={"topics":["Медицина","Наука"],"authors":["В"]},headers=ah).status_code,200)
        self.assertEqual(self.admin.post("/api/sources/1/config",json={"topics":["Наука"," наука "],"authors":[]},headers=ah).status_code,400)
        self.assertEqual(self.admin.post("/api/sources/order",json={"ids":[1,1]},headers=ah).status_code,409)
        def feed(mode):
            return self.user.get("/api/news",params={"date":day,"sort":mode}).json()["items"]
        self.assertEqual([n["id"] for n in feed("source")],[3,2,1,4,5,6])
        self.assertEqual(self.admin.get("/api/sources").json()["topic_priorities"],[])
        self.assertEqual([n["id"] for n in feed("topic")],[2,1,4,3,5,6])
        self.assertEqual(self.admin.post("/api/topics/order",json={"topics":["Наука","Медицина"]},headers=ah).status_code,200)
        self.assertEqual([n["id"] for n in feed("topic")],[3,5,2,1,4,6])
        self.assertIsNone(feed("source")[-1]["author"])
        self.assertEqual(feed("source")[0]["source_id"],1)
        self.assertEqual(self.admin.post("/api/sources/order",json={"ids":[2,1]},headers=ah).status_code,200)
        self.assertEqual([n["id"] for n in feed("source")],[4,5,3,2,1,6])
        self.assertEqual([n["id"] for n in feed("topic")],[5,3,4,2,1,6])
        for news_id in (1,3,4):
            self.assertEqual(self.user.post(f"/api/favorites/{news_id}?sort=topic",json={"enabled":True},headers=uh).status_code,200)
        self.assertEqual([n["id"] for n in self.user.get("/api/favorites?sort=topic").json()["items"]],[3,4,1])
        self.assertEqual([s["id"] for s in storage.get_sources()],[2,1])
        self.assertFalse(storage.get_sources()[0]["enabled"])
    def test_source_url_and_disable_details(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        with storage.locked("sources") as path:
            storage.atomic_write(path, [
                {"id":1,"name":"Технологии","enabled":True},
                {"id":2,"name":"https://example.org/science","enabled":False},
            ])
        old = self.admin.get("/api/sources").json()["items"]
        self.assertIsNone(old[0]["url"])
        self.assertEqual(old[1]["url"], "https://example.org/science")
        self.assertEqual(old[1]["details"], "")
        self.assertFalse(old[1]["enabled"])
        config = {"topics":["Медицина"],"authors":["Автор"],"url":"https://example.org/news"}
        route = "/api/sources/1/config"
        self.assertEqual(self.user.post(route,json=config,headers=uh).status_code,403)
        self.assertEqual(self.admin.post(route,json=config).status_code,403)
        for bad in ("javascript:alert(1)", "ftp://example.org", "https://user:pass@example.org", "https://", "https://example.org:99999", "https://exa mple.org"):
            self.assertEqual(self.admin.post(route,json={**config,"url":bad},headers=ah).status_code,400)
        saved = self.admin.post(route,json=config,headers=ah)
        self.assertEqual(saved.status_code,200)
        self.assertEqual(saved.json()["item"]["url"],config["url"])
        status = "/api/sources/1/status"
        for body in ({"enabled":False},{"enabled":False,"details":"   "},{"enabled":False,"details":None}):
            self.assertEqual(self.admin.post(status,json=body,headers=ah).status_code,400)
        self.assertTrue(self.admin.get("/api/sources").json()["items"][0]["enabled"])
        reason = "Временно отключён: нет актуальных новостей"
        self.assertEqual(self.user.post(status,json={"enabled":False,"details":reason},headers=uh).status_code,403)
        self.assertEqual(self.admin.post(status,json={"enabled":False,"details":reason},headers=ah).status_code,200)
        disabled = self.admin.get("/api/sources").json()["items"][0]
        self.assertFalse(disabled["enabled"])
        self.assertEqual(disabled["details"],reason)
        self.assertEqual(disabled["priority"],1)
        self.assertEqual(disabled["topics"],config["topics"])
        self.assertEqual(self.admin.post(route,json={**config,"details":""},headers=ah).status_code,400)
        # Disabling a source must not hide published news or expose private reasons.
        items = self.user.get("/api/news",params={"date":a["today"]}).json()["items"]
        articles = [n for n in items if n["source_id"]==1]
        self.assertTrue(articles)
        self.assertTrue(all(n["source_url"]==config["url"] and "details" not in n for n in articles))
        self.assertEqual(self.admin.post(status,json={"enabled":True},headers=ah).status_code,200)
        enabled = self.admin.get("/api/sources").json()["items"][0]
        self.assertTrue(enabled["enabled"])
        self.assertEqual(enabled["details"],reason)
        self.assertEqual(self.admin.post(route,json={"topics":[],"authors":[]},headers=ah).status_code,200)
        self.assertEqual(storage.get_sources()[0]["url"],config["url"])
        self.assertEqual(storage.get_sources()[0]["details"],reason)
        self.assertEqual(self.admin.post(route,json={**config,"url":""},headers=ah).status_code,200)
        self.assertIsNone(storage.get_sources()[0]["url"])
    def test_create_source_manual(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        route = "/api/sources"
        before = self.admin.get(route).json()["items"]
        news_before = self.user.get("/api/news").json()["items"]
        payload = {"url":"https://example.org/Feed","topics":["Наука","Медицина"],"authors":["Автор"],"details":"Новый ресурс"}
        self.assertEqual(self.user.post(route,json=payload,headers=uh).status_code,403)
        self.assertEqual(self.admin.post(route,json=payload).status_code,403)
        for invalid in (" ", "javascript:alert(1)", "https://", "https://user:pass@example.org"):
            self.assertEqual(self.admin.post(route,json={**payload,"url":invalid},headers=ah).status_code,400)
        self.assertEqual(self.admin.post(route,json={**payload,"topics":["Наука"," наука "]},headers=ah).status_code,400)
        self.assertEqual(self.admin.post(route,json={**payload,"enabled":False,"details":" "},headers=ah).status_code,400)
        self.assertEqual(self.admin.get(route).json()["items"],before)
        result = self.admin.post(route,json=payload,headers=ah)
        self.assertEqual(result.status_code,201)
        row = result.json()["item"]
        self.assertEqual(row["id"],max(s["id"] for s in before)+1)
        self.assertEqual(row["priority"],len(before)+1)
        self.assertEqual(row["name"],payload["url"])
        self.assertEqual(row["url"],payload["url"])
        self.assertEqual(row["topics"],payload["topics"])
        self.assertEqual(row["authors"],payload["authors"])
        self.assertEqual(row["details"],payload["details"])
        self.assertTrue(row["enabled"])
        self.assertEqual(result.json()["items"],before+[row])
        self.assertEqual(storage.get_sources(),before+[row])
        self.assertEqual(self.admin.post(route,json={**payload,"url":"https://EXAMPLE.org:443/Feed"},headers=ah).status_code,409)
        self.assertEqual(self.admin.post("/api/sources/1/config",json={"topics":[],"authors":[],"url":payload["url"]},headers=ah).status_code,409)
        self.assertEqual(self.admin.get(route).json()["items"],before+[row])
        self.assertEqual(self.user.get("/api/news").json()["items"],news_before)
        with TestClient(app) as server:
            session = self.login(server,"ServerAdmin","test-server-admin-long")
            result = server.post(route,json={"url":"https://example.org/feed","enabled":False,"details":"Проверка ресурса"},headers={"X-CSRF-Token":session["csrf"]})
            self.assertEqual(result.status_code,201)
            other = result.json()["item"]
        self.assertFalse(other["enabled"])
        self.assertEqual(other["topics"],[])
        self.assertEqual(other["authors"],[])
        self.assertEqual(other["id"],row["id"]+1)
        self.assertEqual(storage.source_for({"source":"https://EXAMPLE.org:443/Feed"},storage.get_sources())["id"],row["id"])
        self.assertEqual(storage.source_for({"source":"https://example.org/feed"},storage.get_sources())["id"],other["id"])
        order = [row["id"]]+[s["id"] for s in before]+[other["id"]]
        self.assertEqual(self.admin.post("/api/sources/order",json={"ids":order},headers=ah).status_code,200)
        self.assertEqual([s["id"] for s in storage.get_sources()],order)
        self.assertEqual(storage.get_sources()[0]["priority"],1)
        self.assertEqual(storage.get_sources()[0]["url"],payload["url"])
    def test_backend_metadata_compatibility(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        day = a["today"]
        ah = {"X-CSRF-Token": a["csrf"]}
        with storage.locked("sources") as path:
            storage.atomic_write(path, [
                {"id":1,"name":"Канал","key":"example:feed","kind":"rss",
                 "page_url":"https://example.org/feed","enabled":True},
                {"id":2,"name":"Старый канал","enabled":True},
            ])
        with storage.locked("news") as path:
            storage.atomic_write(path, [
                {"id":1,"source":"Канал","source_key":"example:feed","date":day,
                 "time":"12:00","title":"Материал","text":"Текст","status":"published",
                 "audio_url":None,"published_at":"2026-12-02T08:00:00+00:00",
                 "external_id":"123","original_url":"https://example.org/article/123",
                 "published_on":"2026-11-30","source_published_at":"2026-11-30T10:00:00+00:00",
                 "transcript_url":"/media/transcript/123","author":"Автор"},
                {"id":2,"source":"Старый канал","date":day,"time":"11:00","title":"Старый материал",
                 "text":"Текст","status":"published","audio_url":None,"published_at":None,
                 "original_url":"javascript:alert(1)"},
            ])
        sources = self.admin.get("/api/sources").json()["items"]
        self.assertEqual(sources[0]["page_url"],sources[0]["url"])
        self.assertEqual(sources[0]["key"],"example:feed")
        self.assertEqual(sources[0]["kind"],"rss")
        self.assertIsNone(sources[1]["key"])
        self.assertIsNone(sources[1]["kind"])
        items = {n["id"]:n for n in self.user.get("/api/news",params={"date":day}).json()["items"]}
        item = items[1]
        self.assertEqual(item["source_id"],1)
        self.assertEqual(item["source_key"],"example:feed")
        self.assertEqual(item["original_url"],"https://example.org/article/123")
        self.assertEqual(item["transcript_url"],"/media/transcript/123")
        self.assertEqual(item["source_published_on"],"2026-11-30")
        self.assertEqual(item["source_published_at"],"2026-11-30T10:00:00+00:00")
        self.assertEqual(item["published_at"],"2026-12-02T08:00:00+00:00")
        self.assertEqual(item["date"],day)
        self.assertIsNone(items[2]["original_url"])
        self.assertIsNone(items[2]["source_published_at"])
        self.assertIsNone(items[2]["source_published_on"])
        edited = self.admin.post("/api/sources/1/config",json={"url":"https://example.org/new-feed","topics":[],"authors":[]},headers=ah)
        self.assertEqual(edited.status_code,200)
        self.assertEqual(edited.json()["item"]["page_url"],"https://example.org/new-feed")
        self.assertEqual(edited.json()["item"]["key"],"example:feed")
        self.assertEqual(edited.json()["item"]["kind"],"rss")
    def test_source_rename_preserves_legacy_links(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        route = "/api/sources/1/config"
        with storage.locked("sources") as path:
            storage.atomic_write(path, [
                {"id":1,"name":"Технологии","key":"feed:1","kind":"rss",
                 "url":"https://example.org/old","enabled":True},
                {"id":2,"name":"Наука","enabled":True},
            ])
        before = self.admin.get("/api/sources").json()["items"][0]
        day = a["today"]
        def feed():
            return self.user.get("/api/news",params={"date":day}).json()["items"]
        old_news = feed()
        selected = next(n for n in old_news if n["source_id"]==1)
        self.assertEqual(self.user.post(f"/api/favorites/{selected['id']}",json={"enabled":True},headers=uh).status_code,200)
        body = {"topics":before["topics"],"authors":before["authors"],"name":"  Новое название  "}
        self.assertEqual(self.user.post(route,json=body,headers=uh).status_code,403)
        self.assertEqual(self.admin.post(route,json=body).status_code,403)
        self.assertEqual(self.admin.post(route,json={**body,"name":" "},headers=ah).status_code,400)
        self.assertEqual(self.admin.post(route,json={**body,"name":" наука "},headers=ah).status_code,409)
        result = self.admin.post(route,json=body,headers=ah)
        self.assertEqual(result.status_code,200)
        saved = result.json()["item"]
        self.assertEqual(saved["name"],"Новое название")
        for field in ("id","key","kind","url","page_url","priority","topics","authors","enabled","details"):
            self.assertEqual(saved[field],before[field])
        self.assertEqual([n["id"] for n in feed()],[n["id"] for n in old_news])
        self.assertTrue(all(n["source"]=="Новое название" for n in feed() if n["source_id"]==1))
        self.assertEqual(self.user.get("/api/favorites").json()["items"][0]["source"],"Новое название")
        edited = self.admin.post(route,json={**body,"name":"Итоговое название","url":"https://example.org/new"},headers=ah)
        self.assertEqual(edited.status_code,200)
        rows = storage.get_sources()
        for previous in ("Технологии","Новое название","https://example.org/old","https://example.org/new"):
            self.assertEqual(storage.source_for({"source":previous},rows)["id"],1)
        self.assertEqual(storage.source_for({"source_key":"feed:1"},rows)["id"],1)
        self.assertEqual(self.admin.post("/api/sources",json={"url":"https://example.org/another","name":"Технологии"},headers=ah).status_code,409)
        self.assertEqual(self.admin.post("/api/sources",json={"url":"https://example.org/old"},headers=ah).status_code,409)
        made = self.admin.post("/api/sources",json={"url":"https://example.org/another","name":"Другой ресурс"},headers=ah)
        self.assertEqual(made.status_code,201)
        self.assertEqual(made.json()["item"]["name"],"Другой ресурс")
        self.assertEqual(made.json()["item"]["url"],"https://example.org/another")
        made = self.admin.post("/api/sources",json={"url":"https://example.org/default"},headers=ah)
        self.assertEqual(made.status_code,201)
        self.assertEqual(made.json()["item"]["name"],"https://example.org/default")
    def test_global_topic_priorities(self):
        a = self.login(self.admin, "Admin", "test-admin")
        u = self.login(self.user, "User", "test-user")
        ah, uh = {"X-CSRF-Token": a["csrf"]}, {"X-CSRF-Token": u["csrf"]}
        day = a["today"]
        route = "/api/topics/order"
        with storage.locked("sources") as path:
            storage.atomic_write(path, [
                {"id":1,"name":"Канал A","enabled":True,"topics":["Наука","Медицина"],"authors":["Б","А"]},
                {"id":2,"name":"Канал B","enabled":False,"topics":["медицина","Технологии"],"authors":[]},
            ])
        with storage.locked("news") as path:
            storage.atomic_write(path, [
                {"id":i,"source_id":source_id,"source":"Канал","date":day,"time":"12:00",
                 "title":str(i),"text":"Тест","status":status,"audio_url":None,"published_at":None,"topic":topic,"author":author}
                for i,source_id,topic,author,status in [
                    (1,1,"Наука","А","published"),(2,2,"Медицина","В","published"),
                    (3,1,"Технологии","А","published"),(4,1,"Астрономия","А","published"),
                    (5,1,"Ёлки","А","published"),(6,1,"Еда","А","published"),
                    (7,1,None,"А","published"),(8,1,"Животные","А","published"),
                    (9,1," наука ","Б","published"),(10,1,"Медицина","Б","pending"),
                ]
            ])
        def priorities():
            return self.admin.get("/api/sources").json()["topic_priorities"]
        def feed(client,mode="topic",all_items=False):
            return [n["id"] for n in client.get("/api/news",params={"date":day,"sort":mode,"include_unpublished":all_items}).json()["items"]]
        self.assertEqual(priorities(),["Наука","Медицина","Технологии"])
        self.assertTrue((storage.DATA_DIR/"topic_priorities.json").exists())
        self.assertEqual(feed(self.user),[9,1,2,3,4,6,5,8,7])
        self.assertEqual(self.user.post(route,json={"topics":[]},headers=uh).status_code,403)
        self.assertEqual(self.admin.post(route,json={"topics":[]}).status_code,403)
        for invalid in (["Наука"," наука "],[" "],["x"*121]):
            self.assertEqual(self.admin.post(route,json={"topics":invalid},headers=ah).status_code,400)
        self.assertEqual(priorities(),["Наука","Медицина","Технологии"])
        source_before=feed(self.user,"source")
        self.assertEqual(self.admin.post(route,json={"topics":["  Медицина ","Новая тематика"]},headers=ah).json()["topics"],["Медицина","Новая тематика"])
        self.assertEqual(priorities(),["Медицина","Новая тематика"])
        self.assertEqual(feed(self.user),[2,4,6,5,8,9,1,3,7])
        self.assertEqual(feed(self.user,"source"),source_before)
        self.assertEqual(feed(self.admin,all_items=True),[10,2,4,6,5,8,9,1,3,7])
        for i in (1,2,4):
            self.assertEqual(self.user.post(f"/api/favorites/{i}?sort=topic",json={"enabled":True},headers=uh).status_code,200)
        self.assertEqual([n["id"] for n in self.user.get("/api/favorites?sort=topic").json()["items"]],[2,4,1])
        self.assertEqual(self.admin.post("/api/sources/order",json={"ids":[2,1]},headers=ah).status_code,200)
        self.assertEqual(self.admin.post("/api/sources/1/config",json={"topics":["Животные"],"authors":["Б","А"]},headers=ah).status_code,200)
        self.assertEqual(priorities(),["Медицина","Новая тематика"])
        self.assertEqual(feed(self.user),[2,4,6,5,8,9,1,3,7])
        self.assertEqual(self.admin.post(route,json={"topics":[]},headers=ah).status_code,200)
        self.assertEqual(priorities(),[])
        self.assertEqual(feed(self.user),[4,6,5,8,2,9,1,3,7])
        self.assertEqual([n["id"] for n in self.user.get("/api/favorites?sort=topic").json()["items"]],[4,2,1])
        with TestClient(app) as server:
            session = self.login(server,"ServerAdmin","test-server-admin-long")
            res=server.post(route,json={"topics":["Наука"]},headers={"X-CSRF-Token":session["csrf"]})
            self.assertEqual(res.status_code,200)
        self.assertEqual(priorities(),["Наука"])
        self.assertEqual(feed(self.user),[9,1,4,6,5,8,2,3,7])

if __name__ == "__main__":
    unittest.main()
