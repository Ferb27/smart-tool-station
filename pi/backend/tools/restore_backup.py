# Khôi phục CSDL từ bản sao lưu trên USB. DỪNG backend trước:  sudo systemctl stop tram-backend
#   python tools/restore_backup.py /mnt/usb/tram-backup                 (bản mới nhất trong thư mục)
#   python tools/restore_backup.py /mnt/usb/tram-backup/tram-20261206-020000.db --db /var/lib/tram/tram.db
# CSDL hiện tại không bị xóa: đổi tên thành <db>.truoc-khoi-phuc-<giờ>.
import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path


def restore(backup, db_path):
    backup, db_path = Path(backup), Path(db_path)
    if backup.is_dir():
        files = sorted(backup.glob("tram-*.db"))
        if not files:
            raise FileNotFoundError(f"Khong co ban sao luu trong {backup}")
        backup = files[-1]
    con = sqlite3.connect(backup)
    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError(f"Ban sao luu hong: {backup}")
    finally:
        con.close()
    if db_path.exists():
        old = db_path.with_name(f"{db_path.name}.truoc-khoi-phuc-{datetime.now():%Y%m%d-%H%M%S}")
        db_path.rename(old)
        print("CSDL cu giu lai o:", old)
    for ext in ("-wal", "-shm"):       # file WAL của CSDL cũ không được đi theo CSDL mới
        Path(str(db_path) + ext).unlink(missing_ok=True)
    shutil.copy2(backup, db_path)
    return backup


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("backup", help="file .db hoac thu muc sao luu (lay ban moi nhat)")
    ap.add_argument("--db", default="/var/lib/tram/tram.db")
    a = ap.parse_args()
    try:
        print("Da khoi phuc tu:", restore(a.backup, a.db))
    except (FileNotFoundError, RuntimeError) as e:
        sys.exit(str(e))
