"""ทดสอบเวอร์ชันออนไลน์: stage3\\.venv\\Scripts\\python.exe -m unittest test_online -v"""
import tempfile
import time
import unittest

from run import STAGE1_PLAYERS, STAGE3_PLAYERS, create_game
from app import FLAG as FLAG3
from stage1.routes import CLUE, CREDENTIALS, FLAG as FLAG1
from stage2.routes import FLAG as FLAG2, PIN, totp

HTTPS = {"base_url": "https://localhost"}


class OnlineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(STAGE1_PLAYERS.close)
        self.addCleanup(STAGE3_PLAYERS.close)
        self.boot()

    def boot(self):
        """เปิดเซิร์ฟเวอร์ (ใหม่) โดยผู้เล่นใช้ cookie เดิม"""
        old = getattr(self, "c", None)
        self.app = create_game(dev=False, data_dir=self.tmp.name, https=True)
        self.c = self.app.test_client()
        if old:
            self.c._cookies = old._cookies

    def post(self, path, body=None, **kw):
        return self.c.post(path, json=body, **HTTPS, **kw)

    def page(self, path):
        return self.c.get(path, **HTTPS).get_data(as_text=True)

    def test_whole_game_with_restart_at_every_stage(self):
        self.c.post("/stage1/start", data={"name": "มานี"}, **HTTPS)
        self.boot()
        self.assertIn("กุญแจครึ่งแรก", self.page("/stage1/"))
        self.post("/stage1/api/flag", {"flag": FLAG1})
        self.boot()
        self.assertEqual(self.post("/stage2/api/password", {k: CREDENTIALS[k] for k in ("username", "password")}).json["step"], 1)
        self.boot()
        self.assertEqual(self.post("/stage2/api/pin", {"pin": PIN}).json["step"], 2)
        self.boot()
        code = totp(int(time.time()) // 30)
        self.assertEqual(self.post("/stage2/api/otp", {"code": code}).json["flag"], FLAG2)
        self.boot()
        self.assertEqual(self.post("/stage2/enter").headers["Location"], "/archive")
        self.c.patch("/api/me", json={"role": "butler"}, **HTTPS)
        copy = self.post("/api/lift", {"file_id": 7, "target_floor": 2}).json["id"]
        self.boot()
        text = self.c.get(f"/api/files/{copy}", **HTTPS).json["content"]
        self.assertIn(FLAG3, text)
        self.assertIn("มานี", text)
        self.assertEqual(self.post("/api/lift", {"file_id": 7, "target_floor": 2}).json["id"], copy)
        self.assertEqual(self.post("/api/flag", {"flag": FLAG3}).status_code, 200)

    def test_player_mode_has_no_shortcuts_or_answers(self):
        self.assertNotIn("ข้ามไปด่าน", self.page("/stage1/"))
        self.c.post("/stage1/start", data={"name": "มานี"}, **HTTPS)
        one = self.page("/stage1/")
        self.post("/stage1/api/flag", {"flag": FLAG1})
        two = self.page("/stage2/")
        for page in (one, two):
            for secret in ("demo", "โหมดทดสอบ", "".join(CLUE["words"]), *CLUE["words"], FLAG1, FLAG2,
                           CREDENTIALS["password"], CREDENTIALS["otp_secret"], '"14"', PIN):
                self.assertNotIn(secret, page)
            self.assertEqual("ดูสถานที่จำลอง" in page, CLUE["mock"])
        for path in ("/dev/login", "/stage2/dev/start", "/stage2/dev/reset"):
            self.assertEqual(self.post(path).status_code, 404)
        self.assertEqual(self.c.get("/stage2/dev/otp", **HTTPS).status_code, 404)

    def test_cookie_is_protected(self):
        cookie = self.c.post("/stage1/start", data={"name": "x"}, **HTTPS).headers["Set-Cookie"]
        for flag in ("Secure", "HttpOnly", "SameSite=Lax"):
            self.assertIn(flag, cookie)

    def test_logout_deletes_saved_player(self):
        self.c.post("/stage1/start", data={"name": "x"}, **HTTPS)
        self.c.post("/stage1/start", data={"name": "y"}, **HTTPS)
        self.boot()
        self.assertEqual([p["name"] for p in STAGE1_PLAYERS.values()], ["y"])


if __name__ == "__main__":
    unittest.main()
