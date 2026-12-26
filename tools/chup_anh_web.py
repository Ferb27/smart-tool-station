# Trang web chụp ảnh huấn luyện: xem trước camera điện thoại, chọn lớp và phiên, bấm nút (hoặc phím cách) để chụp.
# Chạy trên máy tính cùng Wi-Fi với điện thoại:
#   python tools/chup_anh_web.py --url http://192.168.1.131:8080 --out D:/Project/smart-tool-data/dataset_raw
# rồi mở http://localhost:8765. Cùng quy ước tên và thư mục với tools/chup_anh.py. Chỉ dùng thư viện chuẩn.
import argparse
import json
import re
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from chup_anh import ANH_NHO, TIEN_TO, lay_anh, so_tiep_theo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi" / "backend"))
from app.ai import parse_crop   # noqa: E402  (cùng cách kiểm tra vùng cắt với backend)

MUC_TIEU = 150
TEN_ANH = re.compile(r"^[a-z]+_s\d{2}_\d{3}\.jpg$")


def dem_anh(goc):
    """{lớp: {'tong': số ảnh, 'phien': {số phiên: số ảnh}}}"""
    kq = {}
    for lop, tt in TIEN_TO.items():
        phien = {}
        for f in (goc / lop).glob(f"{tt}_s??_???.jpg"):
            s = int(f.name.split("_s")[1][:2])
            phien[s] = phien.get(s, 0) + 1
        kq[lop] = {"tong": sum(phien.values()), "phien": dict(sorted(phien.items()))}
    return kq


def tu_kiem_tra():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "nhip").mkdir()
        for ten in ("nhip_s01_001.jpg", "nhip_s01_002.jpg", "nhip_s03_001.jpg", "khac.jpg"):
            (d / "nhip" / ten).touch()
        k = dem_anh(d)
        assert k["nhip"] == {"tong": 3, "phien": {1: 2, 3: 1}}, k["nhip"]
        assert k["kim_cat"] == {"tong": 0, "phien": {}}
    print("tu kiem tra dat")


TRANG = """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chụp ảnh huấn luyện</title>
<style>
body{font:16px system-ui,sans-serif;margin:0;background:#1b1b1f;color:#eee;display:flex;gap:16px;padding:16px;flex-wrap:wrap}
.cot{flex:1 1 560px;min-width:320px}.cot2{flex:0 1 380px}
#kv{position:relative;overflow:hidden;border-radius:8px;cursor:crosshair;user-select:none}
#pv{width:100%;background:#000;display:block;min-height:200px;pointer-events:none}
#roi{position:absolute;border:2px dashed #ffd24a;box-shadow:0 0 0 9999px rgba(0,0,0,.55);display:none;pointer-events:none}
select,input,button{font:inherit;padding:8px 10px;border-radius:6px;border:1px solid #555;background:#2a2a30;color:#eee}
.hang{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap;align-items:center}
#chup{flex:1;font-size:22px;font-weight:700;padding:16px;background:#1f8f4e;border:0;cursor:pointer}
#chup:disabled{background:#555}#xoa{background:#8f2f2f;border:0;cursor:pointer}
#tb{min-height:24px}.ok{color:#7ddc9b}.canhbao{color:#ffb454}.loi{color:#ff7b7b}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #3a3a42;padding:6px 8px;text-align:left}
.thanh{background:#3a3a42;border-radius:4px;height:8px;margin-top:4px}.thanh i{display:block;height:8px;background:#4aa3ff;border-radius:4px}
#luoi{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}#luoi img{width:100%;border-radius:4px}
tr.chon{background:#26323f}small{color:#999}
</style>
<div class="cot">
 <div id="kv"><img id="pv" alt="xem trước camera"><div id="roi"></div></div>
 <div class="hang"><small>Kéo chuột trên hình để chọn vùng khay cần giữ (loại bỏ mép bàn, nền xung quanh).</small>
  <button id="luuroi">Lưu vùng cắt</button><button id="boroi">Bỏ vùng cắt</button></div>
 <div><small id="croptxt"></small></div>
 <div class="hang">
  <select id="lop"></select>
  <label>Phiên <input id="phien" type="number" min="1" max="99" value="1" style="width:70px"></label>
 </div>
 <div class="hang"><button id="chup">CHỤP (phím cách)</button><button id="xoa">Xóa ảnh vừa chụp</button></div>
 <div class="hang">
  <label><input type="checkbox" id="tudong"> Tự động chụp mỗi</label>
  <input id="giay" type="number" min="1" max="30" value="3" style="width:60px"> giây, dừng sau
  <input id="toi" type="number" min="1" max="200" value="30" style="width:60px"> ảnh
  <span id="dd"></span>
 </div>
 <div id="tb"></div>
 <div id="luoi"></div>
</div>
<div class="cot2">
 <h3 style="margin-top:0">Số ảnh (mục tiêu __MUCTIEU__ mỗi lớp, ít nhất 5 phiên)</h3>
 <table id="bang"></table>
 <p><small>Mỗi phiên khoảng 30 ảnh. Đổi sáng phòng, xê dịch khay và đặt lại vật giữa các phiên.</small></p>
</div>
<script>
const MUCTIEU=__MUCTIEU__, LOP=__LOP__;
const $=id=>document.getElementById(id);
const sel=$('lop'); LOP.forEach(l=>sel.add(new Option(l,l)));
const nho=[]; let dem={};
function tb(t,c){$('tb').className=c;$('tb').textContent=t}
function ve(){
  $('bang').innerHTML='<tr><th>Lớp</th><th>Ảnh</th><th>Phiên</th></tr>'+LOP.map(l=>{
    const d=dem[l]||{tong:0,phien:{}}, p=Object.keys(d.phien).length;
    return `<tr class="${l==sel.value?'chon':''}"><td>${l}</td><td>${d.tong}/${MUCTIEU}<div class="thanh"><i style="width:${Math.min(100,d.tong*100/MUCTIEU)}%"></i></div></td><td>${p}</td></tr>`}).join('');
}
async function taiDem(){dem=await (await fetch('/dem')).json();ve()}
function luoi(){ $('luoi').innerHTML=nho.slice(-8).map(u=>`<img src="${u}">`).join('') }
function xemTruoc(){ const im=$('pv'); const t=()=>setTimeout(xemTruoc,150);
  im.onload=t; im.onerror=()=>{tb('Mất kết nối với điện thoại (app IP Webcam còn bật không?)','loi');setTimeout(xemTruoc,1500)};
  im.src='/xemtruoc.jpg?'+Date.now() }
let ban=false;
async function chup(){
  if(ban) return; ban=true; $('chup').disabled=true;
  try{
    const r=await fetch('/chup',{method:'POST',body:JSON.stringify({lop:sel.value,phien:+$('phien').value})});
    const j=await r.json();
    if(!r.ok) throw new Error(j.loi||r.status);
    tb(`Đã lưu ${j.ten} (${j.kb} KB)`+(j.canhbao?' - CẢNH BÁO: ảnh nhỏ, có thể đen hoặc bị che':''), j.canhbao?'canhbao':'ok');
    nho.push('/anh/'+j.lop+'/'+j.ten); luoi(); await taiDem();
  }catch(e){tb('LỖI: '+e.message,'loi')}
  ban=false; $('chup').disabled=false;
}
async function xoa(){
  const r=await fetch('/xoa',{method:'POST',body:'{}'}); const j=await r.json();
  if(!r.ok) return tb(j.loi,'loi');
  nho.pop(); luoi(); tb('Đã xóa '+j.ten,'ok'); taiDem();
}
let tdTimer=null, tdXong=0;
function ting(dai){try{const c=new AudioContext(),o=c.createOscillator();o.frequency.value=dai?523:880;o.connect(c.destination);o.start();o.stop(c.currentTime+(dai?0.4:0.08))}catch(e){}}
function tatTuDong(){clearInterval(tdTimer);tdTimer=null;$('tudong').checked=false;$('dd').textContent=''}
$('tudong').onchange=()=>{
  if(!$('tudong').checked) return tatTuDong();
  const chu=Math.max(1,+$('giay').value), toi=+$('toi').value; let con=chu; tdXong=0;
  tdTimer=setInterval(async()=>{
    con--; $('dd').textContent=`Chụp sau ${con}s (đã tự chụp ${tdXong}/${toi})`;
    if(con>0) return;
    con=chu; ting(false); await chup(); tdXong++;
    if(tdXong>=toi){tatTuDong();ting(true);tb(`Xong ${toi} ảnh tự động. Đổi ánh sáng, đặt lại vật rồi tăng số phiên.`,'ok')}
  },1000);
};
let vung=null, daLuu=null, keo=null;
const kv=$('kv'), roi=$('roi'), kep=v=>Math.min(1,Math.max(0,v));
function veVung(){
  if(!vung){roi.style.display='none';$('croptxt').textContent='Chưa chọn vùng cắt: lấy cả khung hình.';return}
  roi.style.display='block'; roi.style.left=vung[0]*100+'%'; roi.style.top=vung[1]*100+'%';
  roi.style.width=(vung[2]-vung[0])*100+'%'; roi.style.height=(vung[3]-vung[1])*100+'%';
  const t=vung.map(x=>x.toFixed(3)).join(',');
  $('croptxt').textContent=(vung+''===daLuu+''?'Đã lưu. ':'Chưa lưu. ')+'Backend trên Pi: CAMERA_CROP='+t;
}
function toa(e){const r=kv.getBoundingClientRect();return [kep((e.clientX-r.left)/r.width),kep((e.clientY-r.top)/r.height)]}
kv.onmousedown=e=>{keo=toa(e);e.preventDefault()};
window.onmousemove=e=>{if(!keo)return;const p=toa(e);vung=[Math.min(keo[0],p[0]),Math.min(keo[1],p[1]),Math.max(keo[0],p[0]),Math.max(keo[1],p[1])];veVung()};
window.onmouseup=()=>{if(!keo)return;keo=null;if(vung&&(vung[2]-vung[0]<0.05||vung[3]-vung[1]<0.05))vung=daLuu;veVung()};
async function luuVung(v){
  const r=await fetch('/roi',{method:'POST',body:JSON.stringify({crop:v})}); const j=await r.json();
  if(!r.ok)return tb(j.loi,'loi'); daLuu=v; vung=v; veVung(); tb(v?'Đã lưu vùng cắt':'Đã bỏ vùng cắt','ok');
}
$('luuroi').onclick=()=>vung?luuVung(vung):tb('Chưa kéo chọn vùng nào','loi');
$('boroi').onclick=()=>luuVung(null);
fetch('/roi').then(r=>r.json()).then(j=>{daLuu=vung=j.crop;veVung()});
$('chup').onclick=chup; $('xoa').onclick=xoa; sel.onchange=()=>{ve();tatTuDong()}; $('phien').onchange=tatTuDong;
document.addEventListener('keydown',e=>{ if(e.code==='Space'&&e.target.tagName!=='INPUT'&&e.target.tagName!=='SELECT'){e.preventDefault();chup()} });
taiDem(); xemTruoc();
</script></html>"""


def tao_may_chu(url, goc):
    goc = Path(goc)
    vua_chup = []   # các ảnh chụp trong lần chạy này, để nút Xóa không đụng ảnh cũ

    class H(BaseHTTPRequestHandler):
        def gui(self, ma, loai, data):
            self.send_response(ma)
            self.send_header("Content-Type", loai)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def json(self, ma, obj):
            self.gui(ma, "application/json", json.dumps(obj).encode())

        def do_GET(self):
            duong = self.path.split("?")[0]
            if duong == "/":
                trang = TRANG.replace("__MUCTIEU__", str(MUC_TIEU)).replace("__LOP__", json.dumps(list(TIEN_TO)))
                self.gui(200, "text/html; charset=utf-8", trang.encode())
            elif duong == "/dem":
                self.json(200, dem_anh(goc))
            elif duong == "/roi":
                f = goc / "roi.json"
                self.json(200, json.loads(f.read_text()) if f.is_file() else {"crop": None})
            elif duong == "/xemtruoc.jpg":
                try:
                    self.gui(200, "image/jpeg", lay_anh(url))
                except Exception:
                    self.gui(502, "text/plain", b"khong lay duoc anh")
            elif (m := re.fullmatch(r"/anh/([a-z_0-9]+)/([a-z]+_s\d{2}_\d{3}\.jpg)", duong)) and m[1] in TIEN_TO:
                f = goc / m[1] / m[2]
                if f.is_file():
                    return self.gui(200, "image/jpeg", f.read_bytes())
                self.gui(404, "text/plain", b"khong co")
            else:
                self.gui(404, "text/plain", b"khong co")

        def do_POST(self):
            try:
                yeu_cau = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.path == "/chup":
                    lop, phien = yeu_cau["lop"], int(yeu_cau["phien"])
                    if lop not in TIEN_TO or not 1 <= phien <= 99:
                        return self.json(400, {"loi": "lớp hoặc phiên không hợp lệ"})
                    data = lay_anh(url)
                    thu_muc = goc / lop
                    thu_muc.mkdir(parents=True, exist_ok=True)
                    tt = TIEN_TO[lop]
                    f = thu_muc / f"{tt}_s{phien:02d}_{so_tiep_theo(thu_muc, tt, phien):03d}.jpg"
                    f.write_bytes(data)
                    vua_chup.append(f)
                    return self.json(200, {"lop": lop, "ten": f.name, "kb": len(data) // 1024, "canhbao": len(data) < ANH_NHO})
                if self.path == "/roi":
                    crop = yeu_cau.get("crop")
                    if crop is not None:
                        crop = list(parse_crop(",".join(str(float(x)) for x in crop)))
                    goc.mkdir(parents=True, exist_ok=True)
                    (goc / "roi.json").write_text(json.dumps({"crop": crop}))
                    return self.json(200, {"crop": crop})
                if self.path == "/xoa":
                    if not vua_chup:
                        return self.json(400, {"loi": "chưa có ảnh nào chụp trong lần chạy này để xóa"})
                    f = vua_chup.pop()
                    f.unlink(missing_ok=True)
                    return self.json(200, {"ten": f.name})
                self.json(404, {"loi": "không có"})
            except ValueError as e:
                self.json(400, {"loi": f"dữ liệu không hợp lệ ({e})"})
            except Exception as e:
                self.json(502, {"loi": f"không lấy được ảnh từ điện thoại ({e})"})

        def log_message(self, *a):
            pass

    return H


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--url", help="địa chỉ IP Webcam, ví dụ http://192.168.1.131:8080")
    p.add_argument("--out", default="dataset_raw", help="thư mục gốc, để NGOÀI repo (Drive của nhóm)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--mang", action="store_true", help="cho thiết bị cùng Wi-Fi (điện thoại) mở trang; trang không có đăng nhập, chỉ dùng ở mạng nhà")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    if not a.url:
        p.error("cần --url")
    # mặc định chỉ nghe trên máy này: trang không có đăng nhập
    may_chu = ThreadingHTTPServer(("0.0.0.0" if a.mang else "127.0.0.1", a.port), tao_may_chu(a.url, a.out))
    print(f"Mở http://localhost:{a.port} để chụp. Ảnh lưu vào {Path(a.out).resolve()}. Ctrl+C để dừng.")
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
