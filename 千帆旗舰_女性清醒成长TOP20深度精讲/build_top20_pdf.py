#!/usr/bin/env python3
"""Compile the 20 verified female-centered deep breakdowns into a flagship hardcover PDF."""
import glob
import html
import os
import re
import subprocess
import urllib.parse

DIR = "/Users/weixiangxiang/Documents/antigravity/日常工具/goodreads-3min-books/千帆旗舰_女性清醒成长TOP20深度精讲"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

VOLUMES = [
    ("第一辑", "看见结构与偏见", "01–05", range(1, 6)),
    ("第二辑", "身体、权利与法律抗争", "06–10", range(6, 11)),
    ("第三辑", "原生家庭与亲密边界", "11–15", range(11, 16)),
    ("第四辑", "职场突围与专业硬实力", "16–20", range(16, 21)),
]


def md_to_html(md_text: str) -> tuple[str, str]:
    lines = md_text.splitlines()
    title = ""
    out = []
    in_ol = False
    in_ul = False
    in_bq = False
    in_refs = False

    def close_all():
        nonlocal in_ol, in_ul, in_bq
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_bq:
            out.append("</blockquote>")
            in_bq = False

    def fmt_inline(t: str) -> str:
        t = html.escape(t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
        return t

    for raw in lines:
        s = raw.strip()
        if not s:
            close_all()
            continue
        if s.startswith("# ") and not title:
            title = s[2:].strip()
            continue
        if s == "---":
            close_all()
            out.append('<hr class="sep">')
            continue
        if s == "参考来源":
            close_all()
            in_refs = True
            out.append('<div class="refs-title">参考来源</div>')
            continue
        if s.startswith("### "):
            close_all()
            out.append(f"<h3>{fmt_inline(s[4:].strip())}</h3>")
            continue
        if s.startswith("## "):
            close_all()
            out.append(f"<h2>{fmt_inline(s[3:].strip())}</h2>")
            continue
        if s.startswith("> "):
            if in_ol or in_ul:
                close_all()
            if not in_bq:
                out.append("<blockquote>")
                in_bq = True
            out.append(f"<p>{fmt_inline(s[2:].strip())}</p>")
            continue

        m_ol = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m_ol:
            if in_ul or in_bq:
                close_all()
            if not in_ol:
                cls = ' class="refs"' if in_refs else ""
                out.append(f"<ol{cls}>")
                in_ol = True
            out.append(f"<li>{fmt_inline(m_ol.group(2))}</li>")
            continue

        m_ul = re.match(r"^[-*]\s+(.*)$", s)
        if m_ul:
            if in_ol or in_bq:
                close_all()
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{fmt_inline(m_ul.group(1))}</li>")
            continue

        close_all()
        cls = ' class="ref-p"' if in_refs else ""
        out.append(f"<p{cls}>{fmt_inline(s)}</p>")

    close_all()
    return title, "\n".join(out)


def main():
    files = sorted(glob.glob(os.path.join(DIR, "[0-2][0-9]_*.md")))
    assert len(files) == 20, f"Expected 20 files, got {len(files)}"

    books = []
    total_chars = 0
    for idx, fpath in enumerate(files, 1):
        raw = open(fpath, encoding="utf-8").read()
        cn = len(re.findall(r"[\u4e00-\u9fff]", raw))
        total_chars += cn
        title, body_html = md_to_html(raw)
        books.append((idx, title, cn, body_html))

    toc_html = []
    body_parts = []
    for vol_num, vol_title, vol_range, idxs in VOLUMES:
        toc_html.append(f'<div class="toc-vol">{vol_num} · {vol_title}（{vol_range}）</div>')
        body_parts.append(
            f'<section class="vol-divider">'
            f'<div class="vol-kicker">{vol_num}</div>'
            f'<h1 class="vol-h1">{vol_title}</h1>'
            f'<div class="vol-range">收录第 {vol_range} 本深度精讲</div>'
            f'</section>'
        )
        for idx in idxs:
            _, title, cn, bhtml = books[idx - 1]
            num = f"{idx:02d}"
            toc_html.append(
                f'<a class="toc-row" href="#b-{num}">'
                f'<span class="toc-num">{num}</span>'
                f'<span class="toc-t">{html.escape(title)}</span>'
                f'<span class="toc-c">{cn:,} 字</span>'
                f'</a>'
            )
            body_parts.append(
                f'<article class="chapter" id="b-{num}">'
                f'<div class="chap-meta"><span class="chap-num">{vol_num} · NO.{num}</span><span class="chap-cn">约 {cn:,} 字深度精讲</span></div>'
                f'<h1 class="chap-title">{html.escape(title)}</h1>'
                f'<div class="chap-body">{bhtml}</div>'
                f'</article>'
            )

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>女性清醒成长 TOP 20 深度精讲旗舰版</title>
<style>
  @page {{ size: A4; margin: 22mm 20mm; }}
  @page :first {{ margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: "PingFang SC", "Hiragino Sans GB", sans-serif; color: #1F1F1D; line-height: 1.84; font-size: 10.5pt; background: #FFF; }}
  .cover {{ width: 210mm; height: 297mm; background: #F6F3EC; display: flex; page-break-after: always; }}
  .spine {{ width: 15mm; background: #B83A2A; flex-shrink: 0; }}
  .c-in {{ flex: 1; padding: 26mm 22mm 22mm; display: flex; flex-direction: column; }}
  .c-top {{ display: flex; justify-content: space-between; padding-bottom: 6mm; border-bottom: 1.5pt solid #181818; font-size: 10pt; font-weight: 700; letter-spacing: 0.14em; color: #1D5A61; margin-bottom: 24mm; }}
  .c-badge {{ align-self: flex-start; background: #181818; color: #F6F3EC; padding: 3mm 6mm; border-radius: 2mm; font-size: 10.5pt; font-weight: 700; letter-spacing: 0.1em; margin-bottom: 10mm; }}
  .c-h1 {{ font-family: "Songti SC", "STSong", serif; font-size: 36pt; font-weight: 800; line-height: 1.24; color: #181818; margin-bottom: 10mm; }}
  .c-h1 .hl {{ color: #B83A2A; }}
  .c-sub {{ font-size: 12.5pt; line-height: 1.7; color: #4A4A46; margin-bottom: 16mm; }}
  .c-stats {{ display: flex; gap: 6mm; margin-bottom: 18mm; }}
  .c-stat {{ flex: 1; background: #FFF; border: 1pt solid #DED9CC; border-radius: 3mm; padding: 6mm; }}
  .c-num {{ font-size: 20pt; font-weight: 800; color: #B83A2A; margin-bottom: 2mm; }}
  .c-num.t {{ color: #1D5A61; }}
  .c-num.d {{ color: #181818; }}
  .c-lbl {{ font-size: 9pt; color: #555; }}
  .c-foot {{ margin-top: auto; padding-top: 6mm; border-top: 1pt solid #D8D2C5; display: flex; justify-content: space-between; font-size: 10pt; color: #4A4A46; }}
  .toc-page {{ page-break-after: always; }}
  .sec-h1 {{ font-family: "Songti SC", "STSong", serif; font-size: 22pt; font-weight: 800; color: #181818; margin-bottom: 8mm; padding-bottom: 4mm; border-bottom: 1.5pt solid #181818; }}
  .toc-vol {{ font-size: 11pt; font-weight: 800; color: #1D5A61; margin-top: 5mm; margin-bottom: 2mm; }}
  .toc-row {{ display: flex; align-items: baseline; gap: 3mm; text-decoration: none; color: #1F1F1D; padding: 1.8mm 0; border-bottom: 0.5pt dashed #E2DDD3; font-size: 9.5pt; }}
  .toc-num {{ width: 8mm; font-weight: 800; color: #B83A2A; }}
  .toc-t {{ flex: 1; font-weight: 600; }}
  .toc-c {{ font-size: 8.5pt; color: #7C7971; }}
  .vol-divider {{ page-break-before: always; page-break-after: always; height: 240mm; display: flex; flex-direction: column; justify-content: center; border-left: 4pt solid #B83A2A; padding-left: 14mm; }}
  .vol-kicker {{ font-size: 12pt; font-weight: 800; letter-spacing: 0.16em; color: #B83A2A; margin-bottom: 5mm; }}
  .vol-h1 {{ font-family: "Songti SC", "STSong", serif; font-size: 32pt; font-weight: 800; color: #181818; margin-bottom: 6mm; }}
  .vol-range {{ font-size: 11pt; color: #7C7971; }}
  .chapter {{ page-break-before: always; }}
  .chap-meta {{ display: flex; justify-content: space-between; padding-bottom: 3mm; border-bottom: 1.2pt solid #181818; margin-bottom: 5mm; font-size: 9pt; font-weight: 700; color: #1D5A61; }}
  .chap-num {{ color: #B83A2A; }}
  .chap-title {{ font-family: "Songti SC", "STSong", serif; font-size: 19pt; font-weight: 800; line-height: 1.35; margin-bottom: 6mm; }}
  .chap-body h2 {{ font-family: "Songti SC", "STSong", serif; font-size: 13.5pt; font-weight: 800; color: #1D5A61; margin-top: 7mm; margin-bottom: 3mm; page-break-after: avoid; }}
  .chap-body h3 {{ font-size: 11.5pt; font-weight: 700; color: #181818; margin-top: 5mm; margin-bottom: 2.5mm; page-break-after: avoid; }}
  .chap-body p {{ margin-bottom: 3.8mm; text-align: justify; }}
  .chap-body blockquote {{ background: #F6F3EC; border-left: 3pt solid #B83A2A; padding: 3.5mm 5mm; margin: 3.5mm 0 4.5mm; font-size: 9.8pt; color: #333; }}
  .chap-body blockquote p:last-child {{ margin-bottom: 0; }}
  .chap-body ol, .chap-body ul {{ margin: 2mm 0 4mm 6mm; }}
  .chap-body li {{ margin-bottom: 2.5mm; }}
  .sep {{ border: none; border-top: 0.8pt solid #DED9CC; margin: 6mm 0 4mm; }}
  .refs-title {{ font-size: 9pt; font-weight: 700; color: #7C7971; margin-bottom: 2mm; }}
  .refs, .ref-p {{ font-size: 8.5pt; line-height: 1.55; color: #666; }}
</style>
</head>
<body>
<section class="cover">
  <div class="spine"></div>
  <div class="c-in">
    <div class="c-top"><span>GOODREADS CHOICE AWARDS</span><span>旗舰深度精讲系列</span></div>
    <div class="c-badge">四大专题 · 20 本全书级深拆</div>
    <h1 class="c-h1">女性清醒成长<br><span class="hl">TOP 20</span> 深度精讲</h1>
    <p class="c-sub">看见结构与偏见 · 身体与法律抗争 · 原生家庭与边界 · 职场专业突围<br>每本 5000 字级六大模块深拆：全书骨架 × 硬核实证 × 跨书对照 × 正反辩论 × 金句精译 × 落地清单</p>
    <div class="c-stats">
      <div class="c-stat"><div class="c-num">20 本</div><div class="c-lbl">Goodreads 历年高分女性非虚构</div></div>
      <div class="c-stat"><div class="c-num t">{total_chars // 10000}.{(total_chars % 10000) // 1000}万+</div><div class="c-lbl">去 AI 味原创深度正文</div></div>
      <div class="c-stat"><div class="c-num d">点击直达</div><div class="c-lbl">手机 / 平板 / 电脑通用 PDF</div></div>
    </div>
    <div class="c-foot"><span>出品：三分钟海外拆书</span><span>原创读书精讲笔记 · 仅供个人学习使用</span></div>
  </div>
</section>

<section class="toc-page">
  <h1 class="sec-h1">全书总目录（4 大辑 · 20 本点击直达）</h1>
  {"".join(toc_html)}
</section>

{"".join(body_parts)}
</body>
</html>
"""
    html_out = os.path.join(DIR, "女性TOP20旗舰排版源文件.html")
    pdf_out = os.path.join(DIR, "女性清醒成长TOP20深度精讲旗舰版.pdf")
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(doc)
    url = "file://" + urllib.parse.quote(os.path.abspath(html_out))
    res = subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--user-data-dir=/tmp/chrome-xhs-render",
        "--no-pdf-header-footer", f"--print-to-pdf={pdf_out}", url
    ], capture_output=True, text=True)
    size = os.path.getsize(pdf_out) if os.path.exists(pdf_out) else 0
    print(f"Flagship PDF: rc={res.returncode} size={size:,} bytes ({total_chars:,} chars)")


if __name__ == "__main__":
    main()
