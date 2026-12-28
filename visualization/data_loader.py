"""看板数据服务：只读当前分词版本对应的真实结果，并派生展示指标。

数据血缘（2026-12-26 重新核对并对齐）
------------------------------------
* 数据概况：data/processed/cleaned_policies.csv（295 篇清洗后政策正文）
* 高频词  ：data/results/word_frequency.csv（基于当前 tokenized_policies.csv 重算）
* TF-IDF ：data/results/tfidf_keywords.csv（基于当前 tokenized_policies.csv 重算）
* LDA    ：data/results/lda_topics.json、doc_topic_distribution.csv、
            experiments/lda_experiments.csv —— 基于当前 tokenized_policies.csv、
            RANDOM_SEED=42、PASSES=10、K=5 重新训练并替换旧快照。
* 年度主题：对同一最终 K=5 模型的文档主题概率按年份求均值（%）。
* 趋势口径：全区间斜率仅作方向参照；“近期上升最快”按最近三年（2023—2025）
            年度平均概率的线性回归斜率（百分点/年）排序，避免首尾基数与早期
            一次性峰值造成误判；并要求全区间斜率同向作为稳健性校验。
页面每次打开只读取结果文件，不重新训练 LDA。
"""
from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from visualization.config import PROJECT_ROOT, RESULTS_DIR, TOPIC_META

RAW_PATH = PROJECT_ROOT / "data" / "raw" / "policies.csv"
CLEAN_PATH = PROJECT_ROOT / "data" / "processed" / "cleaned_policies.csv"
TOKEN_PATH = PROJECT_ROOT / "data" / "processed" / "tokenized_policies.csv"
WORD_FREQ_PATH = RESULTS_DIR / "word_frequency.csv"
YEARLY_WORD_FREQ_PATH = RESULTS_DIR / "yearly_word_frequency.csv"
TFIDF_PATH = RESULTS_DIR / "tfidf_keywords.csv"
LDA_TOPICS_PATH = RESULTS_DIR / "lda_topics.json"
DOC_TOPIC_PATH = RESULTS_DIR / "doc_topic_distribution.csv"
EXPERIMENT_PATH = PROJECT_ROOT / "experiments" / "lda_experiments.csv"
STABILITY_PATH = PROJECT_ROOT / "experiments" / "lda_stability_check.csv"
STRENGTH_PATH = RESULTS_DIR / "yearly_topic_strength.csv"
SHARE_PATH = RESULTS_DIR / "yearly_topic_share.csv"
LONG_PATH = RESULTS_DIR / "topic_evolution.csv"
DOMINANT_PATH = RESULTS_DIR / "doc_dominant_topic.csv"

TOP_N_WORDS = 30
TOP_N_CLOUD = 100
TOP_N_TFIDF = 30


def _read_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8")


def _compute_word_cloud(token_series, n: int = TOP_N_CLOUD) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    for tokens in token_series:
        counter.update(str(tokens).split())
    return [{"word": w, "count": int(c)} for w, c in counter.most_common(n)]


def _compute_full_tfidf_ranks(token_series) -> tuple[dict[str, int], dict[str, float]]:
    import warnings

    from sklearn.feature_extraction.text import TfidfVectorizer

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        vectorizer = TfidfVectorizer(
            tokenizer=lambda x: str(x).split(),
            token_pattern=None,
            max_features=5000,
        )
        matrix = vectorizer.fit_transform(token_series)
    avg_scores = np.asarray(matrix.mean(axis=0)).ravel()
    words = vectorizer.get_feature_names_out()
    order = np.argsort(-avg_scores)
    ranks = {str(words[i]): int(rank) for rank, i in enumerate(order, start=1)}
    scores = {str(words[i]): float(avg_scores[i]) for i in range(len(words))}
    return ranks, scores


def _build_rank_comparison(freq_words, tfidf_words, full_tfidf_ranks, full_tfidf_scores, count_map):
    freq_ranks = {w: i for i, w in enumerate(count_map, start=1)}
    table_scores = {item["word"]: item["score"] for item in tfidf_words}
    highlighted = []
    for word in ["执法", "农民", "渔业", "渔政", "技术", "重点", "管理"]:
        fr, tr = freq_ranks.get(word), full_tfidf_ranks.get(word)
        if fr is None or tr is None:
            continue
        highlighted.append(
            {
                "word": word,
                "freq": int(count_map[word]),
                "freq_rank": int(fr),
                "tfidf_rank": int(tr),
                "tfidf": float(table_scores.get(word, full_tfidf_scores.get(word, 0.0))),
                "shift": int(fr - tr),
            }
        )
    specialists = []
    for item in tfidf_words:
        word = item["word"]
        fr = freq_ranks.get(word, 99999)
        if fr > TOP_N_WORDS and full_tfidf_ranks.get(word):
            specialists.append(
                {
                    "word": word,
                    "freq": int(count_map.get(word, 0)),
                    "freq_rank": int(fr),
                    "tfidf_rank": int(item["rank"]),
                    "tfidf": float(item["score"]),
                }
            )
    specialists.sort(key=lambda x: x["tfidf_rank"])
    return {"highlighted": highlighted, "specialists": specialists}


def _linfit(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    ss_res = float(np.sum((y - fitted) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return float(slope), float(intercept), float(r2)


def _derive_yearly_topics(doc_topics: pd.DataFrame, topic_ids: list[str]) -> dict[str, Any]:
    """年度平均主题概率 + 修正后的“近期上升最快”口径。

    * full_slope：2020—2025 六个年度均值的 OLS 斜率（百分点/年），只作全期方向参照；
    * recent_slope：最近三年（2023—2025）的 OLS 斜率（百分点/年），作为“近期动能”
      与“上升最快”排序的主口径，焦点是当前正在升温的领域；
    * 两种口径的前二名需同向，避免被低基数、首尾极端值或一次性峰值误导。
    """
    df = doc_topics.copy()
    df["year"] = df["year"].astype(int)
    years = sorted(int(y) for y in df["year"].unique())
    yearly_mean = df.groupby("year")[topic_ids].mean().reindex(years)
    overall_mean = df[topic_ids].mean()
    all_x = np.asarray(years, dtype=float)
    recent_n = min(3, len(years))
    recent_years = years[-recent_n:]
    recent_x = np.asarray(recent_years, dtype=float)

    trends: list[dict[str, Any]] = []
    for topic_id in topic_ids:
        values = yearly_mean[topic_id].to_numpy(dtype=float) * 100.0
        full_slope, _, full_r2 = _linfit(all_x, values)
        recent_vals = values[-recent_n:]
        recent_slope, _, recent_r2 = _linfit(recent_x, recent_vals)
        peak_idx = int(np.argmax(values))
        min_idx = int(np.argmin(values))
        trends.append(
            {
                "id": topic_id,
                "values": [float(v) for v in values],
                "overall": float(overall_mean[topic_id] * 100.0),
                "start": float(values[0]),
                "end": float(values[-1]),
                "net": float(values[-1] - values[0]),
                "slope": full_slope,  # 向后兼容别名：全区间斜率
                "full_slope": full_slope,
                "full_r2": full_r2,
                "recent_years": recent_years,
                "recent_values": [float(v) for v in recent_vals],
                "recent_slope": recent_slope,
                "recent_r2": recent_r2,
                "recent_net": float(recent_vals[-1] - recent_vals[0]),
                "peak_year": int(years[peak_idx]),
                "peak_value": float(values[peak_idx]),
                "min_year": int(years[min_idx]),
                "min_value": float(values[min_idx]),
            }
        )

    by_full = sorted(trends, key=lambda t: t["full_slope"], reverse=True)
    by_recent = sorted(trends, key=lambda t: t["recent_slope"], reverse=True)
    for idx, t in enumerate(by_full, start=1):
        t["full_slope_rank"] = idx
        t["slope_rank"] = idx  # 兼容旧字段
    for idx, t in enumerate(by_recent, start=1):
        t["recent_rank"] = idx
        t["momentum_rank"] = idx
    # “近期上升最快”= 最近三年斜率为正且全区间斜率同为正的前两名
    rising_ids = [t["id"] for t in by_recent if t["recent_slope"] > 0 and t["full_slope"] > 0][:2]
    if len(rising_ids) < 2:  # 若合格主题不足两个，仅高亮真正上升者
        rising_ids = [t["id"] for t in by_recent if t["recent_slope"] > 0 and t["full_slope"] > 0]
    for t in trends:
        t["is_rising"] = t["id"] in rising_ids
        t["recent_rank_positive"] = t["id"] in rising_ids
        t["direction"] = "up" if t["recent_slope"] > 0 and t["full_slope"] > 0 else "down"

    return {
        "years": years,
        "recent_years": recent_years,
        "yearly_mean_pct": {
            topic_id: [float(v * 100.0) for v in yearly_mean[topic_id].tolist()] for topic_id in topic_ids
        },
        "trends": trends,
        "trend_by_id": {t["id"]: t for t in trends},
        "rising_ids": rising_ids,
        "recent_order": [t["id"] for t in by_recent],
        "full_order": [t["id"] for t in by_full],
        "slope_order": [t["id"] for t in by_recent],  # 兼容别名：近期动能排序
        "year_counts": {int(k): int(v) for k, v in df["year"].value_counts().sort_index().items()},
        "doc_topic_rows": int(len(df)),
        "prob_sum_mean": float(df[topic_ids].sum(axis=1).mean()),
        "method_note": "近期动能 = 2023—2025 年度平均主题概率的 OLS 斜率（百分点/年）；全区间斜率（2020—2025）用于方向一致性校验。",
    }


def _derive_topic_keywords(raw_topics: list[dict]) -> list[dict[str, Any]]:
    raw_by_id = {t["topic_id"]: t for t in raw_topics}
    ordered = []
    for meta in TOPIC_META:
        topic = raw_by_id.get(meta["id"])
        if topic is None:
            continue
        keywords = [
            {"word": k["word"], "weight": float(k["weight"]), "pct": float(k["weight"]) * 100.0}
            for k in topic["keywords"]
        ]
        ordered.append({**meta, "keywords": keywords})
    return ordered


@lru_cache(maxsize=1)
def load_dashboard_data() -> dict[str, Any]:
    raw = _read_csv(RAW_PATH)
    cleaned = _read_csv(CLEAN_PATH)
    tokenized = _read_csv(TOKEN_PATH)
    exp_df = _read_csv(EXPERIMENT_PATH)

    # ---------------- 模块一：数据概况 ----------------
    lengths = cleaned["content"].astype(str).str.len()
    cleaned = cleaned.assign(char_len=lengths)
    year_counts = cleaned["year"].astype(int).value_counts().sort_index()
    years = [int(y) for y in year_counts.index]
    bins = [
        (0, 1000, "0–1千"), (1000, 2000, "1千–2千"), (2000, 3000, "2千–3千"),
        (3000, 4000, "3千–4千"), (4000, 5000, "4千–5千"), (5000, 6000, "5千–6千"),
        (6000, 8000, "6千–8千"), (8000, 10000, "8千–1万"), (10000, 15000, "1万–1.5万"),
        (15000, 20000, "1.5万–2万"), (20000, 10**9, "2万以上"),
    ]
    length_hist = []
    for low, high, label in bins:
        count = int(((lengths >= low) & (lengths < high)).sum())
        length_hist.append({"low": low, "high": high if high < 10**8 else None, "label": label, "count": count})

    length_stats = {
        "count": int(lengths.count()),
        "mean": float(lengths.mean()),
        "median": float(lengths.median()),
        "std": float(lengths.std()),
        "min": int(lengths.min()),
        "max": int(lengths.max()),
        "q1": float(lengths.quantile(0.25)),
        "q3": float(lengths.quantile(0.75)),
        "skew": float(lengths.skew()),
        "hist": length_hist,
        "hist_by_year": {
            int(year): [int(((group["char_len"] >= low) & (group["char_len"] < high)).sum()) for low, high, _ in bins]
            for year, group in cleaned.groupby("year")
        },
        "by_year": {
            int(year): {
                "count": int(len(group)),
                "mean": float(group["char_len"].mean()),
                "median": float(group["char_len"].median()),
                "min": int(group["char_len"].min()),
                "max": int(group["char_len"].max()),
            }
            for year, group in cleaned.groupby("year")
        },
    }
    raw_len = raw["content"].astype(str).str.len()
    quality = {
        "raw_rows": int(len(raw)), "clean_rows": int(len(cleaned)), "token_rows": int(len(tokenized)),
        "raw_missing": {k: int(v) for k, v in raw.isna().sum().items() if int(v) > 0},
        "duplicate_id": int(raw["id"].duplicated().sum()),
        "duplicate_title": int(raw["title"].duplicated().sum()),
        "duplicate_content": int(raw["content"].astype(str).duplicated().sum()),
        "empty_content": int((cleaned["content"].astype(str).str.strip() == "").sum()),
        "n_sources": int(raw["source"].nunique()),
        "n_domains": int(raw["url"].astype(str).str.extract(r"https?://([^/]+)")[0].nunique()),
        "domain": str(raw["url"].astype(str).str.extract(r"https?://([^/]+)")[0].mode().iloc[0]),
        "date_min": str(raw["publish_date"].min()), "date_max": str(raw["publish_date"].max()),
        "raw_mean_len": float(raw_len.mean()), "clean_mean_len": float(lengths.mean()),
        "content_changed_rows": int((raw["content"].astype(str) != cleaned["content"].astype(str)).sum()),
        "missing_doc_number": int(raw["doc_number"].isna().sum()),
    }
    sources = [{"source": str(name), "count": int(count)} for name, count in cleaned["source"].value_counts().items()]
    overview = {
        "total_docs": int(len(cleaned)), "year_min": years[0], "year_max": years[-1], "n_years": len(years),
        "year_label": f"{years[0]}—{years[-1]}",
        "year_counts": [{"year": int(y), "count": int(year_counts.loc[y])} for y in years],
        "annual_mean": float(year_counts.mean()), "annual_max_count": int(year_counts.max()),
        "annual_min_count": int(year_counts.min()), "annual_range": int(year_counts.max() - year_counts.min()),
        "length": length_stats, "sources": sources, "quality": quality,
    }

    # ---------------- 模块二：文本特征分析 ----------------
    wf_df = _read_csv(WORD_FREQ_PATH)
    tf_df = _read_csv(TFIDF_PATH)
    token_counter: Counter[str] = Counter()
    for tokens in tokenized["tokens"]:
        token_counter.update(str(tokens).split())
    count_map = dict(token_counter.most_common())
    freq_words = [{"rank": i, "word": str(r["word"]), "count": int(r["count"])} for i, (_, r) in enumerate(wf_df.head(TOP_N_WORDS).iterrows(), start=1)]
    tfidf_words = [{"rank": int(r["rank"]), "word": str(r["word"]), "score": float(r["avg_tfidf"])} for _, r in tf_df.head(TOP_N_TFIDF).iterrows()]
    full_tfidf_ranks, full_tfidf_scores = _compute_full_tfidf_ranks(tokenized["tokens"])
    rank_comparison = _build_rank_comparison(freq_words, tfidf_words, full_tfidf_ranks, full_tfidf_scores, count_map)
    total_tokens = int(sum(len(str(t).split()) for t in tokenized["tokens"]))
    word_totals = {
        "total_tokens": total_tokens, "vocab_size": int(len(token_counter)),
        "unique_ratio_pct": float(len(token_counter) / max(1, total_tokens) * 100.0),
        "top_word": freq_words[0]["word"], "top_count": freq_words[0]["count"],
        "cloud": _compute_word_cloud(tokenized["tokens"]),
        "top30": freq_words, "tfidf_top30": tfidf_words, "rank_comparison": rank_comparison,
        "yearly_top20": _read_csv(YEARLY_WORD_FREQ_PATH).to_dict(orient="records"),
    }

    # ---------------- 模块三：LDA主题建模 ----------------
    experiments = []
    for _, r in exp_df.iterrows():
        log_perp = float(r["perplexity_log"])
        experiments.append(
            {
                "k": int(r["num_topics"]), "coherence": float(r["coherence_score"]),
                "log_perplexity": log_perp, "perplexity": float(2.0 ** (-log_perp)),
            }
        )
    selected_k = 5
    selected_row = next(x for x in experiments if x["k"] == selected_k)
    best_coherence_row = max(experiments, key=lambda x: x["coherence"])
    lowest_coherence_row = min(experiments, key=lambda x: x["coherence"])
    lowest_perplexity_row = min(experiments, key=lambda x: x["perplexity"])

    stability_rows = []
    if STABILITY_PATH.exists():
        stab_df = _read_csv(STABILITY_PATH)
        stability_rows = [
            {"k": int(r["num_topics"]), "seed": int(r["seed"]), "coherence": float(r["coherence_score"]), "log_perplexity": float(r["perplexity_log"])}
            for _, r in stab_df.iterrows()
        ]
    stability = {}
    for k in sorted({r["k"] for r in stability_rows}):
        vals = [r["coherence"] for r in stability_rows if r["k"] == k]
        stability[k] = {
            "seeds": [r["seed"] for r in stability_rows if r["k"] == k],
            "mean_coherence": float(np.mean(vals)), "std_coherence": float(np.std(vals)),
            "min_coherence": float(np.min(vals)), "max_coherence": float(np.max(vals)),
        }

    raw_topics = json.loads(LDA_TOPICS_PATH.read_text(encoding="utf-8"))
    topics = _derive_topic_keywords(raw_topics)
    lda = {
        "experiments": experiments, "selected_k": selected_k, "selected": selected_row,
        "best_coherence": best_coherence_row, "lowest_coherence": lowest_coherence_row,
        "lowest_perplexity": lowest_perplexity_row,
        "coherence_gap": float(best_coherence_row["coherence"] - selected_row["coherence"]),
        "candidate_min": min(x["k"] for x in experiments), "candidate_max": max(x["k"] for x in experiments),
        "topics": topics, "n_topics": len(topics), "stability": stability,
        "stability_k5": stability.get(5), "stability_k8": stability.get(8),
    }

    # ---------------- 模块四：年度主题演变 ----------------
    doc_topics = _read_csv(DOC_TOPIC_PATH)
    topic_ids = [m["id"] for m in TOPIC_META]
    missing_cols = [t for t in topic_ids if t not in doc_topics.columns]
    if missing_cols:
        raise ValueError(f"doc_topic_distribution.csv 缺少主题列: {missing_cols}")
    if len(doc_topics) != len(cleaned):
        raise ValueError("文档主题分布行数与清洗后文本数量不一致")
    probs = doc_topics[topic_ids].to_numpy(dtype=float)
    yearly = _derive_yearly_topics(doc_topics, topic_ids)
    yearly["max_prob_sum_error"] = float(np.max(np.abs(probs.sum(axis=1) - 1.0)))
    # ---- 读取成员B程序重新生成的年度主题演变四表，并做一致性校验 ----
    strength_df = _read_csv(STRENGTH_PATH).set_index("year")
    share_df = _read_csv(SHARE_PATH).set_index("year")
    long_df = _read_csv(LONG_PATH)
    dom_df = _read_csv(DOMINANT_PATH)
    derived_mean = doc_topics.groupby("year")[topic_ids].mean().reindex(years)
    dom_idx = probs.argmax(axis=1)
    derived_share = np.array([[float(((doc_topics["year"].to_numpy() == y) & (dom_idx == k)).sum()) / int((doc_topics["year"] == y).sum()) for k in range(len(topic_ids))] for y in years])
    if float(np.abs(strength_df.loc[years, topic_ids].to_numpy(float) - derived_mean.to_numpy(float)).max()) > 2e-6:
        raise ValueError("yearly_topic_strength.csv 与当前 doc_topic_distribution.csv 不一致")
    if float(np.abs(share_df.loc[years, topic_ids].to_numpy(float) - derived_share).max()) > 2e-6:
        raise ValueError("yearly_topic_share.csv 与当前 doc_topic_distribution.csv 不一致")
    if len(long_df) != len(years) * len(topic_ids) or len(dom_df) != len(doc_topics):
        raise ValueError("主题演变长表或逐篇主导主题表行数不符合预期")
    if dom_df["id"].astype(int).tolist() != doc_topics["id"].astype(int).tolist():
        raise ValueError("doc_dominant_topic.csv 与 doc_topic_distribution.csv id 顺序不一致")
    expected_dom_topic = [topic_ids[i] for i in dom_idx]
    if dom_df["dominant_topic"].astype(str).tolist() != expected_dom_topic:
        raise ValueError("doc_dominant_topic.csv 主导主题与当前模型 argmax 不一致")
    if float(np.abs(dom_df["dominant_prob"].to_numpy(float) - probs.max(axis=1)).max()) > 1e-6:
        raise ValueError("doc_dominant_topic.csv 主导概率与当前模型不一致")
    yearly["strength_pct"] = {tid: [float(v * 100.0) for v in strength_df.loc[years, tid].tolist()] for tid in topic_ids}
    yearly["dominant_share_pct"] = {tid: [float(v * 100.0) for v in share_df.loc[years, tid].tolist()] for tid in topic_ids}
    evolution_tables = {
        "strength": [{"year": int(y), **{tid: float(strength_df.loc[y, tid] * 100.0) for tid in topic_ids}} for y in years],
        "share": [{"year": int(y), **{tid: float(share_df.loc[y, tid] * 100.0) for tid in topic_ids}} for y in years],
        "long": long_df.to_dict(orient="records"),
        "dominant_docs": dom_df.to_dict(orient="records"),
    }

    kpi = {
        "total_docs": overview["total_docs"], "year_min": overview["year_min"], "year_max": overview["year_max"],
        "year_label": overview["year_label"], "n_years": overview["n_years"], "n_topics": lda["n_topics"],
        "selected_k": selected_k, "coherence": selected_row["coherence"], "perplexity": selected_row["perplexity"],
        "mean_len": round(length_stats["mean"]), "median_len": round(length_stats["median"]),
        "total_tokens": total_tokens, "vocab_size": word_totals["vocab_size"], "n_sources": quality["n_sources"],
    }
    return {"kpi": kpi, "overview": overview, "words": word_totals, "lda": lda, "yearly": yearly, "topic_meta": TOPIC_META, "evolution_tables": evolution_tables}


def export_derived_tables(data: dict[str, Any] | None = None, output_dir=RESULTS_DIR) -> list:
    """将年度主题均值与趋势摘要落盘（不修改模型原始输出）。"""
    data = data or load_dashboard_data()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    yearly = data["yearly"]
    topic_ids = [t["id"] for t in data["lda"]["topics"]]
    name_by_id = {t["id"]: t["name"] for t in data["lda"]["topics"]}

    rows = []
    for yi, year in enumerate(yearly["years"]):
        row: dict[str, Any] = {"year": int(year), "doc_count": int(yearly["year_counts"][int(year)])}
        for tid in topic_ids:
            row[f"{tid}_mean_prob_pct"] = round(float(yearly["yearly_mean_pct"][tid][yi]), 4)
        row["sum_mean_prob_pct"] = round(sum(row[f"{tid}_mean_prob_pct"] for tid in topic_ids), 4)
        rows.append(row)
    yearly_path = output_dir / "yearly_evolution.csv"
    pd.DataFrame(rows).to_csv(yearly_path, index=False, encoding="utf-8", lineterminator="\n")

    summary_rows = []
    for tid in topic_ids:
        t = yearly["trend_by_id"][tid]
        summary_rows.append(
            {
                "topic_id": tid, "proposed_name": name_by_id[tid],
                "overall_mean_prob_pct": round(t["overall"], 4),
                "start_year": yearly["years"][0], "start_pct": round(t["start"], 4),
                "end_year": yearly["years"][-1], "end_pct": round(t["end"], 4),
                "net_change_pp": round(t["net"], 4),
                "full_period_slope_pp_per_year": round(t["full_slope"], 4),
                "full_period_r2": round(t["full_r2"], 4),
                "recent_years": "2023-2025", "recent_start_pct": round(t["recent_values"][0], 4),
                "recent_end_pct": round(t["recent_values"][-1], 4),
                "recent_net_change_pp": round(t["recent_net"], 4),
                "recent_slope_pp_per_year": round(t["recent_slope"], 4),
                "recent_r2": round(t["recent_r2"], 4),
                "peak_year": t["peak_year"], "peak_pct": round(t["peak_value"], 4),
                "min_year": t["min_year"], "min_pct": round(t["min_value"], 4),
                "recent_momentum_rank": t["recent_rank"], "full_period_slope_rank": t["full_slope_rank"],
                "is_rising_top2": tid in yearly["rising_ids"],
            }
        )
    summary_path = output_dir / "topic_evolution_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False, encoding="utf-8", lineterminator="\n")
    return [yearly_path, summary_path]


if __name__ == "__main__":
    d = load_dashboard_data()
    print("KPI:", d["kpi"])
    print("LDA实验:", d["lda"]["experiments"])
    print("稳定性:", d["lda"]["stability"])
    print("年度主题均值(%):", {k: [round(v, 2) for v in vals] for k, vals in d["yearly"]["yearly_mean_pct"].items()})
    print("近期上升最快:", d["yearly"]["rising_ids"])
    for t in sorted(d["yearly"]["trends"], key=lambda x: x["recent_rank"]):
        print(f"  {t['id']} 近期斜率 {t['recent_slope']:+.3f} pp/年 (R²={t['recent_r2']:.3f}), 全期斜率 {t['full_slope']:+.3f} (R²={t['full_r2']:.3f}), 2025={t['end']:.2f}%")
    for path in export_derived_tables(d):
        print("已派生年度主题结果:", path)
