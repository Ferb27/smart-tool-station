import sys
from pathlib import Path

# cho phép "from app import ..." khi chạy pytest trong pi/backend
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
import threading

import pytest

Broker = pytest.importorskip("amqtt.broker").Broker

PORT = 18830

from app.auth import hash_secret

MANAGER_PW = "mgr-pass-1"
MANAGER_HASH = hash_secret(MANAGER_PW, iterations=1000)     # ít vòng cho test nhanh


def login_manager(client):
    r = client.post("/api/login/manager", json={"password": MANAGER_PW})
    assert r.status_code == 200, r.text


@pytest.fixture
def broker():
    config = {
        "listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{PORT}"}},
        "plugins": {
            "amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True},
        },
    }
    loop = asyncio.new_event_loop()
    started = threading.Event()
    box = {}

    def run():
        asyncio.set_event_loop(loop)
        box["b"] = Broker(config, loop=loop)   # phải tạo trong luồng có vòng lặp
        loop.run_until_complete(box["b"].start())
        started.set()
        loop.run_forever()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    assert started.wait(10), "broker khong khoi dong duoc"
    yield
    # tắt broker đàng hoàng để test sau không dính bản retained và cổng cũ
    asyncio.run_coroutine_threadsafe(box["b"].shutdown(), loop).result(10)
    loop.call_soon_threadsafe(loop.stop)
    t.join(5)


