#!/usr/bin/env python3
"""Render 6 Xiaohongshu 1080x1440 PNG cards from a book's 小红书卡片_最终版.html."""
import os
import subprocess
import sys
import urllib.parse

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CARD_NAMES = [
    (1, "01_封面.png"),
    (2, "02_核心反常识.png"),
    (3, "03_关键脉络.png"),
    (4, "04_机制拆解.png"),
    (5, "05_海外书评.png"),
    (6, "06_阅读决策.png"),
]


def render_book(book_dir: str) -> None:
    html_path = os.path.join(book_dir, "小红书卡片_最终版.html")
    if not os.path.exists(html_path):
        raise FileNotFoundError(f"Missing HTML template: {html_path}")
    out_dir = book_dir
    os.makedirs(out_dir, exist_ok=True)
    file_url = "file://" + urllib.parse.quote(os.path.abspath(html_path))

    for idx, fname in CARD_NAMES:
        out_path = os.path.join(out_dir, fname)
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--user-data-dir=/tmp/chrome-xhs-render",
            "--hide-scrollbars",
            "--window-size=1080,1440",
            "--force-device-scale-factor=1",
            f"--screenshot={out_path}",
            f"{file_url}?card={idx}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        size = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        print(f"{os.path.basename(book_dir)}/{fname}: rc={res.returncode} size={size}")
        if res.returncode != 0 or size == 0:
            raise RuntimeError(f"Failed rendering {out_path}: {res.stderr[-300:]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 render_cards.py <book_dir> [<book_dir> ...]")
        sys.exit(1)
    for d in sys.argv[1:]:
        render_book(d)
