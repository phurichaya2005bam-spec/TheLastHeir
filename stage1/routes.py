"""ด่าน 1: ข้อความจากคนไร้ชื่อ (Cryptography) - CPE CTF 2027

กุญแจ = PBKDF2-HMAC-SHA256(shared secret + คำจากป้ายจริง, salt)
ข้อความเข้ารหัสด้วย AES-256-GCM
จุดอ่อนที่ตั้งใจไว้ (ค้นคำว่า VULN): Diffie-Hellman ใช้ p เล็กเกินไป

เปลี่ยนสถานที่จริงได้ที่ clue.json โดยไม่ต้องแก้โค้ด
"""
import hashlib
import hmac
import json
import os
import secrets
from functools import wraps
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import (Blueprint, abort, current_app, g, jsonify, redirect,
                   render_template, request, send_from_directory, session, url_for)

from store import PlayerStore  # stage3/store.py

HERE = Path(__file__).parent
CLUE = json.loads((HERE / "clue.json").read_text(encoding="utf-8"))

FLAG = os.environ.get("STAGE1_FLAG", "CTF{sm4ll_pr1m3_b1g_m1st4k3}")
# ด่าน 2 ใช้ค่าชุดนี้ตรวจการล็อกอิน: from stage1.routes import CREDENTIALS
CREDENTIALS = {
    "username": os.environ.get("STAGE2_USERNAME", "master"),
    "password": os.environ.get("STAGE2_PASSWORD", "M4sk-0f-Th3-0wn3r"),
    "otp_secret": os.environ.get("STAGE2_OTP_SECRET", "K5QW4ZDJNZTUS43UJBSWS4SUNBSVEZLT"),
}

# VULN: p มีแค่ 7 หลัก ผู้เล่นจึงไล่หา private key ได้ในไม่กี่วินาที
# วิธีแก้: ใช้ p ขนาด 2048 บิตขึ้นไป (เช่น RFC 3526) หรือใช้ X25519
P = 5_001_119
G = 7
ITERATIONS = 100_000

PLAYERS = PlayerStore()  # สถานะผู้เล่นอยู่ที่เซิร์ฟเวอร์ cookie มีแค่เลขสุ่ม

bp = Blueprint("stage1", __name__, url_prefix="/stage1",
               template_folder="templates", static_folder="static")


# ---------- การเข้ารหัส ----------
def clean_words(text):
    """ตัดช่องว่าง และรวม นิคหิต+สระอา ให้เป็นสระอำตัวเดียว"""
    return "".join(text.split()).replace("\u0e4d\u0e32", "\u0e33")


def derive_key(secret, words, salt):
    material = (str(secret) + clean_words(words)).encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", material, salt, ITERATIONS, dklen=32)


def secret_text():
    return ("ถึงนักสืบ\n\n"
            "คนที่อยู่บนหอคอยไม่ใช่เจ้าของตัวจริง\n"
            "หลักฐานอยู่ในพินัยกรรม จงเข้าไปในชื่อของเจ้าของบ้าน\n\n"
            f"username: {CREDENTIALS['username']}\n"
            f"password: {CREDENTIALS['password']}\n"
            f"OTP secret: {CREDENTIALS['otp_secret']}\n\n"
            f"{FLAG}")


def make_message():
    """คืน (ข้อความลับชุดใหม่, เลขลับร่วม) ผู้เล่นแต่ละคนจึงได้ตัวเลขไม่ซ้ำกัน"""
    a = secrets.randbelow(P - 100_002) + 100_000
    b = secrets.randbelow(P - 100_002) + 100_000
    salt, iv = secrets.token_bytes(16), secrets.token_bytes(12)
    shared = pow(G, a * b, P)
    key = derive_key(shared, "".join(CLUE["words"]), salt)
    sealed = AESGCM(key).encrypt(iv, secret_text().encode("utf-8"), None)
    return {
        "p": P, "g": G, "A": pow(G, a, P), "B": pow(G, b, P),
        "kdf": "PBKDF2-HMAC-SHA256", "iterations": ITERATIONS, "key_bytes": 32,
        "salt": salt.hex(), "cipher": "AES-256-GCM", "iv": iv.hex(),
        "ciphertext": sealed[:-16].hex(), "tag": sealed[-16:].hex(),
    }, str(shared)


def decrypt(message, secret, words):
    """คืนข้อความ หรือ None ถ้ากุญแจผิด"""
    key = derive_key(secret, words, bytes.fromhex(message["salt"]))
    sealed = bytes.fromhex(message["ciphertext"] + message["tag"])
    try:
        return AESGCM(key).decrypt(bytes.fromhex(message["iv"]), sealed, None).decode("utf-8")
    except InvalidTag:
        return None


# ---------- สถานะผู้เล่น ----------
def current_player():
    return PLAYERS.get(session.get("stage1_sid"))


def new_player(name):
    """เริ่มเกมใหม่ด้วย session ใหม่"""
    PLAYERS.pop(session.get("stage1_sid"), None)
    session.clear()
    sid = secrets.token_urlsafe(32)
    message, shared = make_message()
    PLAYERS[sid] = {"name": name.strip()[:40] or "นักสืบนิรนาม", "passed": False,
                    "message": message, "shared": shared}
    session["stage1_sid"] = sid
    return PLAYERS[sid]


def passed_player_name():
    """คืนชื่อผู้เล่นที่ผ่านด่าน 1 แล้ว หรือ None"""
    player = current_player()
    return player["name"] if player and player["passed"] else None


def player_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.stage1 = current_player()
        if not g.stage1:
            return jsonify(error="กรุณาใส่ชื่อนักสืบก่อน"), 401
        return view(*args, **kwargs)
    return wrapped


def photo_visible():
    """รูปมีคำตอบ จึงให้ดูเฉพาะ --dev หรือตอนที่สถานที่ยังเป็นของสมมติ (ไม่มีที่ให้ไปดูจริง)"""
    return current_app.config["DEV_LOGIN"] or CLUE["mock"]


# ---------- หน้าเว็บ ----------
@bp.get("/")
def index():
    dev = current_app.config["DEV_LOGIN"]
    player = current_player()
    if not player:
        return render_template("stage1/start.html", dev=dev)
    return render_template("stage1/index.html", dev=dev, photo=photo_visible(), player=player, clue=CLUE,
                           message=player["message"])


@bp.post("/start")
def start():
    new_player(request.form.get("name", ""))
    return redirect(url_for("stage1.index"))


@bp.get("/message.json")
@player_required
def message_file():
    return jsonify(g.stage1["message"])


@bp.get("/field-photo")
def field_photo():
    if not photo_visible():
        abort(404)
    return send_from_directory(HERE / "field", CLUE["photo"])


# ---------- API ----------
@bp.post("/api/decrypt")
@player_required
def api_decrypt():
    data = request.get_json(silent=True)
    secret, words = (data.get("secret"), data.get("words")) if isinstance(data, dict) else (None, None)
    if not isinstance(secret, str) or not isinstance(words, str) or len(secret) > 20 or len(words) > 300:
        return jsonify(error="ต้องส่ง secret และ words เป็นข้อความ"), 400
    if not secret.strip():
        return jsonify(error="ยังไม่ได้ใส่กุญแจครึ่งแรก"), 400
    # บอกได้ว่าผิดครึ่งแรก เพราะผู้เล่นตรวจเองได้อยู่แล้วจาก A กับ B จึงไม่ใช่การบอกใบ้เพิ่ม
    if secret.strip() != g.stage1["shared"]:
        return jsonify(error="กุญแจครึ่งแรกไม่ตรงกับตัวเลข A และ B บนหน้านี้\n"
                             "ตัวเลขเปลี่ยนทุกครั้งที่เริ่มเกมใหม่หรือเปลี่ยนเบราว์เซอร์ ต้องคำนวณใหม่จากเลขบนหน้านี้"), 400
    text = decrypt(g.stage1["message"], secret.strip(), words)
    if text is None:
        return jsonify(error="✅ กุญแจครึ่งแรกถูกแล้ว\n❌ กุญแจครึ่งหลังยังไม่ถูก ตรวจคำจากป้ายอีกครั้ง"), 400
    return jsonify(text=text)


@bp.post("/api/flag")
@player_required
def api_flag():
    data = request.get_json(silent=True)
    flag = data.get("flag") if isinstance(data, dict) else None
    if not isinstance(flag, str) or not hmac.compare_digest(flag.strip().encode(), FLAG.encode()):
        return jsonify(error="Flag ยังไม่ถูกต้อง ลองตรวจตัวพิมพ์เล็กใหญ่และเครื่องหมายอีกครั้ง"), 400
    g.stage1["passed"] = True
    return jsonify(message="ผ่านด่าน 1 แล้ว")
