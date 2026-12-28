# ทายาทคนสุดท้าย (CPE CTF 2027)

> มีเฉลยและ Flag อยู่ในโค้ด อย่าเปิด repository เป็นสาธารณะก่อนวันนำเสนอ

| ด่าน | โฟลเดอร์ | สถานะ |
|---|---|---|
| 1 Cryptography | `stage1/` | เล่นได้ แต่สถานที่ยังเป็นของสมมติ |
| 2 Entity Authentication | `stage2/` | เล่นได้ แต่สถานที่ยังเป็นของสมมติ |
| 3 Authorization | `stage3/` | เล่นได้ |

## ติดตั้งและรัน

```powershell
py -3.12 -m venv stage3\.venv
stage3\.venv\Scripts\python.exe -m pip install -r requirements.txt
stage3\.venv\Scripts\python.exe run.py --dev
```

เปิด http://localhost:5003 (`--dev` เปิดโหมดเดโม รูปเบาะแส และปุ่มข้ามด่าน ห้ามใช้ตอนแข่งจริง)

ไม่ใส่ `--dev` จะเป็นโหมดผู้เล่น: ไม่มีเดโมและปุ่มข้ามด่าน ถ้าสถานที่ยังเป็นของสมมติ ผู้เล่นจะดูรูปจำลองได้
ความคืบหน้าของผู้เล่นบันทึกใน `data/` (ไม่ขึ้น GitHub) ต้องรันเพียง 1 process

## รันบนเซิร์ฟเวอร์ออนไลน์

GitHub เก็บโค้ดได้ แต่รันเกมนี้ไม่ได้ ต้องใช้เซิร์ฟเวอร์ที่รัน Python เช่น PythonAnywhere โดยไฟล์ WSGI เรียก:

```python
import sys
sys.path.insert(0, "/home/ชื่อบัญชี/TheLastHeir")
from online import application
```

## เปลี่ยนเป็นสถานที่จริง (ด่าน 1 และ 2)

1. วางรูปที่ทีมถ่ายเอง (มีสมาชิกอยู่ในรูป) ใน `stage1/field/` หรือ `stage2/field/`
2. แก้ไฟล์ข้อมูล แล้วตั้ง `mock` เป็น `false`
   - `stage1/clue.json`: `place`, `riddle`, `input_help`, `words`, `photo`
   - `stage2/clue.json`: `place`, `riddle`, `items` (คำถามกับคำตอบ), `photo` โดยคำตอบรวมกันต้องเป็นเลข 6 หลัก
3. รันเทสต์ แล้วเปิดเกมใหม่

## ทดสอบ

```powershell
stage3\.venv\Scripts\python.exe -m unittest stage1.test_stage1 stage2.test_stage2 test_online
```

ด่าน 3 ดูที่ `stage3/README.md`

## เฉลยด่าน 2

1. กรอก username, password จากข้อความด่าน 1
2. PIN = คำตอบทุกข้อใน `stage2/clue.json` ต่อกัน
3. ใส่ OTP secret จากด่าน 1 ใน Google Authenticator แล้วกรอกรหัส 6 หลัก (เวลาในมือถือกับเครื่องที่รันเกมต้องตรงกัน)

ผิด 5 ครั้ง ล็อก 1 นาที ผ่านแล้วกด "เข้าคฤหาสน์" จะเรียก `start_stage3()` ให้เอง
