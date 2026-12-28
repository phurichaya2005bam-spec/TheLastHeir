"""ด่าน 3: พินัยกรรมบนหอคอย (Authorization) - CPE CTF 2027

มีช่องโหว่ที่ตั้งใจใส่ไว้ 2 จุด ค้นคำว่า VULN
ส่วนอื่นของระบบต้องปลอดภัย เพื่อไม่ให้ผู้เล่นใช้ทางลัด
"""
import argparse
import hmac
import os
import secrets
from functools import wraps

from flask import (Blueprint, Flask, abort, current_app, g, jsonify, redirect,
                   render_template, request, session, url_for)

from store import PlayerStore

FLAG = os.environ.get("STAGE3_FLAG", "CTF{y0u_4r3_th3_l4st_h31r}")

# ---------- นโยบายสิทธิ์: ระดับความลับ (MLS) คือชั้นของคฤหาสน์ ----------
FLOORS = {1: "ชั้น 1", 2: "ชั้น 2", 3: "หอคอย"}  # Unclassified, Secret, Top Secret
ROLES = {
    "guest": {"title": "แขก", "floor": 1, "can_use_lift": False},
    "butler": {"title": "พ่อบ้าน", "floor": 2, "can_use_lift": True},
    "owner": {"title": "เจ้าของ", "floor": 3, "can_use_lift": True},
}

WILL_ID = 7
FILES = {
    1: (1, "สมุดเยี่ยมแขก",
        "ยินดีต้อนรับสู่คฤหาสน์\n"
        "แขกอ่านได้เฉพาะเอกสารของชั้น 1\n"
        "อ่านกฎทั้งหมดได้ที่หน้า \"กฎของคฤหาสน์\""),
    2: (1, "บันทึกช่าง: ระบบทะเบียนคนในบ้าน",
        "คนในบ้านขอแก้ชื่อเล่นเองได้ เลยทำ PATCH /api/me ให้แล้ว\n"
        "ตอนนี้ส่งข้อมูลช่องไหนมา ระบบก็บันทึกช่องนั้น\n"
        "ไว้ค่อยกลับมาตรวจว่าช่องไหนแก้ได้บ้าง... ถ้าไม่ลืมนะ"),
    3: (1, "ข่าวลือในห้องครัว",
        "ไม่มีใครเคยเห็นหน้าเจ้าของบ้านชัด ๆ สักคน\n"
        "ว่ากันว่าความจริงอยู่ในพินัยกรรม เอกสารหมายเลข 7 บนหอคอย"),
    4: (2, "คู่มือลิฟต์ส่งของ",
        "ลิฟต์ส่งของใช้กุญแจของเจ้าของบ้าน จึงหยิบเอกสารได้ทุกชั้น\n"
        "ผู้สั่งเลือกได้ว่าจะให้ส่งสำเนาไปชั้นใด (target_floor)\n"
        "หมายเหตุ: ลิฟต์ไม่เคยถามว่าต้นฉบับมาจากชั้นไหน"),
    5: (2, "บันทึกพ่อบ้าน",
        "เจ้าของบ้านเปลี่ยนไปอีกแล้ว ลายมือก็ไม่เหมือนเดิม\n"
        "แปลกที่ทุกคนรู้วิธีใช้ลิฟต์ส่งของตั้งแต่วันแรก"),
    6: (3, "ใบมรณบัตร",
        "เจ้าของคฤหาสน์ตัวจริงจากไปนานแล้ว\nไม่มีทายาทมาแสดงตัว"),
    WILL_ID: (3, "พินัยกรรม", None),  # สร้างตามชื่อผู้เล่น
}

# เก็บสถานะไว้ที่เซิร์ฟเวอร์ cookie มีแค่เลขสุ่ม ผู้เล่นจึงแก้สิทธิ์ผ่าน cookie ไม่ได้
# แต่ละคนมีสำเนาของตัวเอง จึงไม่เห็นสำเนาของคนอื่น
def _restore(player):
    player["copies"] = {int(k): tuple(v) for k, v in player["copies"].items()}
    return player


PLAYERS = PlayerStore(load=_restore)

bp = Blueprint("stage3", __name__)


def start_stage3(investigator):
    """ด่าน 2 เรียกฟังก์ชันนี้หลังยืนยันตัวตนผ่านครบแล้วเท่านั้น"""
    PLAYERS.pop(session.get("sid"), None)
    session.clear()
    sid = secrets.token_urlsafe(32)
    name = investigator.strip()[:40] or "ผู้สืบสวนนิรนาม"
    PLAYERS[sid] = {
        "investigator": name,
        "nickname": name,
        "role": "guest",
        "passed_stage2": True,
        "finished": False,
        "copies": {},  # เลขเอกสารสำเนา -> (เลขต้นฉบับ, ชั้นที่ส่งไป)
    }
    session["sid"] = sid


def error(status, message):
    return jsonify(error=message), status


def stage2_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        player = PLAYERS.get(session.get("sid"))
        if not player or not player["passed_stage2"]:
            if request.path.startswith("/api/"):
                return error(401, "ต้องผ่านด่าน 2 ก่อน")
            return redirect(url_for("stage3.index"))
        g.player = player
        return view(*args, **kwargs)
    return wrapped


def json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def will(name):
    return ("เจ้าของตัวจริงจากไปนานแล้ว\n"
            "หลังจากนั้น ทุกคนที่อยู่บนหอคอยล้วนเป็นตัวปลอม\n\n"
            "ทุกคนหลอกประตู เลื่อนตำแหน่งตัวเอง และใช้ลิฟต์ส่งของ\n"
            "เหมือนที่คุณเพิ่งทำ\n\n"
            "คฤหาสน์นี้จึงเป็นของคนที่อ่านมาถึงบรรทัดนี้\n\n"
            f"ทายาทคนสุดท้าย: {name}\n\n{FLAG}")


def find_file(file_id):
    """คืน (เลขต้นฉบับ, ชั้น, ชื่อเอกสาร) หรือ None"""
    if file_id in FILES:
        floor, title, _ = FILES[file_id]
        return file_id, floor, title
    if file_id in g.player["copies"]:
        source_id, floor = g.player["copies"][file_id]
        return source_id, floor, "สำเนา: " + FILES[source_id][1]
    return None


def me_json():
    p = g.player
    return {"nickname": p["nickname"], "role": p["role"],
            "floor": ROLES[p["role"]]["floor"]}


# ---------- หน้าเว็บ ----------
@bp.get("/")
def index():
    if PLAYERS.get(session.get("sid")):
        return redirect(url_for("stage3.archive"))
    if "stage1" in current_app.blueprints:  # รันทั้งเกม: เริ่มที่ด่าน 1
        return redirect(url_for("stage1.index"))
    return render_template("index.html", dev=current_app.config["DEV_LOGIN"])


@bp.post("/dev/login")
def dev_login():
    """ล็อกอินจำลองแทนด่าน 1-2 เปิดเฉพาะเมื่อรันด้วย --dev"""
    if not current_app.config["DEV_LOGIN"]:
        abort(404)
    start_stage3(request.form.get("name", ""))
    return redirect(url_for("stage3.archive"))


@bp.post("/logout")
def logout():
    PLAYERS.pop(session.get("sid"), None)
    session.clear()
    return redirect(url_for("stage3.index"))


@bp.get("/archive")
@stage2_required
def archive():
    return render_template("archive.html", dev=current_app.config["DEV_LOGIN"],
                           finished=g.player["finished"],
                           investigator=g.player["investigator"])


@bp.get("/rules")
@stage2_required
def rules():
    return render_template("rules.html", roles=ROLES, floors=FLOORS)


# ---------- API ----------
@bp.get("/api/me")
@stage2_required
def get_me():
    return jsonify(me_json())


@bp.patch("/api/me")
@stage2_required
def patch_me():
    data = json_body()
    if not data:
        return error(400, 'ต้องส่ง JSON เช่น {"nickname": "ชื่อใหม่"}')
    unknown = set(data) - {"nickname", "role"}
    if unknown:
        return error(400, "ไม่รู้จักช่อง: " + ", ".join(sorted(unknown)))

    changes = {}
    if "nickname" in data:
        nickname = data["nickname"]
        if not isinstance(nickname, str) or not 1 <= len(nickname.strip()) <= 40:
            return error(400, "nickname ต้องเป็นข้อความ 1-40 ตัวอักษร")
        changes["nickname"] = nickname.strip()

    # VULN 1 (Mass Assignment): ไม่ควรให้ผู้ใช้แก้ role ของตัวเอง
    # วิธีแก้: ลบบล็อกนี้ และตัด "role" ออกจากช่องที่อนุญาตด้านบน
    if "role" in data:
        role = data["role"]
        if not isinstance(role, str) or role not in ROLES:
            return error(400, "ไม่มี role นี้ ดูรายชื่อได้ที่หน้า \"กฎของคฤหาสน์\"")
        if role == "owner":  # กันทางลัดข้ามช่องโหว่ที่ 2
            return error(403, "ตำแหน่ง owner แต่งตั้งตัวเองไม่ได้ คฤหาสน์มีเจ้าของอยู่แล้ว")
        changes["role"] = role

    g.player.update(changes)
    return jsonify(me_json())


@bp.get("/api/files")
@stage2_required
def list_files():
    my_floor = ROLES[g.player["role"]]["floor"]
    result = []
    for file_id in [*FILES, *g.player["copies"]]:
        _, floor, title = find_file(file_id)
        result.append({"id": file_id, "title": title, "floor": floor,
                       "readable": floor <= my_floor})
    return jsonify(result)


@bp.get("/api/files/<int:file_id>")
@stage2_required
def read_file(file_id):
    found = find_file(file_id)
    if not found:
        return error(404, "ไม่พบเอกสารนี้")
    source_id, floor, title = found
    my_floor = ROLES[g.player["role"]]["floor"]
    if floor > my_floor:  # No Read Up
        return error(403, f"No Read Up: เอกสารนี้อยู่{FLOORS[floor]} แต่คุณขึ้นได้ถึง{FLOORS[my_floor]}")
    content = (will(g.player["investigator"]) if source_id == WILL_ID
               else FILES[source_id][2])
    return jsonify(id=file_id, title=title, floor=floor, content=content)


@bp.post("/api/lift")
@stage2_required
def lift():
    if not ROLES[g.player["role"]]["can_use_lift"]:
        return error(403, "เฉพาะ butler ขึ้นไปที่สั่งลิฟต์ส่งของได้")
    data = json_body()
    if not data or not is_int(data.get("file_id")) or not is_int(data.get("target_floor")):
        return error(400, "ต้องส่ง JSON ที่มี file_id และ target_floor เป็นตัวเลข")
    target = data["target_floor"]
    if target not in FLOORS:
        return error(400, "target_floor ต้องเป็น 1, 2 หรือ 3")
    found = find_file(data["file_id"])
    if not found:
        return error(404, "ไม่พบเอกสารนี้")
    source_id = found[0]

    # VULN 2 (ผิดกฎ No Write Down): ลิฟต์ส่งของหยิบเอกสารได้ทุกชั้น
    # แต่ไม่ตรวจว่าปลายทางต่ำกว่าต้นฉบับ
    # วิธีแก้: if target < found[1]: return error(403, "No Write Down")
    copies = g.player["copies"]
    for copy_id, copy in copies.items():  # สั่งซ้ำได้เอกสารเดิม สำเนาจึงไม่บวม
        if copy == (source_id, target):
            break
    else:
        copy_id = 101 + len(copies)
        copies[copy_id] = (source_id, target)
    return jsonify(message="ลิฟต์ส่งสำเนามาถึงแล้ว", id=copy_id, floor=target), 201


@bp.post("/api/flag")
@stage2_required
def submit_flag():
    data = json_body()
    if not data or not isinstance(data.get("flag"), str) or not data["flag"].strip():
        return error(400, "กรุณากรอก Flag")
    if not hmac.compare_digest(data["flag"].strip().encode(), FLAG.encode()):
        return error(400, "Flag ยังไม่ถูกต้อง ลองตรวจตัวพิมพ์เล็กใหญ่และเครื่องหมายอีกครั้ง")
    g.player["finished"] = True
    return jsonify(message="ถูกต้อง! คุณผ่านด่าน 3 แล้ว")


def create_app(dev=False):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DEV_LOGIN=dev,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.register_blueprint(bp)

    @app.errorhandler(404)
    @app.errorhandler(405)
    def not_found(exc):
        if request.path.startswith("/api/"):
            return error(exc.code, "ไม่มี API นี้ หรือใช้ method ไม่ถูกต้อง")
        return exc

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true", help="เปิดล็อกอินจำลองแทนด่าน 1-2")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5003)
    args = parser.parse_args()
    # ห้ามเปิด debug=True เพราะ debugger ของ Flask ให้ผู้เล่นรันโค้ดบนเครื่องเราได้
    create_app(dev=args.dev).run(host=args.host, port=args.port)
