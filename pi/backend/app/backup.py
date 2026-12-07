# Sao lưu CSDL ra USB (T33). Chạy tay: python -m app.backup   (đọc DB_PATH, BACKUP_DIR như service)
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

KEEP = 7
PREFIX = "tram-"


def backup_db(db_path, backup_dir, keep=KEEP, when=None):
    """Chép CSDL đang chạy sang backup_dir/tram-YYYYMMDD-HHMMSS.db (sqlite3 backup, an toàn khi đang ghi),
    rồi xóa các bản cũ, chỉ giữ `keep` bản mới nhất. Trả đường dẫn bản mới.
    backup_dir phải có sẵn: USB chưa gắn thì thư mục không tồn tại, khỏi ghi nhầm vào thẻ SD."""
    backup_dir = Path(backup_dir)
    if not backup_dir.is_dir():
        raise FileNotFoundError(f"Chua gan USB sao luu: {backup_dir}")
    out = backup_dir / f"{PREFIX}{(when or datetime.now()).strftime('%Y%m%d-%H%M%S')}.db"
    src, dst = sqlite3.connect(db_path), sqlite3.connect(out)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Ban sao luu hong (integrity_check)")
    except Exception:
        out.unlink(missing_ok=True)
        raise
    finally:
        src.close()
        dst.close()
    for old in sorted(backup_dir.glob(f"{PREFIX}*.db"), reverse=True)[keep:]:
        old.unlink()
    return out


def latest_backup_today(backup_dir, when=None):
    """True nếu trong backup_dir đã có bản sao lưu của ngày `when` (mặc định hôm nay)."""
    day = (when or datetime.now()).strftime("%Y%m%d")
    return any(Path(backup_dir).glob(f"{PREFIX}{day}-*.db"))


if __name__ == "__main__":
    print("Da sao luu:", backup_db(os.getenv("DB_PATH", "tram.db"), os.getenv("BACKUP_DIR", "/mnt/usb/tram-backup")))
    sys.exit(0)
