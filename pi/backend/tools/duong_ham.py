# Chạy lúc Pi khởi động (crontab @reboot): bật đường hầm Cloudflare rồi gửi link qua Telegram.
# Nếu có ~/tunnel_worker (địa chỉ Worker) và ~/.tunnel_key thì báo địa chỉ mới cho Worker.
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
HOST_RE = re.compile(r"https://((?!api\.)[a-z0-9.-]+\.trycloudflare\.com)")   # tên có thể có nhiều nhãn: a-b.z1.
assert HOST_RE.search("|  https://a-b-c.trycloudflare.com  |")[1] == "a-b-c.trycloudflare.com"
assert HOST_RE.search("|  https://a-b.z1.trycloudflare.com  |")[1] == "a-b.z1.trycloudflare.com"
assert not HOST_RE.search('Post "https://api.trycloudflare.com/tunnel": timeout')


def read(name):
    path = HOME / name
    return path.read_text().strip() if path.exists() else ""


def post(url, data, headers={}):
    for _ in range(5):
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=15).close()
            return True
        except OSError as e:
            print("loi gui:", type(e).__name__, flush=True)     # không in url vì có token
            time.sleep(10)
    return False


def announce(host):
    with open("/etc/tram/env", encoding="utf-8") as f:
        env = dict(line.strip().split("=", 1) for line in f if "=" in line and not line.startswith("#"))
    link = "https://" + host
    worker, key = read("tunnel_worker"), read(".tunnel_key")
    if worker and key and post(worker + "/__tunnel", host.encode(), {"X-Tunnel-Key": key, "User-Agent": "tram"}):
        link = worker
    token, chat = env.get("TELEGRAM_TOKEN", "").strip('"'), env.get("TELEGRAM_CHAT_ID", "").strip('"')
    if token and chat:
        body = urllib.parse.urlencode({"chat_id": chat, "text": "Web tram tu xa: " + link}).encode()
        if post(f"https://api.telegram.org/bot{token}/sendMessage", body):
            print(time.strftime("%H:%M:%S"), "da gui link qua Telegram", flush=True)


def main():
    while True:     # cloudflared thoát (chưa có mạng lúc mới bật) thì chạy lại
        with open(HOME / "cloudflared.log", "w") as log:
            p = subprocess.Popen([str(HOME / "cloudflared"), "tunnel", "--no-autoupdate", "--url",
                                  "http://localhost:8000"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            sent = False
            for line in p.stdout:
                log.write(line)
                log.flush()
                found = HOST_RE.search(line)
                if found and not sent:
                    sent = True
                    announce(found[1])
            p.wait()
        time.sleep(30)


if __name__ == "__main__":
    main()
