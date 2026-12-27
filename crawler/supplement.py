# -*- coding: utf-8 -*-
import csv
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawler as C

RAW = C.RAW
FIELDS = ["id", "title", "publish_date", "year", "source", "doc_number", "url", "content"]


def load_existing():
    path = os.path.join(RAW, "policies_all.csv")
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fetch_more(s, year, start_page):
    first = C._list_page(s, year, 1)
    total = int(re.search(r"var m_nRecordCount\s*=\s*(\d+)", first).group(1))
    per_page = len(C._parse_list(first)) or 6
    need_pages = max(1, (total + per_page - 1) // per_page)
    pages = list(range(start_page, need_pages + 1))
    rows = []
    if pages:
        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = [ex.submit(C._list_page, C.session(), year, p) for p in pages]
            for fut in as_completed(futs):
                html = fut.result()
                if html:
                    rows.extend(C._parse_list(html))
    print(f"[{year}] 补抓 {len(pages)} 页，得到 {len(rows)} 条", flush=True)
    return rows


def main():
    s = C.session()
    existing = load_existing()
    have_urls = {r["url"] for r in existing}
    have_keys = {(r["title"], r["publish_date"]) for r in existing}
    print("已有记录：", len(existing), flush=True)

    new_cand = []
    for year, start in ((2020, 96), (2022, 96), (2023, 96)):
        rows = fetch_more(s, year, start)
        picked = [(t, u, d) for (t, u, d) in rows if C.title_ok(t) and u not in have_urls]
        print(f"[{year}] 新增初筛 {len(picked)} 条", flush=True)
        new_cand.extend(picked)

    # 去重
    seen, uniq = set(), []
    for t, u, d in new_cand:
        if u not in seen:
            seen.add(u)
            uniq.append((t, u, d))
    print("待抓正文：", len(uniq), flush=True)

    added = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(C.parse_article, C.session(), u): (t, u, d) for (t, u, d) in uniq}
        for fut in as_completed(futs):
            t, u, d = futs[fut]
            try:
                rec = fut.result()
            except Exception:
                rec = None
            if rec and rec["publish_date"] and rec["year"] in {"2020", "2021", "2022", "2023", "2024", "2025"} \
                    and len(rec["content"]) >= 300:
                if (rec["title"], rec["publish_date"]) not in have_keys:
                    rec["list_date"] = d
                    added.append(rec)
    print("新增有效正文：", len(added), flush=True)

    allrows = existing + added
    allrows.sort(key=lambda x: (x["year"], x["publish_date"], x["title"]))
    for i, r in enumerate(allrows, 1):
        r["id"] = i
    with open(os.path.join(RAW, "policies_all.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(allrows)

    # 年度均衡：每年最多 50 篇，优先有文号、正文较长
    by_year = {}
    for r in allrows:
        by_year.setdefault(r["year"], []).append(r)
    balanced = []
    for yr in sorted(by_year):
        items = sorted(by_year[yr], key=lambda x: (bool(x["doc_number"]), len(x["content"])), reverse=True)[:50]
        balanced.extend(items)
    balanced.sort(key=lambda x: (x["year"], x["publish_date"], x["title"]))
    for i, r in enumerate(balanced, 1):
        r["id"] = i
    with open(os.path.join(RAW, "policies.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(balanced)

    lengths_all = sorted(len(r["content"]) for r in balanced)
    report = {
        "source": "农业农村部政府信息公开（www.moa.gov.cn/govpublic/gjjs/）",
        "date_range": "2020-01-01 ~ 2025-12-31",
        "valid_total": len(allrows),
        "final_balanced_count": len(balanced),
        "usable_year_counts": {yr: len(by_year.get(yr, [])) for yr in map(str, range(2020, 2026))},
        "final_year_counts": {yr: sum(1 for r in balanced if r["year"] == yr) for yr in map(str, range(2020, 2026))},
        "source_counts": {src: sum(1 for r in balanced if r["source"] == src)
                          for src in sorted({r["source"] for r in balanced})},
        "doc_number_ratio": round(sum(1 for r in balanced if r["doc_number"]) / len(balanced), 3),
        "content_length": {
            "min": lengths_all[0], "p25": lengths_all[len(lengths_all)//4],
            "median": lengths_all[len(lengths_all)//2], "p75": lengths_all[len(lengths_all)*3//4],
            "max": lengths_all[-1], "mean": round(sum(lengths_all)/len(lengths_all), 1),
        },
        "output_files": ["data/raw/policies_all.csv", "data/raw/policies.csv"],
    }
    with open(os.path.join(RAW, "quality_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
