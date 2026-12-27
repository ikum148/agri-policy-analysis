# -*- coding: utf-8 -*-
import csv
import json
import os
import re

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
FIELDS = ["id", "title", "publish_date", "year", "source", "doc_number", "url", "content"]
EXCLUDE = re.compile(r"电子证照|公布|推介发布|人才工作要点|招聘|考试|培训|表扬|表彰")
YEARS = [str(y) for y in range(2020, 2026)]


def load(name):
    with open(os.path.join(RAW, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    pool = load("policies_all.csv")
    eligible = [r for r in pool if not EXCLUDE.search(r["title"])]
    print(f"全量有效 {len(pool)} 篇，剔除事务性/名单类后 {len(eligible)} 篇")

    balanced = []
    for yr in YEARS:
        items = [r for r in eligible if r["year"] == yr]
        items.sort(key=lambda x: (bool(x["doc_number"]), len(x["content"])), reverse=True)
        balanced.extend(items[:50])
    balanced.sort(key=lambda x: (x["year"], x["publish_date"], x["title"]))
    for i, r in enumerate(balanced, 1):
        r["id"] = i

    with open(os.path.join(RAW, "policies.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(balanced)

    lens = sorted(len(r["content"]) for r in balanced)
    report = {
        "source": "农业农村部政府信息公开（https://www.moa.gov.cn/govpublic/gjjs/）",
        "date_range": "2020-01-01 ~ 2025-12-31",
        "crawl_date": "2026-12-24",
        "valid_total": len(pool),
        "eligible_after_rule_filter": len(eligible),
        "final_count": len(balanced),
        "final_year_counts": {yr: sum(1 for r in balanced if r["year"] == yr) for yr in YEARS},
        "doc_number_ratio": round(sum(1 for r in balanced if r["doc_number"]) / len(balanced), 3),
        "content_length": {
            "min": lens[0], "p25": lens[len(lens)//4], "median": lens[len(lens)//2],
            "p75": lens[len(lens)*3//4], "max": lens[-1],
            "mean": round(sum(lens)/len(lens), 1),
        },
        "source_top": {k: v for k, v in sorted(
            {s: sum(1 for r in balanced if r["source"] == s) for s in {r["source"] for r in balanced}}.items(),
            key=lambda kv: -kv[1])[:10]},
    }
    with open(os.path.join(RAW, "quality_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
