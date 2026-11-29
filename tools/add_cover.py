# Gắn bìa (docs/BiaBaoCao.docx) vào đầu docs/BaoCaoRutGon.docx.
# node build_short.js tự gọi file này; chạy tay:  python add_cover.py [file_vào [file_ra]]
# Sau đó xuất PDF bằng Word (Save As).
# Ghép ở mức XML nên khung viền và logo của bìa giữ nguyên; bìa là phần riêng (không số trang),
# báo cáo được đánh số lại từ trang 1.
import io, re, sys, zipfile, os

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "..", "docs")
REPORT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DOCS, "BaoCaoRutGon.docx")
COVER = os.path.join(DOCS, "BiaBaoCao.docx")
OUT = sys.argv[2] if len(sys.argv) > 2 else REPORT

zr = zipfile.ZipFile(io.BytesIO(open(REPORT, 'rb').read()))  # đọc hết vào bộ nhớ để ghi đè được chính file này
zc = zipfile.ZipFile(COVER)
if "word/media/cover_khung.jpeg" in zr.namelist():
    sys.exit("BaoCaoRutGon.docx đã có bìa; chạy node build_short.js trước để dựng lại bản không bìa.")

# ---- phần thân của bìa (bỏ sectPr cuối)
cx = zc.read("word/document.xml").decode("utf8")
cbody = cx[cx.index("<w:body>") + 8: cx.index("</w:body>")]
items = re.findall(r'(<w:p[ >].*?</w:p>|<w:tbl>.*?</w:tbl>|<w:sectPr.*?</w:sectPr>)', cbody, flags=re.S)
assert "".join(items) == cbody
cover_sect = items[-1]
paras = items[:-1]

def clean(e):
    e = re.sub(r' w14:(paraId|textId)="[^"]*"', "", e)
    e = e.replace('r:embed="rId6"', 'r:embed="rIdCoverKhung"').replace('r:embed="rId7"', 'r:embed="rIdCoverLogo"')
    n = [9001]
    def newid(mo):
        n[0] += 1
        return mo.group(1) + str(n[0]) + '"'
    e = re.sub(r'(<wp:docPr id=")\d+"', newid, e)
    e = re.sub(r'(<pic:cNvPr id=")\d+"', newid, e)
    return e
paras = [clean(e) for e in paras]

# bảng tên: bỏ đánh số tự động (numId 1 trùng với danh sách của báo cáo), ghi số bằng chữ
for i, e in enumerate(paras):
    if e.startswith("<w:tbl>"):
        k = [0]
        def row_fix(mo):
            r = mo.group(0)
            k[0] += 1
            r = re.sub(r'<w:pStyle w:val="5"/>', "", r)
            r = re.sub(r'<w:numPr>.*?</w:numPr>', "", r, flags=re.S)
            r = r.replace(' w:hanging="284"', "")
            r = re.sub(r'(<w:t(?: [^>]*)?>)', lambda m: m.group(1) + f"{k[0]}. ", r, count=1)
            return r
        paras[i] = re.sub(r'<w:tr[ >].*?</w:tr>', row_fix, e, flags=re.S)
        paras[i] = paras[i].replace('<w:tblStyle w:val="4"/>', "")
        paras[i] = paras[i].replace('w:left="746"', 'w:left="460"').replace('"3950"', '"4150"').replace('"2629"', '"2429"')

# kết thúc phần bìa ngay trong đoạn cuối (ngày tháng) để không sinh thêm đoạn trống
last = paras[-1]
assert last.rstrip().endswith("</w:p>")
last = last.replace("</w:pPr>", cover_sect + "</w:pPr>", 1)
paras[-1] = last
cover_xml = "".join(paras)

# ---- báo cáo: chèn bìa, đánh số trang lại từ 1
rx = zr.read("word/document.xml").decode("utf8")
rx = rx.replace("<w:body>", "<w:body>" + cover_xml, 1)
assert "<w:pgNumType/>" in rx
rx = rx.replace("<w:pgNumType/>", '<w:pgNumType w:start="1"/>')

rels = zr.read("word/_rels/document.xml.rels").decode("utf8")
add = ('<Relationship Id="rIdCoverKhung" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/cover_khung.jpeg"/>'
       '<Relationship Id="rIdCoverLogo" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/cover_logo.png"/>')
rels = rels.replace("</Relationships>", add + "</Relationships>")

zo = zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED)
for info in zr.infolist():
    data = zr.read(info.filename)
    if info.filename == "word/document.xml":
        data = rx.encode("utf8")
    elif info.filename == "word/_rels/document.xml.rels":
        data = rels.encode("utf8")
    zo.writestr(info, data)
zo.writestr("word/media/cover_khung.jpeg", zc.read("word/media/image1.jpeg"))
zo.writestr("word/media/cover_logo.png", zc.read("word/media/image2.png"))
zo.close()
print("written", OUT)
