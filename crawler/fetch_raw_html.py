# -*- coding: utf-8 -*-
"""生成真·原始数据集：按 policies_all.csv 的 URL 重新抓取未清洗网页。

输出：
  data/raw/html/{id:04d}.html    原始网页完整 HTML（原样保存，不解析、不修改）
  data/raw/raw_records.csv       原始数据集（元数据 + 未清洗的正文容器原始 HTML）
"""
import csv
import os
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
HTML_DIR = os.path.join(RAW, "html")
os.makedirs(HTML_DIR, exist_ok=True)

FIELDS = ["id", "title", "publish_date", "year", "source", "doc_number",
          "url", "raw_content", "raw_html_path"]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36"}
_tls = threading.local()


def session():
    if not hasattr(_tls, "s"):
        s = requests.Session()
        s.headers.update(UA)
        _tls.s = s
    return _tls.s


def fetch_one(row):
    rid = row["id"]
    url = row["url"]
    html_path = os.path.join(HTML_DIR, f"{int(rid):04d}.html")
    raw_html = None
    for attempt in range(3):
        try:
            r = session().get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 1000:
                r.encoding = "utf-8"
                raw_html = r.text
                break
        except Exception:
            pass
        time.sleep(0.6 * (attempt + 1))
    if raw_html is None:
        return dict(row, raw_content="", raw_html_path="", status="failed")

    # 完整网页原样落盘
    with open(html_path, "w", encoding="utf-8", newline="") as f:
        f.write(raw_html)
    soup = BeautifulSoup(raw_html, "html.parser")
    box = soup.select_one("div.gsj_htmlcon_bot")
    # decode_contents() 保留原始 HTML 标签、实体、空白字符，不做任何清洗
    raw_content = box.decode_contents() if box else ""
    return dict(row, raw_content=raw_content,
                raw_html_path=f"data/raw/html/{int(rid):04d}.html",
                status="ok" if raw_content else "no_body")


def main():
    with open(os.path.join(RAW, "policies_all.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    print(f"待抓取原始网页：{len(rows)} 篇", flush=True)

    results = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(fetch_one, r): r for r in rows}
        done = 0
        for fut in as_completed(futs):
            rec = fut.result()
            results[rec["id"]] = rec
            done += 1
            if done % 50 == 0 or done == len(rows):
                print(f"  已抓取 {done}/{len(rows)}", flush=True)

    ordered = [results[r["id"]] for r in rows]
    ok = sum(1 for r in ordered if r["status"] == "ok")
    with open(os.path.join(RAW, "raw_records.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(ordered)

    print(f"原始数据集已生成：data/raw/raw_records.csv，共 {len(ordered)} 条，正文容器抓取成功 {ok} 条")
    print(f"原始网页 HTML 目录：data/raw/html/")


if __name__ == "__main__":
    main()
