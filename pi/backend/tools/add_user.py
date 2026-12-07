# Thêm sinh viên từ dòng lệnh (khi chưa mở web quản lý). Thẻ đăng ký sau bằng web, hoặc truyền --uid.
# Ví dụ: python tools/add_user.py --mssv 20221234 --name "Nguyen Minh Khoa" --pin 123456 --uid 04A1B2C3
# Đặt DB_PATH giống backend (mặc định tram.db trong thư mục đang đứng).
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.auth import create_user
from app.db import Database

p = argparse.ArgumentParser()
p.add_argument("--mssv", required=True)
p.add_argument("--name", required=True)
p.add_argument("--pin", required=True, help="6 chữ số")
p.add_argument("--uid", help="UID thẻ, ví dụ 04A1B2C3 (bỏ trống thì đăng ký thẻ sau)")
a = p.parse_args()

db = Database(os.getenv("DB_PATH", "tram.db"))
try:
    user_id = create_user(db, a.mssv, a.name, a.pin)
except ValueError as e:
    sys.exit(f"Loi: {e}")
if a.uid:
    db.execute("UPDATE users SET card_uid=? WHERE id=?", (a.uid.upper(), user_id))
print("Da them", a.name)
