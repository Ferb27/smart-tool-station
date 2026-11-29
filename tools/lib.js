const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun,
  AlignmentType, WidthType, BorderStyle, ShadingType, LevelFormat, VerticalAlign,
  Footer, PageNumber, CheckBox,
} = require("docx");

const path = require("path");
const SCR = __dirname;
const IMG = path.join(__dirname, "..", "docs", "images");

const FONT = "Times New Roman";
const SZ = 24;
const CW = 9412;

const run = (text, o = {}) => new TextRun({ text, font: FONT, size: SZ, ...o });
const B = (t) => run(t, { bold: true });
const I = (t) => run(t, { italics: true });
const C = (t) => new TextRun({ text: t, font: "Consolas", size: 20 });
const kids = (c) => (Array.isArray(c) ? c : [run(c)]);

const numberingConfigs = [
  { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 640, hanging: 280 } } } }] },
];
let nref = 0;
const numList = (items) => {
  const ref = "n" + nref++;
  numberingConfigs.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 340 } } } }] });
  return items.map((c) => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 50, line: 288 }, alignment: AlignmentType.JUSTIFIED, children: kids(c) }));
};
const p = (c, o = {}) => new Paragraph({ spacing: { after: 80, line: 288 }, alignment: AlignmentType.JUSTIFIED, ...o, children: kids(c) });
const h1 = (t) => new Paragraph({ spacing: { before: 240, after: 100 }, keepNext: true, children: [run(t, { bold: true, size: 26 })] });
const h2 = (t) => new Paragraph({ spacing: { before: 140, after: 80 }, keepNext: true, children: [run(t, { bold: true, italics: true })] });
const bl = (c) => new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 40, line: 288 }, alignment: AlignmentType.JUSTIFIED, children: kids(c) });
const gap = () => new Paragraph({ spacing: { after: 60 }, children: [] });
const tcap = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 }, keepNext: true, children: [run(t, { italics: true, size: 22 })] });

const cellB = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const cb = { top: cellB, bottom: cellB, left: cellB, right: cellB };
function table(cols, header, rows, centerCols = [], monoCols = [], keep = false, o = {}) {
  const sz = o.sz || 21;
  const total = cols.reduce((a, b) => a + b, 0);
  // keep = true: giữ cả bảng trên một trang (mọi đoạn trong ô, trừ hàng cuối, đều "keep with next")
  const mk = (text, w, head, i, kn) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders: cb, verticalAlign: VerticalAlign.CENTER,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    shading: head && o.shade !== false ? { fill: "EDEDED", type: ShadingType.CLEAR, color: "auto" } : undefined,
    children: String(text).split("\n").map((t) => new Paragraph({
      keepNext: kn,
      spacing: { after: 0, line: 252 },
      alignment: head || centerCols.includes(i) ? AlignmentType.CENTER : AlignmentType.LEFT,
      children: [!head && monoCols.includes(i) ? new TextRun({ text: t, font: "Consolas", size: 17 }) : run(t, { bold: head, size: sz })],
    })),
  });
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: cols, alignment: AlignmentType.CENTER,
    rows: [
      new TableRow({ tableHeader: true, children: header.map((t, i) => mk(t, cols[i], true, i, keep)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((t, i) => mk(t, cols[i], false, i, keep && ri < rows.length - 1)) })),
    ],
  });
}
function img(file, w, hgt, cap, capOpt = { italics: true, size: 22 }) {
  const png = fs.readFileSync(path.join(IMG, file));
  const svgPath = path.join(IMG, file.replace(/\.png$/, ".svg"));
  // 4 sơ đồ vẽ bằng Inkscape có bản SVG vector (chữ đã chuyển thành đường); ảnh chụp giao diện chỉ có PNG
  const pic = fs.existsSync(svgPath)
    ? new ImageRun({ type: "svg", data: fs.readFileSync(svgPath), fallback: { type: "png", data: png },
        transformation: { width: w, height: hgt }, altText: { title: cap, description: cap, name: file } })
    : new ImageRun({ type: "png", data: png, transformation: { width: w, height: hgt },
        altText: { title: cap, description: cap, name: file } });
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 40 }, keepNext: true, children: [pic] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 140 }, children: [run(cap, capOpt)] }),
  ];
}

const line = { style: BorderStyle.SINGLE, size: 6, color: "000000" };
const allB = { top: line, bottom: line, left: line, right: line };
const infoCell = (a, b) => new TableCell({ width: { size: CW, type: WidthType.DXA }, borders: allB, margins: { top: 40, bottom: 40, left: 100, right: 100 },
  children: [new Paragraph({ spacing: { after: 0 }, children: [B(a)] }), new Paragraph({ spacing: { after: 0 }, children: [B(b)] })] });
const svCell = (t, w) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: allB, margins: { top: 30, bottom: 30, left: 100, right: 100 },
  children: [new Paragraph({ spacing: { after: 0 }, children: [B(t)] })] });
const infoTable = new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: [6400, CW - 6400],
  rows: [1, 2, 3, 4, 5].map((i) => new TableRow({ children: [svCell(`Sinh viên ${i}: [Họ và tên]`, 6400), svCell("MSSV: [..........]", CW - 6400)] })) });


module.exports = { SCR, IMG, FONT, SZ, CW, run, B, I, C, kids, numberingConfigs, nref, numList, p, h1, h2, bl, gap, tcap, cellB, cb, table, img, line, allB, infoCell, svCell, infoTable };
