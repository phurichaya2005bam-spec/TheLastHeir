"""ด่าน 2: ประตูที่จำได้แค่หน้ากาก (Entity Authentication) - CPE CTF 2027

ล็อก 3 ชั้นตามลำดับ: รหัสผ่าน -> PIN (เบาะแสภาคสนาม) -> OTP
รหัสผ่านกับ PIN คือ "สิ่งที่รู้" ส่วน OTP คือ "สิ่งที่มี" จึงเป็น Multi-factor

จุดอ่อนของเรื่อง: OTP secret รั่วมาพร้อมรหัสผ่านในข้อความด่าน 1 ปัจจัยที่สองจึงไม่ช่วยอะไร
เปลี่ยนสถานที่จริงได้ที่ clue.json โดยไม่ต้องแก้โค้ด
"""
import base64
import hashlib
import hmac
import json
import os
import struct
import threading
import time
from functools import wraps
from pathlib import Path

from flask import (Blueprint, abort, current_app, g, jsonify, redirect,
                   render_template, request, send_from_directory, url_for)

from app import start_stage3  # stage3/app.py
from stage1.routes import CREDENTIALS, current_player, new_player

HERE = Path(__file__).parent
CLUE = json.loads((HERE / "clue.json").read_text(encoding="utf-8"))
PIN = "".join(item["answer"] for item in CLUE["items"])
if len(PIN) != 6 or not (PIN.isascii() and PIN.isdigit()):
    raise ValueError("stage2/clue.json: answer ทุกข้อรวมกันต้องเป็นตัวเลข 6 หลัก")

FLAG = os.environ.get("STAGE2_FLAG", "CTF{th3_m4sk_0p3ns_th3_d00r}")
MAX_FAILS = 5
LOCK_SECONDS = 60
OTP_PERIOD = 30

LOCK = threading.Lock()  # กันการยิงหลายคำขอพร้อมกันเพื่อเดาเกิน 5 ครั้ง
bp = Blueprint("stage2", __name__, url_prefix="/stage2",
               template_folder="templates", static_folder="static")


# ---------- OTP ----------
def totp(counter):
    """TOTP ตาม RFC 6238 (SHA-1, 6 หลัก) ใช้กับ Google Authenticator ได้"""
    key = base64.b32decode(CREDENTIALS["otp_secret"])
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def same(given, expected):
    return hmac.compare_digest(given.encode(), expected.encode())


def match_otp(code, last_used):
    """คืนช่วงเวลาที่ตรงกับรหัส ยอมให้นาฬิกาคลาดได้ 1 ช่วง และไม่รับรหัสที่ใช้แล้ว"""
    now = int(time.time()) // OTP_PERIOD
    for counter in (now, now - 1, now + 1):
        if counter > last_used and same(code, totp(counter)):
            return counter
    return None


# ---------- สถานะผู้เล่น (อยู่ที่เซิร์ฟเวอร์) ----------
def fresh_state():
    return {"step": 0, "fails": 0, "locked_until": 0.0, "last_otp": -1}


def stage1_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        player = current_player()
        if not player or not player["passed"]:
            if request.path.startswith("/stage2/api/"):
                return jsonify(error="ต้องผ่านด่าน 1 ก่อน"), 401
            return redirect(url_for("stage1.index"))
        g.name = player["name"]
        g.door = player.setdefault("stage2", fresh_state())
        return view(*args, **kwargs)
    return wrapped


def dev_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_app.config["DEV_LOGIN"]:
            abort(404)
        return view(*args, **kwargs)
    return wrapped


def field(name):
    data = request.get_json(silent=True)
    value = data.get(name) if isinstance(data, dict) else None
    return value.strip() if isinstance(value, str) and len(value) <= 100 else ""


def attempt(step, check, wrong):
    """ตรวจล็อก 1 ชั้น: ต้องถูกลำดับ และผิดครบ 5 ครั้งจะล็อกชั่วคราว"""
    with LOCK:
        door = g.door
        if door["step"] != step:
            return jsonify(error="ต้องปลดล็อกตามลำดับ", step=door["step"]), 409
        wait = door["locked_until"] - time.time()
        if wait > 0:
            return jsonify(error="ประตูล็อกชั่วคราว", wait=int(wait) + 1), 429
        if not check():
            door["fails"] += 1
            if door["fails"] >= MAX_FAILS:
                door.update(fails=0, locked_until=time.time() + LOCK_SECONDS)
                return jsonify(error=f"ผิดครบ {MAX_FAILS} ครั้ง ประตูล็อกชั่วคราว", wait=LOCK_SECONDS), 429
            return jsonify(error=f"{wrong} (เหลืออีก {MAX_FAILS - door['fails']} ครั้ง)"), 400
        door.update(step=step + 1, fails=0)
        return jsonify(step=door["step"], **({"flag": FLAG} if door["step"] == 3 else {}))


def photo_visible():
    """รูปมีคำตอบ จึงให้ดูเฉพาะ --dev หรือตอนที่สถานที่ยังเป็นของสมมติ (ไม่มีที่ให้ไปดูจริง)"""
    return current_app.config["DEV_LOGIN"] or CLUE["mock"]


# ---------- หน้าเว็บ ----------
@bp.get("/")
@stage1_required
def index():
    dev = current_app.config["DEV_LOGIN"]
    return render_template(
        "stage2/index.html", dev=dev, photo=photo_visible(), credentials=CREDENTIALS if dev else None, step=g.door["step"],
        clue=CLUE, flag=FLAG if g.door["step"] == 3 else "", now=time.time(),
        wait=max(0, int(g.door["locked_until"] - time.time())))


@bp.post("/enter")
@stage1_required
def enter():
    if g.door["step"] != 3:
        return redirect(url_for("stage2.index"))
    start_stage3(g.name)
    return redirect(url_for("stage3.archive"))


# ---------- API ----------
@bp.post("/api/password")
@stage1_required
def api_password():
    username, password = field("username"), field("password")

    def check():
        ok_user = same(username, CREDENTIALS["username"])
        ok_password = same(password, CREDENTIALS["password"])
        return ok_user and ok_password
    return attempt(0, check, "username หรือ password ไม่ถูกต้อง")


@bp.post("/api/pin")
@stage1_required
def api_pin():
    pin = field("pin")
    return attempt(1, lambda: same(pin, PIN), "PIN ไม่ถูกต้อง")


@bp.post("/api/otp")
@stage1_required
def api_otp():
    code = field("code").replace(" ", "")

    def check():
        counter = match_otp(code, g.door["last_otp"])
        if counter is None:
            return False
        g.door["last_otp"] = counter
        return True
    return attempt(2, check, "OTP ไม่ถูกต้องหรือหมดอายุแล้ว")


@bp.get("/field-photo")
def field_photo():
    if not photo_visible():
        abort(404)
    return send_from_directory(HERE / "field", CLUE["photo"])


# ---------- โหมดทดสอบ (--dev) ----------
@bp.post("/dev/start")
@dev_only
def dev_start():
    """ข้ามด่าน 1 เพื่อทดสอบด่าน 2"""
    new_player(request.form.get("name", ""))["passed"] = True
    return redirect(url_for("stage2.index"))


@bp.post("/dev/reset")
@dev_only
@stage1_required
def dev_reset():
    g.door.update(fresh_state())
    return redirect(url_for("stage2.index"))


@bp.get("/dev/otp")
@dev_only
def dev_otp():
    return jsonify(code=totp(int(time.time()) // OTP_PERIOD))
