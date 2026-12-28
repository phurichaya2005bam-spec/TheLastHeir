"""เก็บสถานะผู้เล่น: อยู่ใน memory และบันทึกลง SQLite ถ้าเรียก open()

ต้องรันเพียง 1 process (หลาย thread ได้) เพราะแต่ละ process มี memory แยกกัน
"""
import json
import sqlite3
import threading
import time
from contextlib import closing

KEEP_SECONDS = 14 * 24 * 3600


class PlayerStore(dict):
    def __init__(self, load=None):
        super().__init__()
        self._fix = load or (lambda player: player)  # JSON ไม่มี tuple และ key ตัวเลข
        self._path = None
        self._saved = {}
        self._lock = threading.Lock()

    def _run(self, sql, args=()):
        with self._lock, closing(sqlite3.connect(self._path, timeout=10)) as db, db:
            return db.execute(sql, args).fetchall()

    def open(self, path):
        """เปิดไฟล์บันทึก และโหลดผู้เล่นเดิมกลับมา (ลบคนที่ไม่ได้เล่นเกิน 14 วัน)"""
        self.clear()
        self._saved.clear()
        self._path = str(path)
        self._run("CREATE TABLE IF NOT EXISTS players (sid TEXT PRIMARY KEY, data TEXT, updated REAL)")
        self._run("DELETE FROM players WHERE updated < ?", (time.time() - KEEP_SECONDS,))
        for sid, data in self._run("SELECT sid, data FROM players"):
            self[sid] = self._fix(json.loads(data))
            self._saved[sid] = data

    def close(self):
        self._path = None

    def save(self, sid):
        """บันทึกเมื่อข้อมูลเปลี่ยนเท่านั้น"""
        player = self.get(sid)
        if not self._path or player is None:
            return
        data = json.dumps(player, ensure_ascii=False)
        if self._saved.get(sid) != data:
            self._run("REPLACE INTO players VALUES (?, ?, ?)", (sid, data, time.time()))
            self._saved[sid] = data

    def pop(self, sid, default=None):
        if self._path and sid in self:
            self._run("DELETE FROM players WHERE sid = ?", (sid,))
        self._saved.pop(sid, None)
        return super().pop(sid, default)
