"""รันทั้งเกม: stage3\\.venv\\Scripts\\python.exe run.py --dev"""
import argparse
import os
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "stage3"))

from flask import session  # noqa: E402

from app import PLAYERS as STAGE3_PLAYERS, create_app  # noqa: E402  (stage3/app.py)
from stage1.routes import CLUE as CLUE1, PLAYERS as STAGE1_PLAYERS, bp as stage1_bp  # noqa: E402
from stage2.routes import CLUE as CLUE2, bp as stage2_bp  # noqa: E402


def saved_secret_key(folder):
    """ใช้กุญแจ cookie ตัวเดิมทุกครั้งที่เปิด ผู้เล่นจึงไม่หลุดเมื่อเซิร์ฟเวอร์รีสตาร์ต"""
    path = folder / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="ascii")
    return path.read_text(encoding="ascii").strip()


def create_game(dev=False, data_dir=None, https=False):
    """data_dir: โฟลเดอร์บันทึกความคืบหน้า ถ้าไม่ใส่จะเก็บใน memory อย่างเดียว"""
    app = create_app(dev=dev)
    app.config["SESSION_COOKIE_SECURE"] = https
    app.register_blueprint(stage1_bp)
    app.register_blueprint(stage2_bp)
    if data_dir:
        folder = Path(data_dir)
        folder.mkdir(parents=True, exist_ok=True)
        app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or saved_secret_key(folder)
        STAGE1_PLAYERS.open(folder / "stage1.db")
        STAGE3_PLAYERS.open(folder / "stage3.db")

        @app.after_request
        def save_progress(response):
            STAGE1_PLAYERS.save(session.get("stage1_sid"))
            STAGE3_PLAYERS.save(session.get("sid"))
            return response
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true", help="เปิดโหมดเดโม รูปเบาะแส และปุ่มข้ามด่าน ห้ามใช้ตอนแข่งจริง")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5003)
    args = parser.parse_args()
    mocks = [f"stage{n}/clue.json" for n, clue in ((1, CLUE1), (2, CLUE2)) if clue["mock"]]
    if mocks and not args.dev:
        print(f"เตือน: ยังเป็นสถานที่สมมติ ({', '.join(mocks)}) ผู้เล่นจะเห็นรูปจำลองแทนการไปดูจริง")
    create_game(dev=args.dev, data_dir=HERE / "data").run(host=args.host, port=args.port)
