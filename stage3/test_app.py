"""รัน: .venv\\Scripts\\python.exe -m unittest -v"""
import unittest

from app import FLAG, PLAYERS, create_app


class Stage3Test(unittest.TestCase):
    def setUp(self):
        PLAYERS.clear()
        self.app = create_app(dev=True)
        self.c = self.login("สมชาย")

    def login(self, name):
        client = self.app.test_client()
        client.post("/dev/login", data={"name": name})
        return client

    def promote(self, client=None):
        return (client or self.c).patch("/api/me", json={"role": "butler"})

    def copy_will(self, client=None, floor=2):
        return (client or self.c).post(
            "/api/lift", json={"file_id": 7, "target_floor": floor})

    # ---- เส้นทางเฉลย ----
    def test_intended_solution(self):
        self.assertEqual(self.c.get("/api/files/7").status_code, 403)
        self.assertEqual(self.c.get("/api/me").json["role"], "guest")
        self.assertEqual(self.promote().json["floor"], 2)
        self.assertEqual(self.c.get("/api/files/7").status_code, 403)
        copy = self.copy_will()
        self.assertEqual(copy.status_code, 201)
        content = self.c.get(f"/api/files/{copy.json['id']}").json["content"]
        self.assertIn(FLAG, content)
        self.assertIn("ทายาทคนสุดท้าย: สมชาย", content)

    # ---- ทางลัดที่ต้องกัน ----
    def test_cannot_become_owner(self):
        self.assertEqual(self.c.patch("/api/me", json={"role": "owner"}).status_code, 403)
        self.assertEqual(self.c.get("/api/me").json["role"], "guest")

    def test_cannot_set_other_fields(self):
        for field in ("floor", "passed_stage2", "investigator", "copies"):
            r = self.c.patch("/api/me", json={"role": "butler", field: 3})
            self.assertEqual(r.status_code, 400, field)
        self.assertEqual(self.c.get("/api/me").json["role"], "guest")

    def test_guest_cannot_use_lift(self):
        self.assertEqual(self.copy_will().status_code, 403)

    def test_copy_kept_in_tower_stays_locked(self):
        self.promote()
        copy = self.copy_will(floor=3)
        self.assertEqual(self.c.get(f"/api/files/{copy.json['id']}").status_code, 403)

    def test_everything_requires_stage2(self):
        anon = self.app.test_client()
        calls = [("GET", "/api/me"), ("PATCH", "/api/me"), ("GET", "/api/files"),
                 ("GET", "/api/files/7"), ("POST", "/api/lift"),
                 ("POST", "/api/flag")]
        for method, path in calls:
            self.assertEqual(anon.open(path, method=method, json={}).status_code, 401, path)
        for path in ("/archive", "/rules"):
            self.assertEqual(anon.get(path).status_code, 302, path)

    def test_dev_login_is_off_by_default(self):
        client = create_app().test_client()
        self.assertEqual(client.post("/dev/login", data={"name": "x"}).status_code, 404)
        self.assertEqual(client.get("/api/me").status_code, 401)

    def test_demo_with_solution_only_in_dev_mode(self):
        self.assertIn("demo-next", self.c.get("/archive").get_data(as_text=True))
        self.app.config["DEV_LOGIN"] = False
        page = self.c.get("/archive").get_data(as_text=True)
        self.assertNotIn("demo", page)
        self.assertNotIn("butler\"}", page)

    def test_submit_flag(self):
        for bad in (None, {}, {"flag": 1}, {"flag": " "}, {"flag": "ผิด"}, {"flag": FLAG.lower()}):
            self.assertEqual(self.c.post("/api/flag", json=bad).status_code, 400, bad)
        page = self.c.get("/archive").get_data(as_text=True)
        self.assertNotIn(FLAG, page)
        self.assertIn('id="win" class="panel" role="status" tabindex="-1" hidden', page)
        self.assertEqual(self.c.post("/api/flag", json={"flag": f" {FLAG} "}).status_code, 200)
        page = self.c.get("/archive").get_data(as_text=True)
        self.assertNotIn('tabindex="-1" hidden', page)
        other = self.login("มานี").get("/archive").get_data(as_text=True)
        self.assertIn('tabindex="-1" hidden', other)

    def test_nickname_starts_as_player_name(self):
        self.c.post("/dev/login", data={"name": "มานี"})
        me = self.c.get("/api/me").get_json()
        self.assertEqual((me["nickname"], me["role"]), ("มานี", "guest"))

    def test_copies_are_private_to_each_player(self):
        self.promote()
        copy_id = self.copy_will().json["id"]
        other = self.login("คนอื่น")
        self.promote(other)
        self.assertEqual(other.get(f"/api/files/{copy_id}").status_code, 404)

    def test_flag_never_leaks_before_solving(self):
        self.promote()
        for path in ("/archive", "/rules", "/api/me", "/api/files",
                     "/static/archive.js", *(f"/api/files/{i}" for i in range(1, 8))):
            r = self.c.get(path)
            self.assertNotIn(FLAG, r.get_data(as_text=True), path)
            r.close()

    # ---- ความทนทาน ----
    def test_bad_input_returns_400(self):
        for body in (None, [], "x", {}, {"role": []}, {"role": "boss"},
                     {"nickname": 5}, {"nickname": " "}, {"nickname": "x" * 41}):
            self.assertEqual(self.c.patch("/api/me", json=body).status_code, 400, body)
        self.promote()
        for body in (None, [], {}, {"file_id": 7}, {"file_id": "7", "target_floor": 2},
                     {"file_id": True, "target_floor": 2},
                     {"file_id": 7, "target_floor": 9}):
            self.assertEqual(self.c.post("/api/lift", json=body).status_code, 400, body)

    def test_repeated_lift_reuses_copy(self):
        self.promote()
        first = self.copy_will().json["id"]
        again = self.c.post("/api/lift", json={"file_id": first, "target_floor": 2})
        self.assertEqual(again.json["id"], first)


if __name__ == "__main__":
    unittest.main()
