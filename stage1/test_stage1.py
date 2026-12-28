"""รันจากโฟลเดอร์หลัก: stage3\\.venv\\Scripts\\python.exe -m unittest stage1.test_stage1 -v"""
import unittest
from unittest.mock import patch

from run import create_game
from stage1.routes import (CLUE, CREDENTIALS, FLAG, G, P, PLAYERS, clean_words,
                           decrypt, passed_player_name)

WORDS = "".join(CLUE["words"])


def crack(message):
    """หา a แบบ baby-step giant-step ให้เทสต์เร็ว (ผู้เล่นไล่ทีละค่าก็ได้)"""
    m = int(P ** .5) + 1
    small, value = {}, 1
    for j in range(m):
        small.setdefault(value, j)
        value = value * G % P
    step, value = pow(G, -m, P), message["A"]
    for i in range(m):
        if value in small:
            a = i * m + small[value]
            break
        value = value * step % P
    return str(pow(message["B"], a, P))


class Stage1Test(unittest.TestCase):
    def setUp(self):
        PLAYERS.clear()
        self.app = create_game(dev=True)
        self.c = self.enter("สมชาย")

    def enter(self, name):
        client = self.app.test_client()
        client.post("/stage1/start", data={"name": name})
        return client

    def unlock(self, secret, words):
        return self.c.post("/stage1/api/decrypt", json={"secret": secret, "words": words})

    def test_intended_solution_then_stage3(self):
        message = self.c.get("/stage1/message.json").json
        r = self.unlock(crack(message), WORDS)
        self.assertEqual(r.status_code, 200)
        for value in (FLAG, *CREDENTIALS.values()):
            self.assertIn(value, r.json["text"])
        with self.c:
            self.c.get("/stage1/")
            self.assertIsNone(passed_player_name())
            self.assertEqual(self.c.post("/stage1/api/flag", json={"flag": FLAG}).status_code, 200)
            self.assertEqual(passed_player_name(), "สมชาย")
        self.c.post("/dev/login", data={"name": "สมชาย"})
        self.assertEqual(self.c.get("/api/me").json["nickname"], "สมชาย")

    def test_both_halves_are_needed(self):
        secret = crack(self.c.get("/stage1/message.json").json)
        for s, w in ((secret, ""), (secret, WORDS[:-1]), ("1", WORDS), ("", WORDS)):
            self.assertEqual(self.unlock(s, w).status_code, 400, (s, w))
        self.assertIn("ครึ่งแรกไม่ตรง", self.unlock("1", WORDS).json["error"])
        self.assertIn("ครึ่งหลังยังไม่ถูก", self.unlock(secret, "ผิด").json["error"])

    def test_word_input_is_forgiving(self):
        secret = crack(self.c.get("/stage1/message.json").json)
        self.assertEqual(self.unlock(f" {secret} ", " ".join(CLUE["words"])).status_code, 200)
        self.assertEqual(clean_words("น\u0e4d\u0e32"), "น\u0e33")

    def test_message_differs_per_player(self):
        other = self.enter("มานี").get("/stage1/message.json").json
        mine = self.c.get("/stage1/message.json").json
        self.assertNotEqual(mine["salt"], other["salt"])
        self.assertNotEqual((mine["A"], mine["B"]), (other["A"], other["B"]))

    def test_g_generates_whole_group(self):
        q = (P - 1) // 2
        for n in (P, q):
            self.assertTrue(all(n % i for i in range(2, int(n ** .5) + 1)))
        self.assertNotEqual(pow(G, q, P), 1)
        self.assertNotEqual(pow(G, 2, P), 1)

    @patch.dict(CLUE, mock=False)
    def test_answers_hidden_from_real_players(self):
        self.app.config["DEV_LOGIN"] = False
        page = self.c.get("/stage1/").get_data(as_text=True)
        for answer in (WORDS, *CLUE["words"], FLAG, CREDENTIALS["password"], "demo", "field-photo"):
            self.assertNotIn(answer, page)
        self.assertEqual(self.c.get("/stage1/field-photo").status_code, 404)

    def test_bad_input_and_no_player(self):
        for body in (None, [], {}, {"secret": 1, "words": "x"}, {"secret": "1", "words": "x" * 301}):
            self.assertEqual(self.c.post("/stage1/api/decrypt", json=body).status_code, 400, body)
        for body in (None, {}, {"flag": 1}, {"flag": "ผิด"}):
            self.assertEqual(self.c.post("/stage1/api/flag", json=body).status_code, 400, body)
        anon = self.app.test_client()
        self.assertEqual(anon.get("/stage1/message.json").status_code, 401)
        self.assertEqual(anon.post("/stage1/api/decrypt", json={}).status_code, 401)
        self.assertEqual(anon.post("/stage1/api/flag", json={}).status_code, 401)

    def test_game_starts_at_stage1(self):
        anon = self.app.test_client()
        self.assertEqual(anon.get("/").headers["Location"], "/stage1/")
        self.assertIn("คุณชื่ออะไร", anon.get("/stage1/").get_data(as_text=True))
        self.assertEqual(self.app.test_client().get("/archive").status_code, 302)

    def test_name_is_escaped(self):
        page = self.enter("<b>x</b>").get("/stage1/").get_data(as_text=True)
        self.assertNotIn("<b>x</b>", page)


if __name__ == "__main__":
    unittest.main()
