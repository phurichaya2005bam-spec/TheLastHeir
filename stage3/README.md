# ด่าน 3: พินัยกรรมบนหอคอย (ธีมทายาทคนสุดท้าย)

> มีเฉลยและ Flag อยู่ในโค้ด อย่าเปิด repository เป็นสาธารณะก่อนวันนำเสนอ

## ติดตั้ง (ครั้งแรกครั้งเดียว)

```powershell
cd stage3
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## รัน

```powershell
.venv\Scripts\python.exe app.py --dev
```

เปิด http://127.0.0.1:5003

ในหน้าคฤหาสน์มีแถบ **โหมดเดโม** ด้านล่าง กด "เริ่ม" แล้ว "ถัดไป" เพื่อเล่นตามเฉลยทีละขั้น (แสดงเฉพาะ `--dev`)

`--dev` เปิดหน้าล็อกอินจำลองแทนด่าน 1-2 **ห้ามใช้ตอนแข่งจริง** เพราะผู้เล่นจะข้ามด่าน 1-2 ได้

สถานะผู้เล่นเก็บในหน่วยความจำ ถ้าปิดเซิร์ฟเวอร์ ผู้เล่นต้องเข้าใหม่

## ทดสอบ

```powershell
.venv\Scripts\python.exe -m unittest -v
```

## เฉลย (ใช้ช่อง "ส่งคำสั่งถึงระบบ")

1. `GET /api/files/7` ได้ 403
2. `PATCH /api/me` body `{"role": "butler"}`
3. `GET /api/files/7` ยังได้ 403
4. `POST /api/lift` body `{"file_id": 7, "target_floor": 2}` ได้เลขเอกสารสำเนา
5. เปิดเอกสารสำเนา ได้พินัยกรรมและ Flag
6. กรอก Flag ในช่อง "ส่ง Flag" (`POST /api/flag`) เพื่อจบเกม

## ต่อกับด่าน 2

รวมเป็นแอป Flask เดียวกัน แล้วเรียกหลังตรวจรหัสผ่าน, PIN และ OTP ผ่านครบ:

```python
from app import bp, start_stage3

app.register_blueprint(bp)

# ใน route ของด่าน 2 เมื่อผ่านครบแล้ว
start_stage3(investigator_name)
return redirect(url_for("stage3.archive"))
```

แอปรวมต้องตั้ง `SECRET_KEY` และ `app.config["DEV_LOGIN"] = False`
`start_stage3` จะล้าง session เดิม ถ้าด่าน 2 เก็บค่าอื่นไว้ ให้อ่านออกมาก่อนเรียก
