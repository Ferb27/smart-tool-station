# Tạo chuỗi băm cho MANAGER_PASSWORD_HASH trong /etc/tram/env.
# Chạy: python tools/hash_password.py   (gõ mật khẩu, không hiện trên màn hình)
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.auth import hash_secret

pw = getpass.getpass("Mat khau quan ly: ")
if len(pw) < 8:
    sys.exit("Mat khau can tu 8 ky tu")
if pw != getpass.getpass("Nhap lai: "):
    sys.exit("Hai lan nhap khong giong nhau")
print("MANAGER_PASSWORD_HASH=" + hash_secret(pw))
