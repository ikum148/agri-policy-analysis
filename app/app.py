"""农业政策文本挖掘分析平台 · Flask + pyecharts（组员3）。

页面只读取已保存的分析结果，不重新训练模型。
交互接口：
  /api/summary                     关键指标与年度主题结论
  /api/chart-data/<name>           图表数据 CSV 下载（支持 year / topic 参数）
  /api/policies/search             政策原文检索（关键词、年份、主题过滤）
  /api/policy/<id>                 政策元数据与原文（可定位证据引文）
"""
from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory  # noqa: E402
from markupsafe import Markup  # noqa: E402
import pandas as pd  # noqa: E402

try:  # 作为包导入
    from app.content import load_topic_stories  # noqa: E402
except ImportError:  # 直接运行 python app/app.py
    from content import load_topic_stories  # noqa: E402

from visualization.charts import build_charts, chart_fragment  # noqa: E402
from visualization.config import TOPIC_BY_ID, TOPIC_META, VENDOR_DIR  # noqa: E402
from visualization.data_loader import CLEAN_PATH, DOMINANT_PATH, load_dashboard_data  # noqa: E402

_WS_RE = re.compile(r"\s+")


def _format_fixed(value, digits=2):
    return f"{float(value):.{int(digits)}f}"


def _format_int(value):
    return f"{int(round(float(value))):,}"


def _signed(value, digits=2):
    return f"{float(value):+.{int(digits)}f}"


def _csv_response(filename: str, headers: list, rows: list) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    payload = "\ufeff" + buf.getvalue()
    return Response(
        payload,
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@lru_cache(maxsize=1)
def _load_policy_search_corpus():
    """清洗后原文 + 当前最终模型的逐篇主导主题。"""
    import pandas as pd

    cleaned = pd.read_csv(CLEAN_PATH, encoding="utf-8")
    dom = pd.read_csv(DOMINANT_PATH, encoding="utf-8")
    df = cleaned.merge(dom[["id", "dominant_topic", "dominant_prob"]], on="id", how="left", validate="one_to_one")
    # 预先小写化检索文本，避免每次请求重复计算
    df["_title_l"] = df["title"].astype(str).str.lower()
    df["_text_l"] = (df["title"].astype(str) + " " + df["doc_number"].fillna("").astype(str) + " " + df["content"].astype(str)).str.lower()
    return df


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    chars, mapping = [], []
    for i, ch in enumerate(text):
        if not ch.isspace():
            chars.append(ch)
            mapping.append(i)
    return "".join(chars), mapping


def _highlight_html(raw: str, query: str) -> str:
    """把原文中与 query（忽略排版空白）匹配的片段用 <mark> 标出，其余内容 HTML 转义。"""
    if not raw:
        return ""
    terms = [t for t in ([query.strip()] if query and query.strip() else [])]
    spans: list[tuple[int, int]] = []
    if terms:
        norm, mapping = _normalize_with_map(raw)
        for term in terms:
            qn = _WS_RE.sub("", term)
            if not qn:
                continue
            start = 0
            while True:
                pos = norm.find(qn, start)
                if pos < 0:
                    break
                spans.append((mapping[pos], mapping[pos + len(qn) - 1] + 1))
                start = pos + len(qn)
    spans.sort()
    merged: list[list[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    if not merged:
        return html.escape(raw)
    out, cursor = [], 0
    for s, e in merged:
        out.append(html.escape(raw[cursor:s]))
        out.append('<mark class="evidence-hit">' + html.escape(raw[s:e]) + "</mark>")
        cursor = e
    out.append(html.escape(raw[cursor:]))
    return "".join(out)


def create_app() -> Flask:
    app = Flask(
        __name__, template_folder=str(APP_DIR / "templates"), static_folder=str(APP_DIR / "static"), static_url_path="/static"
    )
    app.config["JSON_AS_ASCII"] = False
    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True
    app.add_template_filter(_format_fixed, "fixed")
    app.add_template_filter(_format_int, "thousands")
    app.add_template_filter(_signed, "signed")

    @app.route("/assets/vendor/<path:filename>")
    def vendor_asset(filename: str):
        return send_from_directory(str(VENDOR_DIR), filename, max_age=3600)

    def _build_context():
        data = load_dashboard_data()
        raw_charts = build_charts(data)
        charts = {name: Markup(chart_fragment(chart)) for name, chart in raw_charts.items()}
        stories = load_topic_stories()

        # 每个主题的高概率代表文档（来自重新生成的 doc_dominant_topic.csv）
        import pandas as pd

        dom = pd.DataFrame(data["evolution_tables"]["dominant_docs"])
        meta = pd.read_csv(CLEAN_PATH, encoding="utf-8")[["id", "publish_date", "doc_number", "url", "source"]]
        dom = dom.merge(meta, on="id", how="left")

        topics_view = []
        for topic in data["lda"]["topics"]:
            trend = data["yearly"]["trend_by_id"][topic["id"]]
            reps = dom[dom["dominant_topic"] == topic["id"]].sort_values(["dominant_prob", "id"], ascending=[False, True]).head(3)
            representatives = [
                {
                    "id": int(r["id"]), "title": str(r["title"]), "year": int(r["year"]),
                    "probability": float(r["dominant_prob"]), "date": str(r["publish_date"]),
                    "doc_number": "" if pd.isna(r["doc_number"]) else str(r["doc_number"]), "url": str(r["url"]),
                }
                for _, r in reps.iterrows()
            ]
            topics_view.append({**topic, "trend": trend, "story": stories[topic["id"]], "is_rising": trend["is_rising"], "representatives": representatives})
        topics_view.sort(key=lambda t: t["number"])
        rising_sorted = sorted([t for t in topics_view if t["is_rising"]], key=lambda t: t["trend"]["recent_slope"], reverse=True)
        by_momentum = sorted(topics_view, key=lambda t: t["trend"]["recent_slope"], reverse=True)
        rest = sorted([t for t in topics_view if not t["is_rising"]], key=lambda t: t["trend"]["end"], reverse=True)
        by_attention = rising_sorted + rest
        for rank, topic in enumerate(by_attention, start=1):
            topic["attention_rank"] = rank

        # 前端交互用数据（年份筛选、主题切换、年度切片、图表下载参数）
        years = data["yearly"]["years"]
        payload = {
            "years": [int(y) for y in data["yearly"]["years"]],
            "defaultTopic": 3,
            "yearCounts": data["overview"]["year_counts"],
            "length": {
                "all": data["overview"]["length"]["hist"],
                "byYear": {str(k): v for k, v in data["overview"]["length"]["hist_by_year"].items()},
                "stats": {
                    "all": {"count": data["overview"]["length"]["count"], "mean": data["overview"]["length"]["mean"], "median": data["overview"]["length"]["median"], "min": data["overview"]["length"]["min"], "max": data["overview"]["length"]["max"]},
                    **{str(k): v for k, v in data["overview"]["length"]["by_year"].items()},
                },
            },
            "strength": {tid: data["yearly"]["strength_pct"][tid] for tid in data["yearly"]["strength_pct"]},
            "share": {tid: data["yearly"]["dominant_share_pct"][tid] for tid in data["yearly"]["dominant_share_pct"]},
            "overall": {t["id"]: t["trend"]["overall"] for t in topics_view},
            "topics": [
                {"id": t["id"], "number": t["number"], "name": t["name"], "color": t["color"]}
                for t in topics_view
            ],
            "colors": {"primary": "#1F5F55", "primaryMid": "#4F867B", "primaryLight": "#B9CEC7", "accent": "#A6583E", "ink": "#2F403A", "muted": "#687873", "grid": "#E3E8E4", "font": '"Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif'},
        }
        return data, raw_charts, charts, topics_view, rising_sorted, by_momentum, by_attention, payload

    @app.route("/")
    def dashboard():
        data, _, charts, topics_view, rising_sorted, by_momentum, by_attention, payload = _build_context()
        share_heatmap = charts.pop("topic_share_heatmap")
        return render_template(
            "index.html", kpi=data["kpi"], overview=data["overview"], words=data["words"], lda=data["lda"],
            yearly=data["yearly"], topics=topics_view, rising_sorted=rising_sorted, by_momentum=by_momentum,
            by_attention=by_attention, charts=charts, share_heatmap=share_heatmap,
            dashboard_json=Markup(json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")),
        )

    @app.route("/api/summary")
    def api_summary():
        data = load_dashboard_data()
        topics_view = []
        for topic in data["lda"]["topics"]:
            trend = data["yearly"]["trend_by_id"][topic["id"]]
            topics_view.append(
                {
                    "id": topic["id"], "name": topic["name"], "keywords": [k["word"] for k in topic["keywords"]],
                    "yearly_mean_pct": [round(v, 4) for v in trend["values"]],
                    "strength_pct_from_table": [round(v, 4) for v in data["yearly"]["strength_pct"][topic["id"]]],
                    "dominant_share_pct": [round(v, 4) for v in data["yearly"]["dominant_share_pct"][topic["id"]]],
                    "dominant_doc_counts": [int(v["doc_count"]) for v in data["evolution_tables"]["long"] if v["topic"] == topic["id"]],
                    "end_2025_pct": round(trend["end"], 4),
                    "recent_slope_pp_per_year": round(trend["recent_slope"], 4), "recent_r2": round(trend["recent_r2"], 4),
                    "full_slope_pp_per_year": round(trend["full_slope"], 4), "full_r2": round(trend["full_r2"], 4),
                    "net_change_pp": round(trend["net"], 2), "is_rising_top2": trend["is_rising"],
                }
            )
        return jsonify(
            {
                "kpi": data["kpi"], "annual_counts": data["overview"]["year_counts"],
                "length_stats": {k: v for k, v in data["overview"]["length"].items() if k not in ("hist", "by_year", "hist_by_year")},
                "top_words": data["words"]["top30"], "tfidf_top30": data["words"]["tfidf_top30"],
                "experiments": data["lda"]["experiments"], "stability": data["lda"]["stability"],
                "topics": topics_view, "rising_ids": data["yearly"]["rising_ids"], "rising_method": data["yearly"]["method_note"],
                "evolution_tables": data["evolution_tables"],
            }
        )

    # ------------------------------ 图表数据下载 ------------------------------
    @app.route("/api/chart-data/<name>")
    def chart_data(name: str):
        data = load_dashboard_data()
        year = request.args.get("year", "").strip()
        topic_arg = request.args.get("topic", "").strip()
        try:
            year_i = int(year) if year and year.lower() not in ("all", "全部") else None
        except ValueError:
            abort(400)
        ov = data["overview"]

        if name == "annual_counts":
            rows = [(r["year"], r["count"]) for r in ov["year_counts"] if year_i is None or r["year"] == year_i]
            return _csv_response("annual_policy_counts.csv", ["年份", "政策文本数量（篇）"], rows)
        if name == "length_distribution":
            hist = ov["length"]["hist_by_year"][year_i] if year_i is not None else [h["count"] for h in ov["length"]["hist"]]
            scope = f"{year_i}年" if year_i is not None else ov["year_label"]
            rows = [(scope, h["label"] + "字", int(c)) for h, c in zip(ov["length"]["hist"], hist)]
            return _csv_response("policy_text_length_distribution.csv", ["统计范围", "正文字符数区间", "政策文本数量（篇）"], rows)
        if name == "word_frequency":
            rows = [(w["rank"], w["word"], w["count"]) for w in data["words"]["top30"]]
            return _csv_response("word_frequency_top30.csv", ["排名", "词语", "出现频次"], rows)
        if name == "tfidf":
            rows = [(w["rank"], w["word"], round(w["score"], 6)) for w in data["words"]["tfidf_top30"]]
            return _csv_response("tfidf_keywords_top30.csv", ["排名", "词语", "全局平均TF-IDF权重"], rows)
        if name == "model_evaluation":
            rows = [(e["k"], round(e["log_perplexity"], 6), round(e["coherence"], 6), round(e["perplexity"], 4)) for e in data["lda"]["experiments"]]
            return _csv_response("lda_model_evaluation.csv", ["候选主题数K", "log_perplexity", "Coherence(c_v)", "Perplexity"], rows)
        if name == "topic_keywords":
            target = topic_arg or "3"
            try:
                num = int(target.replace("Topic", "").strip())
            except ValueError:
                abort(400)
            topic = next((t for t in data["lda"]["topics"] if t["number"] == num), None)
            if topic is None:
                abort(404)
            rows = [(topic["id"], topic["name"], i, k["word"], round(k["weight"], 6), round(k["weight"] * 100, 4)) for i, k in enumerate(topic["keywords"], start=1)]
            return _csv_response(f"lda_{topic['id'].replace(' ', '_').lower()}_keywords.csv", ["主题编号", "主题名称（解释性命名）", "关键词排名", "关键词", "主题-词概率", "概率百分比(%)"], rows)
        if name in ("topic_strength", "topic_share"):
            source = data["yearly"]["strength_pct"] if name == "topic_strength" else data["yearly"]["dominant_share_pct"]
            label = "年度平均主题概率(%)" if name == "topic_strength" else "年度主导文档占比(%)"
            rows = []
            for yi, y in enumerate(data["yearly"]["years"]):
                if year_i is not None and int(y) != year_i:
                    continue
                for t in TOPIC_META:
                    rows.append((int(y), t["id"], t["name"], round(source[t["id"]][yi], 2)))
            fn = "yearly_topic_strength.csv" if name == "topic_strength" else "yearly_dominant_topic_share.csv"
            return _csv_response(fn, ["年份", "主题编号", "主题名称（解释性命名）", label], rows)
        if name == "topic_trend":
            rows = []
            for yi, y in enumerate(data["yearly"]["years"]):
                if year_i is not None and int(y) != year_i:
                    continue
                rows.append([int(y)] + [round(data["yearly"]["strength_pct"][t["id"]][yi], 2) for t in TOPIC_META])
            return _csv_response("yearly_topic_strength_for_trend.csv", ["年份"] + [f"T{t['number']} {t['name']}（%）" for t in TOPIC_META], rows)
        if name == "topic_evolution_long":
            rows = []
            for r in data["evolution_tables"]["long"]:
                if year_i is not None and int(r["year"]) != year_i:
                    continue
                rows.append((int(r["year"]), r["topic"], round(r["avg_strength"], 6), int(r["doc_count"]), round(r["doc_share"], 6)))
            return _csv_response("topic_evolution_long.csv", ["year", "topic", "avg_strength", "doc_count", "doc_share"], rows)
        abort(404)

    # ------------------------------ 政策原文检索 / 原文证据 ------------------------------
    @app.route("/api/policies/search")
    def policy_search():
        q = request.args.get("q", "").strip()
        year = request.args.get("year", "").strip()
        topic = request.args.get("topic", "").strip()
        try:
            limit = max(1, min(100, int(request.args.get("limit", "30"))))
        except ValueError:
            limit = 30
        df = _load_policy_search_corpus()
        mask = None
        if year and year.lower() not in ("all", "全部"):
            try:
                mask = df["year"].astype(int) == int(year)
            except ValueError:
                mask = None
        if topic and topic.lower() not in ("all", "全部"):
            m = df["dominant_topic"] == topic
            mask = m if mask is None else (mask & m)
        if mask is not None:
            df = df[mask]
        terms = [t.lower() for t in q.split() if t.strip()]
        total_corpus = len(_load_policy_search_corpus())
        if terms:
            hit = None
            for t in terms:
                m = df["_text_l"].str.contains(t, regex=False)
                hit = m if hit is None else (hit & m)
            df = df[hit]
            title_hit = df["_title_l"].apply(lambda s: sum(t in s for t in terms))
            df = df.assign(_title_hit=title_hit).sort_values(["_title_hit", "year", "id"], ascending=[False, False, False])
        else:
            df = df.sort_values(["year", "id"], ascending=[False, False])
        total = int(len(df))
        results = []
        for _, r in df.head(limit).iterrows():
            text = re.sub(r"\s+", " ", str(r["content"]))
            first_term = terms[0] if terms else ""
            pos = text.lower().find(first_term) if first_term else -1
            if pos >= 0:
                start = max(0, pos - 42)
                end = min(len(text), pos + len(first_term) + 96)
                snippet = ("…" if start > 0 else "") + text[start:end] + ("…" if end < len(text) else "")
            else:
                snippet = text[:116] + ("…" if len(text) > 116 else "")
            topic_id = str(r["dominant_topic"])
            results.append(
                {
                    "id": int(r["id"]), "title": str(r["title"]), "year": int(r["year"]), "publish_date": str(r["publish_date"]),
                    "source": str(r["source"]), "doc_number": "" if pd.isna(r["doc_number"]) else str(r["doc_number"]),
                    "url": str(r["url"]), "dominant_topic": topic_id, "dominant_topic_name": TOPIC_BY_ID[topic_id]["name"],
                    "dominant_topic_color": TOPIC_BY_ID[topic_id]["ink"], "dominant_prob_pct": round(float(r["dominant_prob"]) * 100, 2),
                    "snippet": snippet,
                }
            )
        return jsonify({"query": q, "year": year or "all", "topic": topic or "all", "corpus_total": total_corpus, "total": total, "returned": len(results), "results": results})

    @app.route("/api/policy/<int:doc_id>")
    def policy_detail(doc_id: int):
        df = _load_policy_search_corpus()
        hit = df[df["id"] == doc_id]
        if hit.empty:
            abort(404)
        r = hit.iloc[0]
        q = request.args.get("q", "").strip()
        topic_id = str(r["dominant_topic"])
        return jsonify(
            {
                "id": int(r["id"]), "title": str(r["title"]), "year": int(r["year"]), "publish_date": str(r["publish_date"]),
                "source": str(r["source"]), "doc_number": "" if pd.isna(r["doc_number"]) else str(r["doc_number"]), "url": str(r["url"]),
                "dominant_topic": topic_id, "dominant_topic_name": TOPIC_BY_ID[topic_id]["name"],
                "dominant_topic_color": TOPIC_BY_ID[topic_id]["ink"], "dominant_prob_pct": round(float(r["dominant_prob"]) * 100, 2),
                "highlight_query": q, "highlight_found": bool(q) and ("evidence-hit" in _highlight_html(str(r["content"]), q)),
                "content_html": _highlight_html(str(r["content"]), q), "chars": len(str(r["content"])),
            }
        )

    @app.route("/healthz")
    def healthz():
        return jsonify({"status": "ok"})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"AgriPolicy dashboard: http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)
