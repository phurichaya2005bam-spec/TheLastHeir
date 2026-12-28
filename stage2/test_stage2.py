"""รันจากโฟลเดอร์หลัก: stage3\\.venv\\Scripts\\python.exe -m unittest stage2.test_stage2 -v"""
import time
import unittest
from unittest.mock import patch

from run import create_game
from stage1.routes import CREDENTIALS, FLAG as FLAG1, PLAYERS
from stage2 import routes
from stage2.routes import CLUE, FLAG, PIN, totp

LOGIN = {"username": CREDENTIALS["username"], "password": CREDENTIALS["password"]}


class Stage2Test(unittest.TestCase):
    def setUp(self):
        PLAYERS.clear()
        self.app = create_game(dev=True)
        self.c = self.app.test_client()
        self.c.post("/stage1/start", data={"name": "สมชาย"})
        self.c.post("/stage1/api/flag", json={"flag": FLAG1})

    def send(self, kind, body):
        return self.c.post(f"/stage2/api/{kind}", json=body)

    def code(self, shift=0):
        return totp(int(time.time()) // 30 + shift)

    def test_full_path_into_stage3(self):
        self.assertEqual(self.send("password", LOGIN).json, {"step": 1})
        self.assertEqual(self.send("pin", {"pin": PIN}).json, {"step": 2})
        self.assertEqual(self.send("otp", {"code": self.code()}).json, {"step": 3, "flag": FLAG})
        self.assertIn(FLAG, self.c.get("/stage2/").get_data(as_text=True))
        self.assertEqual(self.c.post("/stage2/enter").headers["Location"], "/archive")
        me = self.c.get("/api/me").json
        self.assertEqual((me["nickname"], me["role"]), ("สมชาย", "guest"))

    def test_requires_stage1(self):
        for client in (self.app.test_client(), self.app.test_client()):
            client.post("/stage1/start", data={"name": "x"})
            self.assertEqual(client.get("/stage2/").headers["Location"], "/stage1/")
            self.assertEqual(client.post("/stage2/enter").headers["Location"], "/stage1/")
            for kind in ("password", "pin", "otp"):
                self.assertEqual(client.post(f"/stage2/api/{kind}", json={}).status_code, 401)

    def test_locks_cannot_be_skipped(self):
        self.assertEqual(self.send("pin", {"pin": PIN}).status_code, 409)
        self.assertEqual(self.send("otp", {"code": self.code()}).status_code, 409)
        self.assertEqual(self.c.post("/stage2/enter").headers["Location"], "/stage2/")
        self.assertEqual(self.c.get("/api/me").status_code, 401)

    def test_lockout_after_five_wrong_pins(self):
        self.send("password", LOGIN)
        for _ in range(4):
            self.assertEqual(self.send("pin", {"pin": "000000"}).status_code, 400)
        self.assertEqual(self.send("pin", {"pin": "000000"}).status_code, 429)
        self.assertEqual(self.send("pin", {"pin": PIN}).status_code, 429)
        later = time.time() + routes.LOCK_SECONDS + 1
        with patch.object(routes.time, "time", return_value=later):
            self.assertEqual(self.send("pin", {"pin": PIN}).status_code, 200)

    def test_otp_window_and_no_reuse(self):
        now = 1_800_000_000
        with patch.object(routes.time, "time", return_value=now):
            c = now // 30
            for shift in (-1, 0, 1):
                self.assertEqual(routes.match_otp(totp(c + shift), -1), c + shift)
            for shift in (-2, 2):
                self.assertIsNone(routes.match_otp(totp(c + shift), -1))
            self.assertIsNone(routes.match_otp(totp(c), c))

    def test_totp_matches_rfc6238(self):
        secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
        with patch.dict(CREDENTIALS, otp_secret=secret):
            for seconds, code in ((59, "287082"), (1111111109, "081804"), (2000000000, "279037")):
                self.assertEqual(totp(seconds // 30), code)

    def test_bad_input(self):
        for body in (None, [], {}, {"username": 1, "password": None}):
            self.assertEqual(self.send("password", body).status_code, 400, body)

    @patch.dict(CLUE, mock=False)
    def test_answers_hidden_from_real_players(self):
        self.app.config["DEV_LOGIN"] = False
        page = self.c.get("/stage2/").get_data(as_text=True)
        for answer in (CREDENTIALS["password"], CREDENTIALS["otp_secret"], FLAG, PIN,
                       '"14"', "demo", "field-photo"):
            self.assertNotIn(answer, page)
        self.assertNotIn("ข้ามไปด่าน", self.app.test_client().get("/stage1/").get_data(as_text=True))
        self.assertEqual(self.c.get("/stage2/field-photo").status_code, 404)
        self.assertEqual(self.c.get("/stage2/dev/otp").status_code, 404)
        for path in ("/stage2/dev/start", "/stage2/dev/reset", "/dev/login"):
            self.assertEqual(self.c.post(path).status_code, 404)

    def test_dev_shortcut(self):
        c = self.app.test_client()
        self.assertEqual(c.post("/stage2/dev/start", data={"name": "x"}).headers["Location"], "/stage2/")
        self.assertEqual(c.get("/stage2/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
