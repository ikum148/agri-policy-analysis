# -*- coding: utf-8 -*-
"""农业农村部政府信息公开政策文本采集器（2020-2025）

数据源：https://www.moa.gov.cn/govpublic/gjjs/ -> gov_list_ad_media_new.jsp
输出：data/raw/policies_all.csv, data/raw/policies.csv, data/raw/quality_report.json
"""
import csv
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
os.makedirs(RAW, exist_ok=True)

LIST_URL = "https://www.moa.gov.cn/govsearch/gov_list_ad_media_new.jsp"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 正式政策文件标题特征
KEEP = ("通知", "意见", "方案", "规划", "办法", "决定", "行动计划", "措施", "细则", "指导意见", "实施方案")
# 明显非政策正文 / 事务性公告
DROP = ("公示", "名单", "预算", "决算", "答复", "人事", "解读", "征求意见", "新闻",
        "批复", "招标", "采购", "招聘", "考试", "培训", "展会", "活动计划", "调研",
        "简报", "通报", "表彰", "立项", "验收", "认定", "登记", "年审", "年报",
        "工作总结", "会议", "纪律", "处分", "案件", "听证", "公告")
# 主题相关性（涉农政策）
TOPIC = ("农业", "农村", "农民", "粮食", "乡村", "农田", "农机", "种业", "耕地",
         "农产品", "畜牧", "渔业", "兽医", "肥料", "农药", "种子", "智慧农业",
         "集体经济", "合作社", "家庭农场", "帮扶", "脱贫", "种养", "粮油", "菜篮子",
         "农产品质量", "农业保险", "农业机械", "设施农业", "产后", "农垦", "农机购置")


def session():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def fetch(s, url, encoding="utf-8", retries=3):
    for i in range(retries):
        try:
            r = s.get(url, timeout=30)
            r.encoding = encoding
            if r.status_code == 200:
                return r.text
        except Exception:
            pass
        time.sleep(0.6 * (i + 1))
    return None


def _list_page(s, year, page):
    params = {
        "SType": "3",
        "fbrq1": f"{year}.01.01",
        "fbrq2": f"{year}.12.31",
        "order": "-PubDate,-fileNum",
        "page": str(page),
    }
    for attempt in range(3):
        try:
            r = s.get(LIST_URL, params=params, timeout=25)
            r.encoding = "utf-8"  # HTTP 头为 UTF-8，页面 meta 的 GBK 是错的
            if r.status_code == 200:
                return r.text
        except Exception:
            pass
        time.sleep(0.4 * (attempt + 1))
    return None


def _parse_list(html):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for li in soup.select("#documentContainer li"):
        a = li.find("a", href=re.compile(r"\.htm"))
        if not a:
            continue
        href = a["href"].split("?")[0]
        if not href.startswith("http"):
            href = urljoin("https://www.moa.gov.cn/govsearch/", href)
        dm = re.search(r"发布时间[:：]\s*(\d{4})\.(\d{2})\.(\d{2})", li.get_text(" ", strip=True))
        ldate = f"{dm.group(1)}-{dm.group(2)}-{dm.group(3)}" if dm else ""
        rows.append((a.get_text(" ", strip=True), href, ldate))
    return rows


def get_year_list(s, year, max_pages=95):
    #按年份分页取列表（并发），返回 [(list_title, url, list_date)]
    first = _list_page(s, year, 1)
    if not first:
        return []
    m = re.search(r"var m_nRecordCount\s*=\s*(\d+)", first)
    total = int(m.group(1)) if m else 0
    p1 = _parse_list(first)
    per_page = len(p1) or 6
    need_pages = min(max_pages, max(1, (total + per_page - 1) // per_page)) if total else max_pages
    out = list(p1)
    if need_pages > 1:
        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(_list_page, session(), year, p): p for p in range(2, need_pages + 1)}
            for fut in as_completed(futs):
                html = fut.result()
                if html:
                    out.extend(_parse_list(html))
    print(f"  [{year}] 列表 {len(out)}/{total} 条（读取 {need_pages} 页）", flush=True)
    return out


def title_ok(title):
    if not title:
        return False
    if any(k in title for k in DROP):
        return False
    if not (any(k in title for k in KEEP) and any(k in title for k in TOPIC)):
        return False
    return True


def parse_article(s, url):
    html = fetch(s, url, encoding="utf-8")
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    def grab(sel):
        el = soup.select_one(sel)
        return el.get_text(" ", strip=True) if el else ""

    title = grab("div.gsj_htmlcon h2.xxgk_title") or grab("h1") or grab("title")
    date_raw = grab("p.pubtime") or grab("dl.tb6 dd")
    dm = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", date_raw)
    if not dm:
        dm = re.search(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", date_raw)
    pub = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}" if dm else ""
    doc_no = grab("dl.tb4 dd")
    unit = grab("dl.tb2 dd")
    body = soup.select_one("div.gsj_htmlcon_bot") or soup.select_one("div.Custom_UnionStyle")
    if not body:
        return None
    for el in body.find_all(["script", "style", "a"]):
        el.decompose()
    for p in body.find_all(["p", "div"]):
        if "相关新闻" in p.get_text():
            p.decompose()
    content = re.sub(r"\s+", " ", body.get_text(" ", strip=True)).strip()
    content = content.replace("\xa0", " ")
    return {
        "title": title.strip(),
        "publish_date": pub,
        "year": pub[:4] if pub else "",
        "source": ("农业农村部-" + unit) if unit else "农业农村部",
        "doc_number": doc_no,
        "url": url,
        "content": content,
    }


def main():
    s = session()
    candidates = []
    print("=== 1. 拉取 2020-2025 年政策列表 ===", flush=True)
    for year in range(2020, 2026):
        rows = get_year_list(s, year)
        picked = [(t, u, d) for (t, u, d) in rows if title_ok(t)]
        print(f"  {year}: 列表 {len(rows)} 条 -> 初筛 {len(picked)} 条", flush=True)
        candidates.extend(picked)
    # 列表去重
    seen, uniq = set(), []
    for t, u, d in candidates:
        if u not in seen:
            seen.add(u)
            uniq.append((t, u, d))
    print(f"候选总数（去重后）：{len(uniq)}", flush=True)

    print("=== 2. 抓取正文与元数据 ===", flush=True)
    records = []
    failed = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(parse_article, session(), u): (t, u, d) for (t, u, d) in uniq}
        for i, fut in enumerate(as_completed(futs), 1):
            t, u, d = futs[fut]
            try:
                rec = fut.result()
            except Exception:
                rec = None
            if rec and rec["publish_date"] and rec["year"] in {"2020", "2021", "2022", "2023", "2024", "2025"}:
                if len(rec["content"]) >= 300:
                    rec["list_date"] = d
                    records.append(rec)
            else:
                failed += 1
            if i % 50 == 0:
                print(f"  已处理 {i}/{len(uniq)}，有效 {len(records)}，失败/剔除 {failed}", flush=True)

    # 按 url 与 标题+日期 去重
    seen_u, seen_t, dedup = set(), set(), []
    for r in records:
        key = (r["title"], r["publish_date"])
        if r["url"] in seen_u or key in seen_t:
            continue
        seen_u.add(r["url"])
        seen_t.add(key)
        dedup.append(r)
    dedup.sort(key=lambda x: (x["year"], x["publish_date"], x["title"]))
    print(f"正文有效记录：{len(dedup)}（去重 {len(records)-len(dedup)} 条）", flush=True)

    # 全量保存
    fields = ["id", "title", "publish_date", "year", "source", "doc_number", "url", "content"]
    for i, r in enumerate(dedup, 1):
        r["id"] = i
    all_path = os.path.join(RAW, "policies_all.csv")
    with open(all_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(dedup)

    # 年度均衡抽样：每年最多 50 篇，优先有文号 + 正文较长者，控制在 150-300 篇
    by_year = {}
    for r in dedup:
        by_year.setdefault(r["year"], []).append(r)
    balanced = []
    for yr in sorted(by_year):
        items = sorted(by_year[yr], key=lambda x: (bool(x["doc_number"]), len(x["content"])), reverse=True)[:50]
        balanced.extend(items)
    balanced.sort(key=lambda x: (x["year"], x["publish_date"], x["title"]))
    for i, r in enumerate(balanced, 1):
        r["id"] = i
    main_path = os.path.join(RAW, "policies.csv")
    with open(main_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(balanced)

    lengths = sorted(len(r["content"]) for r in balanced)
    report = {
        "source": "农业农村部政府信息公开（www.moa.gov.cn/govpublic/gjjs/）",
        "date_range": "2020-01-01 ~ 2025-12-31",
        "candidate_list_count": len(uniq),
        "raw_valid_count": len(dedup),
        "duplicate_removed": len(records) - len(dedup),
        "missing_date_count": sum(1 for r in dedup if not r["publish_date"]),
        "final_balanced_count": len(balanced),
        "year_counts": {yr: len(by_year.get(yr, [])) for yr in map(str, range(2020, 2026))},
        "final_year_counts": {yr: sum(1 for r in balanced if r["year"] == yr) for yr in map(str, range(2020, 2026))},
        "source_counts": {src: sum(1 for r in balanced if r["source"] == src)
                          for src in sorted({r["source"] for r in balanced})},
        "content_length": {
            "min": lengths[0] if lengths else 0,
            "median": lengths[len(lengths)//2] if lengths else 0,
            "max": lengths[-1] if lengths else 0,
            "mean": round(sum(lengths)/len(lengths), 1) if lengths else 0,
        },
        "output_files": ["data/raw/policies_all.csv", "data/raw/policies.csv"],
    }
    with open(os.path.join(RAW, "quality_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("=== 3. 质检报告 ===", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
