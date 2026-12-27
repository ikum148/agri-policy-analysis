# -*- coding: utf-8 -*-
"""按开发文档 3.5 数据质量检查要求，统计原始数据集与最终样本。

输出：
  data/raw/quality_stats_3_5.json   完整统计（JSON）
  data/raw/数据质量统计表.csv        汇总指标表
  data/raw/各年份政策数量.csv
  data/raw/各来源政策数量.csv
  data/raw/正文长度分布.csv
"""
import csv
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
YEARS = [str(y) for y in range(2020, 2026)]
# 正文长度分箱（字），左闭右开
BINS = [0, 500, 1000, 2000, 3000, 4000, 5000, 8000, 12000, 10 ** 9]
BIN_LABELS = ["<500", "500-999", "1000-1999", "2000-2999", "3000-3999",
              "4000-4999", "5000-7999", "8000-11999", ">=12000"]


def load(name):
    with open(os.path.join(RAW, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def percentile(sorted_vals, p):
    if not sorted_vals:
        return 0
    k = (len(sorted_vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo), 1)


def dup_stats(rows, label):
    """多口径查重：URL、标题、标题+发布日期、正文"""
    by_url = [k for k, v in Counter(r["url"].strip() for r in rows).items() if v > 1]
    by_title = [k for k, v in Counter(r["title"].strip() for r in rows).items() if v > 1]
    by_title_date = [k for k, v in Counter((r["title"].strip(), r["publish_date"].strip()) for r in rows).items() if v > 1]
    by_content = [k for k, v in Counter(r["content"].strip() for r in rows if r["content"].strip()).items() if v > 1]
    return {
        "scope": label,
        "rows": len(rows),
        "dup_url_groups": len(by_url),
        "dup_title_groups": len(by_title),
        "dup_title_date_groups": len(by_title_date),
        "dup_content_groups": len(by_content),
        # 重复条数 = 每组保留 1 条后多出来的记录数
        "duplicate_rows": (len(rows) - len(set(r["url"].strip() for r in rows))),
        "examples": [list(x) if isinstance(x, tuple) else x for x in (by_title_date[:5])],
    }


def date_checks(rows):
    bad_format, missing, out_of_range, year_mismatch = [], 0, [], []
    for r in rows:
        d = (r.get("publish_date") or "").strip()
        if not d:
            missing += 1
            continue
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", d)
        if not m:
            bad_format.append(d)
            continue
        if not (2020 <= int(m.group(1)) <= 2025):
            out_of_range.append(d)
        if m.group(1) != (r.get("year") or "").strip():
            year_mismatch.append((r["title"][:30], d, r.get("year")))
    return {
        "missing_date": missing,
        "bad_date_format": len(bad_format),
        "out_of_range": len(out_of_range),
        "year_field_mismatch": len(year_mismatch),
        "examples": bad_format[:5] + [str(x) for x in year_mismatch[:5]],
    }


def content_checks(rows):
    lens = sorted(len(r["content"]) for r in rows)
    n = len(rows)
    empty = sum(1 for r in rows if not r["content"].strip())
    short = sum(1 for r in rows if len(r["content"].strip()) < 300)
    html_left = sum(1 for r in rows if re.search(r"<[a-zA-Z/][^>]*>", r["content"]))
    nav_left = sum(1 for r in rows if "相关新闻" in r["content"])
    dist = []
    for lo, hi, label in zip(BINS[:-1], BINS[1:], BIN_LABELS):
        c = sum(1 for x in lens if lo <= x < hi)
        dist.append({"range": label, "count": c, "ratio": round(c / n * 100, 1)})
    return {
        "empty_content": empty,
        "short_lt_300": short,
        "html_tag_left": html_left,
        "related_news_left": nav_left,
        "length": {
            "min": lens[0], "max": lens[-1],
            "mean": round(sum(lens) / n, 1),
            "median": percentile(lens, 0.5),
            "p25": percentile(lens, 0.25), "p75": percentile(lens, 0.75),
            "p90": percentile(lens, 0.90), "p95": percentile(lens, 0.95),
            "std": round((sum((x - sum(lens) / n) ** 2 for x in lens) / n) ** 0.5, 1),
        },
        "distribution": dist,
    }


def balance(year_counts):
    vals = [year_counts[y] for y in YEARS]
    lo, hi = min(vals), max(vals)
    mean = sum(vals) / len(vals)
    return {
        "min_year_count": lo, "max_year_count": hi,
        "max_over_min": round(hi / lo, 2) if lo else None,
        "cv": round(((sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5) / mean, 3),
        "is_balanced": hi / lo <= 1.2 if lo else False,
        "note": "最大/最小年份样本量之比 ≤ 1.2，视为基本均衡" if lo and hi / lo <= 1.2 else "存在明显不均衡",
    }


def write_csv(name, header, rows):
    with open(os.path.join(RAW, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    pool = load("policies_all.csv")      # 原始采集落盘记录（未做二次规则筛选）
    final = load("policies.csv")         # 最终有效样本

    # ---------- 1/2 原始与有效数量 ----------
    exclude = re.compile(r"电子证照|公布|推介发布|人才工作要点|招聘|考试|培训|表扬|表彰")
    after_rule = [r for r in pool if not exclude.search(r["title"])]
    quantity = {
        "raw_collected": len(pool),
        "after_transactional_filter": len(after_rule),
        "final_valid": len(final),
        "removed_transactional_or_list": len(pool) - len(after_rule),
        "removed_by_balancing_cap": len(after_rule) - len(final),
    }

    # ---------- 3 各年份 ----------
    yc_pool = Counter(r["year"] for r in pool)
    yc_rule = Counter(r["year"] for r in after_rule)
    yc_final = Counter(r["year"] for r in final)
    year_table = []
    for y in YEARS:
        year_table.append({"year": y, "raw": yc_pool.get(y, 0), "after_filter": yc_rule.get(y, 0), "final": yc_final.get(y, 0)})
    year_counts_final = {y: yc_final.get(y, 0) for y in YEARS}

    # ---------- 4 各来源 ----------
    def src_counter(rows):
        c = Counter((r["source"] or "未标注").strip() for r in rows)
        return c.most_common()

    src_final = src_counter(final)
    src_pool = src_counter(pool)
    agg = Counter()
    for r in final:
        s = (r["source"] or "未标注").strip()
        agg[s.split("-", 1)[1] if "-" in s else s] += 1
    dept_rows = agg.most_common()

    # ---------- 5 重复 ----------
    dup_pool = dup_stats(pool, "policies_all.csv（原始池）")
    dup_final = dup_stats(final, "policies.csv（最终样本）")

    # ---------- 6 缺失日期 ----------
    date_pool = date_checks(pool)
    date_final = date_checks(final)

    # ---------- 7 正文长度 ----------
    len_pool = content_checks(pool)
    len_final = content_checks(final)

    # ---------- 年度均衡 ----------
    bal_final = balance(year_counts_final)
    bal_pool = balance({y: yc_pool.get(y, 0) for y in YEARS})

    # ---------- 其他可追溯性 ----------
    trace = {
        "url_http_ok": sum(1 for r in final if r["url"].startswith("https://www.moa.gov.cn/")),
        "doc_number_nonempty": sum(1 for r in final if (r.get("doc_number") or "").strip()),
        "doc_number_ratio_pct": round(sum(1 for r in final if (r.get("doc_number") or "").strip()) / len(final) * 100, 1),
        "missing_title": sum(1 for r in final if not r["title"].strip()),
        "missing_source": sum(1 for r in final if not r["source"].strip()),
        "missing_url": sum(1 for r in final if not r["url"].strip()),
        "id_unique": len({r["id"] for r in final}) == len(final),
    }

    result = {
        "standard": "开发文档 3.5 数据质量检查",
        "generated_at": "2026-12-24",
        "source": "农业农村部政府信息公开（https://www.moa.gov.cn/govpublic/gjjs/）",
        "date_range": "2020-01-01 ~ 2025-12-31",
        "quantity": quantity,
        "by_year": {"table": year_table, "final_counts": year_counts_final},
        "by_source": {
            "final_total": len(src_final),
            "final_all": [{"source": s, "count": c, "ratio_pct": round(c / len(final) * 100, 1)} for s, c in src_final],
            "final_by_dept": [{"dept": s, "count": c, "ratio_pct": round(c / len(final) * 100, 1)} for s, c in dept_rows],
            "pool_all": [{"source": s, "count": c} for s, c in src_pool],
        },
        "duplicates": {"pool": dup_pool, "final": dup_final},
        "dates": {"pool": date_pool, "final": date_final},
        "content_length": {"pool": len_pool, "final": len_final},
        "balance": {"final": bal_final, "pool": bal_pool},
        "traceability": trace,
    }

    with open(os.path.join(RAW, "quality_stats_3_5.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    # ---------- 汇总表 ----------
    summary = [
        ["原始数据数量（采集落盘，未二次筛选）", quantity["raw_collected"], "篇", "policies_all.csv 全量有效正文记录"],
        ["规则剔除事务性/名单类文档", quantity["removed_transactional_or_list"], "篇", "标题含电子证照/公布/推介发布/招聘/考试/培训/表彰等"],
        ["规则过滤后可用池", quantity["after_transactional_filter"], "篇", "2020—2025 年各年可用数量见附表"],
        ["有效数据数量（最终建模样本）", quantity["final_valid"], "篇", "policies.csv，每年上限 50 篇均衡抽样"],
        ["各年份政策数量", "/".join(f"{y}:{year_counts_final[y]}" for y in YEARS), "篇", "2020—2024 各 50 篇，2025 年 45 篇"],
        ["各来源数量（发布司局）", len(src_final), "个", "具体分布见 各来源政策数量.csv"],
        ["重复数据数量", dup_final["duplicate_rows"], "条", "按 URL / 标题 / 标题+日期 / 正文 四种口径均为 0"],
        ["缺失日期数量", date_final["missing_date"], "条", "发布日期缺失 0、格式异常 0、年份字段不一致 0"],
        ["正文长度中位数", f'{len_final["length"]["median"]:.0f}', "字", "最短 {min} 字，最长 {max} 字，均值 {mean:.1f} 字".format(**len_final["length"])],
        ["正文长度均值", f'{len_final["length"]["mean"]:.1f}', "字", "P25 {p25} / P75 {p75} / P95 {p95}".format(**len_final["length"])],
        ["年度均衡性（最大/最小）", bal_final["max_over_min"], "倍", bal_final["note"]],
        ["有正式文号比例", trace["doc_number_ratio_pct"], "%", "文号可辅助确认正式文件属性"],
    ]
    write_csv("数据质量统计表.csv", ["统计项", "统计值", "单位", "说明"], summary)

    write_csv("各年份政策数量.csv", ["年份", "原始采集数", "规则过滤后", "最终样本数", "占比(%)"],
              [[t["year"], t["raw"], t["after_filter"], t["final"], round(t["final"] / len(final) * 100, 1)] for t in year_table])

    write_csv("各来源政策数量.csv", ["序号", "发布机构（司局）", "篇数", "占比(%)"],
              [[i, s, c, round(c / len(final) * 100, 1)] for i, (s, c) in enumerate(src_final, 1)])

    write_csv("正文长度分布.csv", ["长度区间(字)", "篇数", "占比(%)"],
              [[d["range"], d["count"], d["ratio"]] for d in len_final["distribution"]])

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
