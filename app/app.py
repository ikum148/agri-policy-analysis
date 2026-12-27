"""农业政策文本挖掘分析平台 · Flask + pyecharts 展示入口（组员3）。

运行：
    python app/app.py            # 默认 http://127.0.0.1:5000
    PORT=5050 python app/app.py
页面只读取已保存的分析结果，不重新训练 LDA。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, jsonify, render_template, send_from_directory  # noqa: E402
from markupsafe import Markup  # noqa: E402

try:  # 作为包导入
    from app.content import load_topic_stories  # noqa: E402
except ImportError:  # 直接运行 python app/app.py
    from content import load_topic_stories  # noqa: E402

from visualization.charts import build_charts, chart_fragment  # noqa: E402
from visualization.config import VENDOR_DIR  # noqa: E402
from visualization.data_loader import load_dashboard_data  # noqa: E402


def _format_fixed(value, digits=2):
    return f"{float(value):.{int(digits)}f}"


def _format_int(value):
    return f"{int(round(float(value))):,}"


def _signed(value, digits=2):
    return f"{float(value):+.{int(digits)}f}"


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
        topics_view = []
        for topic in data["lda"]["topics"]:
            trend = data["yearly"]["trend_by_id"][topic["id"]]
            topics_view.append({**topic, "trend": trend, "story": stories[topic["id"]], "is_rising": trend["is_rising"]})
        topics_view.sort(key=lambda t: t["number"])
        rising_sorted = sorted([t for t in topics_view if t["is_rising"]], key=lambda t: t["trend"]["recent_slope"], reverse=True)
        by_momentum = sorted(topics_view, key=lambda t: t["trend"]["recent_slope"], reverse=True)
        # 关注顺序：先列近期上升主题（动能降序），其余按 2025 年热度水平降序；T3→T2→T4→T5→T1
        rest = sorted([t for t in topics_view if not t["is_rising"]], key=lambda t: t["trend"]["end"], reverse=True)
        by_attention = rising_sorted + rest
        for rank, topic in enumerate(by_attention, start=1):
            topic["attention_rank"] = rank
        return data, charts, topics_view, rising_sorted, by_momentum, by_attention

    @app.route("/")
    def dashboard():
        data, charts, topics_view, rising_sorted, by_momentum, by_attention = _build_context()
        return render_template(
            "index.html",
            kpi=data["kpi"], overview=data["overview"], words=data["words"], lda=data["lda"],
            yearly=data["yearly"], topics=topics_view, rising_sorted=rising_sorted,
            by_momentum=by_momentum, by_attention=by_attention, charts=charts,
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
                    "end_2025_pct": round(trend["end"], 4),
                    "recent_slope_pp_per_year": round(trend["recent_slope"], 4),
                    "recent_r2": round(trend["recent_r2"], 4),
                    "full_slope_pp_per_year": round(trend["full_slope"], 4),
                    "full_r2": round(trend["full_r2"], 4),
                    "net_change_pp": round(trend["net"], 2), "is_rising_top2": trend["is_rising"],
                }
            )
        return jsonify(
            {
                "kpi": data["kpi"], "annual_counts": data["overview"]["year_counts"],
                "length_stats": {k: v for k, v in data["overview"]["length"].items() if k not in ("hist", "by_year")},
                "top_words": data["words"]["top30"], "tfidf_top30": data["words"]["tfidf_top30"],
                "experiments": data["lda"]["experiments"], "stability": data["lda"]["stability"],
                "topics": topics_view, "rising_ids": data["yearly"]["rising_ids"],
                "rising_method": data["yearly"]["method_note"],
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
