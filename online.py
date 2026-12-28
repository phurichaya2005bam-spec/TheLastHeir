"""จุดเริ่มของเกมบนเซิร์ฟเวอร์ออนไลน์: ไม่มีเดโมและปุ่มข้ามด่าน

ในไฟล์ WSGI ของ PythonAnywhere ใช้: from online import application
"""
from run import HERE, create_game

application = create_game(dev=False, data_dir=HERE / "data", https=True)
