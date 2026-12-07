# Kiểm tra firmware (C++ trong firmware/common/protocol.h) và backend hiểu nhau:
#  - payload firmware tạo ra thì backend nhận được;
#  - lệnh backend gửi thì firmware đọc được.
# Cần g++ và thư viện ArduinoJson (PlatformIO tải khi build firmware/station); thiếu thì bỏ qua.
import shutil
import subprocess
from pathlib import Path

import pytest

from app.db import Database
from app.messages import handle_message
from test_rules import Env

ROOT = Path(__file__).resolve().parents[3]
JSON_DIR = ROOT / "firmware" / "station" / ".pio" / "libdeps" / "station" / "ArduinoJson" / "src"
SRC = ROOT / "firmware" / "tests" / "test_protocol.cpp"

pytestmark = pytest.mark.skipif(not (shutil.which("g++") and JSON_DIR.is_dir()),
                                reason="can g++ va ArduinoJson (build firmware/station truoc)")


@pytest.fixture(scope="module")
def exe(tmp_path_factory):
    out = tmp_path_factory.mktemp("fw") / "test_protocol.exe"
    subprocess.run(["g++", "-std=c++17", f"-I{ROOT / 'firmware' / 'common'}", f"-I{JSON_DIR}",
                    str(SRC), "-o", str(out)], check=True, capture_output=True)
    return out


def test_firmware_self_check(exe):
    assert "dat" in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout


def test_backend_accepts_firmware_payloads(exe, tmp_path):
    lines = subprocess.run([str(exe), "dump"], capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(lines) >= 7
    db, state = Database(str(tmp_path / "t.db")), {}
    for line in lines:
        topic, payload = line.split("\t")
        assert handle_message(db, state, topic, payload.encode()) == "ok", line
    assert state["card"]["uid"] == "04A1B2C3"
    assert state["tray"]["m"] == 112.3 and state["box"]["lock"] == "locked"
    assert state["env"]["t"] == 29.4 and state["ack_box"]["ok"] is True
    # eid của firmware không trùng nhau
    assert len(db.query("SELECT * FROM processed_events")) == 4


def test_firmware_reads_backend_commands(exe, tmp_path):
    env = Env(tmp_path)
    env.swipe()                                                   # lệnh LCD + bíp
    env.rules.borrow(env.tool("Kim cat")["id"])                   # lệnh unlock + LCD
    env.box(500 - 112.0)                                          # lệnh lock + LCD + bíp
    import json
    sent = [json.dumps(p) for _, p in env.sent]
    out = subprocess.run([str(exe), "parse"], input="\n".join(sent) + "\n", capture_output=True,
                         text=True, check=True).stdout.splitlines()
    assert len(out) == len(sent) and "LOI" not in out
    rows = [o.split("|") for o in out]
    assert rows[0][2:4] == ["Nguyen Minh Khoa", "Chon mon qua web"] and rows[0][5] == "1"
    assert [r[6] for r in rows if r[6]] == ["unlock", "lock"]
    assert all(r[0].startswith("C-") for r in rows)
