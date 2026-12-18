#!/usr/bin/env python3
"""Compile all generated Goodreads 3-min book breakdowns into a print-ready PDF master collection."""
import html
import os
import re
import subprocess
import urllib.parse

BASE_DIR = "/Users/weixiangxiang/Documents/antigravity/日常工具/goodreads-3min-books"
OUT_DIR = os.path.join(BASE_DIR, "千帆商品_100本精读总合集")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

EARLY_NAME_MAP = {
    "2015-01-Modern-Romance": "《现代罗曼史》",
    "2023-01-Poverty-by-America": "《美国制造的贫困》",
    "2024-01-The-Anxious-Generation": "《焦虑的一代》",
    "2025-01-Everything-Is-Tuberculosis": "《万物皆结核》",
}


def md_to_html(md_text: str) -> tuple[str, str]:
    """Convert clean book breakdown markdown to (title, html_body)."""
    lines = md_text.splitlines()
    title = ""
    body_lines = []
    skip_section = False

    for line in lines:
        s = line.strip()
        if s.startswith("## 公众号摘要") or s.startswith("## 标题"):
            skip_section = True
            continue
        if skip_section:
            if s.startswith("## ") and not s.startswith("## 公众号摘要"):
                skip_section = False
            else:
                continue
        if s.startswith("# ") and not title:
            title = s[2:].strip()
            continue
        if s in ("```text", "```"):
            continue
        body_lines.append(line)

    out = []
    in_ol = False
    in_ul = False
    in_refs = False

    def close_lists():
        nonlocal in_ol, in_ul
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_ul:
            out.append("</ul>")
            in_ul = False

    for raw in body_lines:
        s = raw.strip()
        if not s:
            close_lists()
            continue
        if s == "---":
            close_lists()
            out.append('<hr class="sep">')
            continue
        if s == "参考来源":
            close_lists()
            in_refs = True
            out.append('<div class="refs-title">参考来源</div>')
            continue
        if s.startswith("### "):
            close_lists()
            out.append(f'<h3>{html.escape(s[4:].strip())}</h3>')
            continue
        if s.startswith("## "):
            close_lists()
            heading = s[3:].strip()
            if heading == "正文":
                continue
            out.append(f'<h2>{html.escape(heading)}</h2>')
            continue
        if s.startswith("#") and "#" in s and " " in s and s.count("#") >= 3:
            # Xiaohongshu hashtags line - skip in PDF book
            continue

        m_ol = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                cls = ' class="refs"' if in_refs else ""
                out.append(f"<ol{cls}>")
                in_ol = True
            out.append(f"<li>{html.escape(m_ol.group(2))}</li>")
            continue

        m_ul = re.match(r"^[-*]\s+(.*)$", s)
        if m_ul:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{html.escape(m_ul.group(1))}</li>")
            continue

        close_lists()
        cls = ' class="ref-p"' if in_refs else ""
        out.append(f"<p{cls}>{html.escape(s)}</p>")

    close_lists()
    return title, "\n".join(out)


def collect_books():
    entries = []
    for root, dirs, files in os.walk(BASE_DIR):
        if any(skip in root for skip in ("账号资料", "小红书成图", "千帆商品")):
            continue
        target = None
        kind = "深度精读"
        if "公众号文章_最终版.md" in files:
            target = os.path.join(root, "公众号文章_最终版.md")
        elif "01-长文版_公众号知乎博客.md" in files:
            target = os.path.join(root, "01-长文版_公众号知乎博客.md")
        elif "小红书最终发布文案.md" in files:
            target = os.path.join(root, "小红书最终发布文案.md")
            kind = "三分钟精华版"
        if not target:
            continue

        rel = os.path.relpath(root, BASE_DIR)
        folder = os.path.basename(root)
        book_name = EARLY_NAME_MAP.get(folder, folder)
        if not book_name.startswith("《"):
            book_name = f"《{book_name}》"

        raw = open(target, encoding="utf-8").read()
        cn_count = len(re.findall(r"[\u4e00-\u9fff]", raw))
        title, body_html = md_to_html(raw)
        if not title or title.startswith("小红书最终发布文案"):
            # Extract title from ## 标题 if Xiaohongshu file
            m_t = re.search(r"## 标题\s+(?:```text\s+)?([^\n`]+)", raw)
            title = m_t.group(1).strip() if m_t else f"{book_name} 核心精读"

        # Sort deep-reads first, then concise editions, chronologically
        sort_key = (0 if kind == "深度精读" else 1, rel)
        entries.append({
            "sort_key": sort_key,
            "rel": rel,
            "book_name": book_name,
            "title": title,
            "kind": kind,
            "cn_count": cn_count,
            "body_html": body_html,
        })

    entries.sort(key=lambda x: x["sort_key"])
    return entries


def build_pdf():
    os.makedirs(OUT_DIR, exist_ok=True)
    books = collect_books()
    total_books = len(books)
    total_chars = sum(b["cn_count"] for b in books)
    deep_count = sum(1 for b in books if b["kind"] == "深度精读")
    print(f"Compiling {total_books} books ({deep_count} deep essays), ~{total_chars:,} Chinese chars...")

    toc_items = []
    book_sections = []
    for i, b in enumerate(books, 1):
        num = f"{i:03d}"
        toc_items.append(
            f'<a class="toc-row" href="#book-{num}">'
            f'<span class="toc-num">{num}</span>'
            f'<span class="toc-book">{html.escape(b["book_name"])}</span>'
            f'<span class="toc-title">{html.escape(b["title"])}</span>'
            f'<span class="toc-tag">{b["kind"]}</span>'
            f'</a>'
        )
        book_sections.append(
            f'<article class="chapter" id="book-{num}">'
            f'<div class="chap-meta">'
            f'<span class="chap-num">NO.{num}</span>'
            f'<span class="chap-book">{html.escape(b["book_name"])}</span>'
            f'<span class="chap-kind">{b["kind"]}</span>'
            f'</div>'
            f'<h1 class="chap-title">{html.escape(b["title"])}</h1>'
            f'<div class="chap-body">{b["body_html"]}</div>'
            f'</article>'
        )

    doc_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>Goodreads 海外年度榜首 {total_books} 本理性精读总合集</title>
<style>
  @page {{
    size: A4;
    margin: 22mm 20mm 22mm 20mm;
  }}
  @page :first {{
    margin: 0;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    color: #1F1F1D;
    line-height: 1.82;
    font-size: 10.5pt;
    background: #FFFFFF;
  }}

  /* Cover Page */
  .cover-page {{
    width: 210mm;
    height: 297mm;
    background: #F6F3EC;
    display: flex;
    page-break-after: always;
    position: relative;
  }}
  .cover-spine {{
    width: 14mm;
    background: #B83A2A;
    flex-shrink: 0;
  }}
  .cover-inner {{
    flex: 1;
    padding: 26mm 22mm 22mm 22mm;
    display: flex;
    flex-direction: column;
  }}
  .cover-top {{
    display: flex;
    justify-content: space-between;
    padding-bottom: 6mm;
    border-bottom: 1.5pt solid #181818;
    font-size: 10pt;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #1D5A61;
    margin-bottom: 24mm;
  }}
  .cover-kicker {{
    display: inline-block;
    align-self: flex-start;
    background: #B83A2A;
    color: #FFF;
    padding: 3mm 6mm;
    border-radius: 2mm;
    font-size: 11pt;
    font-weight: 700;
    letter-spacing: 0.1em;
    margin-bottom: 10mm;
  }}
  .cover-h1 {{
    font-family: "Songti SC", "STSong", serif;
    font-size: 36pt;
    font-weight: 800;
    line-height: 1.24;
    color: #181818;
    margin-bottom: 10mm;
  }}
  .cover-h1 .accent {{ color: #B83A2A; }}
  .cover-sub {{
    font-size: 13pt;
    line-height: 1.7;
    color: #4A4A46;
    margin-bottom: 18mm;
  }}
  .cover-stats {{
    display: flex;
    gap: 6mm;
    margin-bottom: 18mm;
  }}
  .cover-stat {{
    flex: 1;
    background: #FFFFFF;
    border: 1pt solid #DED9CC;
    border-radius: 3mm;
    padding: 6mm;
  }}
  .cover-stat-num {{
    font-size: 20pt;
    font-weight: 800;
    color: #B83A2A;
    line-height: 1.15;
    margin-bottom: 2mm;
  }}
  .cover-stat-num.teal {{ color: #1D5A61; }}
  .cover-stat-num.dark {{ color: #181818; }}
  .cover-stat-lbl {{
    font-size: 9pt;
    color: #555;
  }}
  .cover-foot {{
    margin-top: auto;
    padding-top: 6mm;
    border-top: 1pt solid #D8D2C5;
    display: flex;
    justify-content: space-between;
    font-size: 10pt;
    color: #4A4A46;
  }}

  /* Foreword */
  .foreword {{
    page-break-after: always;
    padding-top: 8mm;
  }}
  .section-kicker {{
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: #1D5A61;
    margin-bottom: 3mm;
  }}
  .section-h1 {{
    font-family: "Songti SC", "STSong", serif;
    font-size: 22pt;
    font-weight: 800;
    color: #181818;
    margin-bottom: 8mm;
    padding-bottom: 4mm;
    border-bottom: 1.5pt solid #181818;
  }}
  .foreword p {{
    margin-bottom: 4.5mm;
    color: #333;
  }}
  .copyright-box {{
    margin-top: 10mm;
    background: #F6F3EC;
    border-left: 3pt solid #B83A2A;
    padding: 5mm 6mm;
    font-size: 9.5pt;
    color: #4A4A46;
  }}

  /* TOC */
  .toc-page {{
    page-break-after: always;
  }}
  .toc-list {{
    display: flex;
    flex-direction: column;
    gap: 1.8mm;
  }}
  .toc-row {{
    display: flex;
    align-items: baseline;
    gap: 3mm;
    text-decoration: none;
    color: #1F1F1D;
    padding: 1.4mm 0;
    border-bottom: 0.5pt dashed #E2DDD3;
    font-size: 9pt;
    line-height: 1.4;
  }}
  .toc-num {{
    width: 9mm;
    font-weight: 700;
    color: #B83A2A;
    flex-shrink: 0;
  }}
  .toc-book {{
    width: 44mm;
    font-weight: 700;
    color: #181818;
    flex-shrink: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .toc-title {{
    flex: 1;
    color: #4A4A46;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .toc-tag {{
    font-size: 7.5pt;
    color: #1D5A61;
    flex-shrink: 0;
  }}

  /* Chapters */
  .chapter {{
    page-break-before: always;
  }}
  .chap-meta {{
    display: flex;
    align-items: center;
    gap: 4mm;
    padding-bottom: 3mm;
    border-bottom: 1.2pt solid #181818;
    margin-bottom: 5mm;
    font-size: 9pt;
  }}
  .chap-num {{
    font-weight: 800;
    color: #B83A2A;
    letter-spacing: 0.08em;
  }}
  .chap-book {{
    font-weight: 700;
    color: #181818;
  }}
  .chap-kind {{
    margin-left: auto;
    font-size: 8pt;
    padding: 0.8mm 2.5mm;
    border-radius: 2mm;
    background: #E5F0F1;
    color: #1D5A61;
    font-weight: 700;
  }}
  .chap-title {{
    font-family: "Songti SC", "STSong", serif;
    font-size: 18pt;
    font-weight: 800;
    line-height: 1.35;
    color: #181818;
    margin-bottom: 6mm;
  }}
  .chap-body h2 {{
    font-family: "Songti SC", "STSong", serif;
    font-size: 13pt;
    font-weight: 800;
    color: #1D5A61;
    margin-top: 6mm;
    margin-bottom: 3mm;
    page-break-after: avoid;
  }}
  .chap-body h3 {{
    font-size: 11.5pt;
    font-weight: 700;
    color: #181818;
    margin-top: 4.5mm;
    margin-bottom: 2.5mm;
    page-break-after: avoid;
  }}
  .chap-body p {{
    margin-bottom: 3.8mm;
    text-align: justify;
  }}
  .chap-body ol, .chap-body ul {{
    margin: 2mm 0 4mm 6mm;
  }}
  .chap-body li {{
    margin-bottom: 2mm;
  }}
  .sep {{
    border: none;
    border-top: 0.8pt solid #DED9CC;
    margin: 6mm 0 4mm;
  }}
  .refs-title {{
    font-size: 9pt;
    font-weight: 700;
    color: #7C7971;
    margin-bottom: 2mm;
  }}
  .refs, .ref-p {{
    font-size: 8.5pt;
    line-height: 1.55;
    color: #666;
  }}
</style>
</head>
<body>

<section class="cover-page">
  <div class="cover-spine"></div>
  <div class="cover-inner">
    <div class="cover-top">
      <span>GOODREADS CHOICE AWARDS</span>
      <span>三分钟海外拆书 · 原创合集</span>
    </div>
    <div class="cover-kicker">历年榜首非虚构全库</div>
    <h1 class="cover-h1">海外年度榜首<br><span class="accent">{total_books} 本</span> 理性精读合集</h1>
    <p class="cover-sub">
      横跨社科 · 商业 · 科技 · 历史 · 医学 · 心理学与女性议题<br>
      拒绝鸡汤与流水账，每本只留核心反常识、底层机制与海外正反书评
    </p>
    <div class="cover-stats">
      <div class="cover-stat">
        <div class="cover-stat-num">{total_books} 本</div>
        <div class="cover-stat-lbl">Goodreads 历年榜首与高分前列</div>
      </div>
      <div class="cover-stat">
        <div class="cover-stat-num teal">{total_chars // 10000}.{ (total_chars % 10000) // 1000 }万+</div>
        <div class="cover-stat-lbl">原创深度拆解汉字总量</div>
      </div>
      <div class="cover-stat">
        <div class="cover-stat-num dark">目录直达</div>
        <div class="cover-stat-lbl">手机 / 平板 / 电脑点击跳转阅读</div>
      </div>
    </div>
    <div class="cover-foot">
      <span>出品：三分钟海外拆书</span>
      <span>原创精读笔记 · 仅供个人学习使用</span>
    </div>
  </div>
</section>

<section class="foreword">
  <div class="section-kicker">FOREWORD &amp; GUIDE</div>
  <h1 class="section-h1">前言与使用指南</h1>
  <p>欢迎阅读这本《Goodreads 海外年度榜首 {total_books} 本理性精读合集》。全书共收录 {total_books} 本在海外最大读书社区 Goodreads 年度榜单（Choice Awards）中位居榜首或决赛前列的高分非虚构、历史传记、科普与优质回忆录，累计正文超过 {total_chars // 10000} 万字。</p>
  <p>市面上的快餐拆书常常只剩几句鸡汤金句，而动辄四五百页的英文原版专著又很难在碎片时间里啃完。这本合集只做三件事：第一，拎出全书最值钱的反常识事实与核心论证骨架；第二，把关键的历史案例、商业账本或科学实验讲透；第三，同时还原 Goodreads 评论区与专业媒体里的高赞好评与犀利差评，帮你用三分钟判断一本书到底值不值得花时间读原版。</p>
  <p><strong>高效阅读建议：</strong>本 PDF 目录支持点击跳转。你可以每天通勤或睡前任选 1–2 本感兴趣的书目点开阅读，先建立跨学科的认知坐标，遇到真正戳中你的题目再去买正版原书精读。</p>
  <div class="copyright-box">
    <strong>原创与版权说明：</strong>本手册全部内容均为「三分钟海外拆书」基于公开出版信息、媒体书评与读者社区口碑独立撰写的原创中文精读笔记与书评梳理，不包含任何原版图书扫描件、整本翻译或盗版电子书内容。仅供购买者个人学习与阅读参考，请勿二次倒卖或公开搬运传播。
  </div>
</section>

<section class="toc-page">
  <div class="section-kicker">TABLE OF CONTENTS</div>
  <h1 class="section-h1">全书总目录（共 {total_books} 本，点击直达）</h1>
  <div class="toc-list">
    {"".join(toc_items)}
  </div>
</section>

{"".join(book_sections)}

</body>
</html>
"""

    html_out = os.path.join(OUT_DIR, "合集排版源文件.html")
    pdf_out = os.path.join(OUT_DIR, f"Goodreads海外榜首{total_books}本理性精读总合集.pdf")
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(doc_html)

    file_url = "file://" + urllib.parse.quote(os.path.abspath(html_out))
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--user-data-dir=/tmp/chrome-xhs-render",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_out}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    size = os.path.getsize(pdf_out) if os.path.exists(pdf_out) else 0
    print(f"PDF generated: rc={res.returncode} size={size:,} bytes -> {pdf_out}")
    if res.returncode != 0 or size == 0:
        raise RuntimeError(res.stderr[-400:])


if __name__ == "__main__":
    build_pdf()
