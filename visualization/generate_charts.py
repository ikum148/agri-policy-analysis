"""pyecharts 图表导出脚本（组员3 · Day2—Day3 可视化）。

运行：
    python visualization/generate_charts.py
    python visualization/generate_charts.py --out visualization/figures/html

说明：
* 不重新训练 LDA，只读取 data/results 与 experiments 中已生成的真实结果；
* 与最终展示页面（app/app.py）共用 visualization/charts.py 的同一套 pyecharts 构建器；
* 每张图导出为一个可离线打开的独立 HTML（本地加载 app/assets/vendor 下的 ECharts），
  便于在报告中单图查看、调试或在答辩时演示交互 tooltip。
* 带完整导航、卡片与解读文字的最终页面请运行：python app/app.py。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from visualization.charts import build_charts, chart_fragment
from visualization.config import FIGURES_DIR, VENDOR_DIR
from visualization.data_loader import load_dashboard_data

CHART_TITLES = {
    "annual_bar": "年度文本数量（柱状图）",
    "length_hist": "文本长度分布（直方图）",
    "word_freq_bar": "高频词 Top 30（横向柱状图）",
    "word_cloud": "高频词词云（Top 100）",
    "tfidf_bar": "TF-IDF 关键词 Top 30（横向柱状图）",
    "model_eval": "LDA 候选主题数评价：Coherence × Perplexity",
    "topic_1": "Topic 1 主题关键词及权重 Top 15",
    "topic_2": "Topic 2 主题关键词及权重 Top 15",
    "topic_3": "Topic 3 主题关键词及权重 Top 15",
    "topic_4": "Topic 4 主题关键词及权重 Top 15",
    "topic_5": "Topic 5 主题关键词及权重 Top 15",
    "topic_heatmap": "年度主题强度热力图（2020—2025）",
    "topic_share_heatmap": "年度主导主题占比热力图（2020—2025）",
    "topic_trend": "近期上升最快主题（T3、T2）与参照主题折线图（带时间轴）",
    "spark_1": "Topic 1 年度强度迷你趋势线",
    "spark_2": "Topic 2 年度强度迷你趋势线",
    "spark_3": "Topic 3 年度强度迷你趋势线",
    "spark_4": "Topic 4 年度强度迷你趋势线",
    "spark_5": "Topic 5 年度强度迷你趋势线",
}

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 农业政策文本挖掘分析平台</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:32px 20px 48px; background:#F5F4EF; color:#2F403A;
         font-family:"Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif; }}
  .shell {{ max-width:1080px; margin:0 auto; background:#fff; border:1px solid #DDE2DD; border-top:2px solid #1F5F55;
           border-radius:2px; padding:30px 32px 24px; }}
  .kicker {{ margin:0 0 6px; color:#1F5F55; font-size:11px; font-weight:700; letter-spacing:.14em; }}
  h1 {{ margin:0 0 6px; font-size:24px; color:#2F403A; letter-spacing:.01em; }}
  .sub {{ margin:0 0 14px; color:#687873; font-size:13px; line-height:1.7; }}
  .chart {{ width:100%; }}
  .foot {{ margin-top:14px; padding-top:12px; border-top:1px solid #DDE2DD; color:#687873; font-size:12px; }}
  .foot a {{ color:#1F5F55; text-decoration:none; }}
  @media (max-width:640px) {{ body {{ padding:14px 10px; }} .shell {{ padding:20px 14px; }} h1 {{ font-size:20px; }} }}
</style>
<!-- 离线加载本地 ECharts 内核与词云扩展：先于 pyecharts 生成的图表脚本执行 -->
<script src="../../../app/assets/vendor/echarts.min.js"></script>
<script src="../../../app/assets/vendor/echarts-wordcloud.min.js"></script>
</head>
<body>
<main class="shell">
  <p class="kicker">AGRIPOLICY INTELLIGENCE · PYECHARTS</p>
  <h1>{title}</h1>
  <p class="sub">{subtitle}</p>
  <div class="chart">{fragment}</div>
  <p class="foot">数据来源：农业农村部官网公开政策文本（2020—2025，295 篇） · 图表由农业政策文本挖掘分析平台（Flask + pyecharts）的同一套构建器直接导出，不重新训练模型。</p>
</main>
</body>
</html>
"""

SUBTITLES = {
    "annual_bar": "2020—2025 年各年度入库政策文本数量，单位：篇；2025 年为最新入库年度。",
    "length_hist": "清洗后政策正文的字符数分布，单位：篇；均值 4,233 字、中位数 3,562 字，呈右偏长尾。",
    "word_freq_bar": "全部政策分词后的词语出现频次 Top 30，单位：次；悬停可查看完整数值。",
    "word_cloud": "Top 100 高频词，字号越大代表出现频次越高；颜色仅作视觉区分。",
    "tfidf_bar": "全局平均 TF-IDF 权重 Top 30；权重越高，词语对区分政策文本越有意义。",
    "model_eval": "候选主题数 K=5–10 的双轴评价；K=5 一致性处于第一梯队、多随机种子平均更稳健且可解释，最终选择 K=5。",
    "topic_heatmap": "同一最终 K=5 模型推断的年度平均主题概率（%）；颜色越深表示强度越高。",
    "topic_share_heatmap": "各年度主题主导文档数占当年文档总数的比例（%）；主导主题为每篇文档概率最高的主题，颜色越深表示占比越高。",
    "topic_trend": "按近期动能（2023—2025 年度平均概率的线性斜率）排序，高亮 T3 兽药农药监管与畜禽质量安全、T2 渔政执法与渔船安全监管；全区间斜率同向作为稳健性校验，其余主题为参照。",
}


def render_offline_html(name: str, chart, out_dir: Path) -> Path:
    title = CHART_TITLES.get(name, name)
    subtitle = SUBTITLES.get(name, "")
    if name.startswith("topic_") and name[6:].isdigit():
        subtitle = "最终 LDA 模型 K=5；展示该主题下权重最高的 15 个代表性关键词（Topic–Word 概率）。"
    elif name.startswith("spark_"):
        subtitle = "年度平均主题强度（%）的迷你趋势线，用于创业机会条目的年度轨迹。"
    fragment = chart_fragment(chart)
    html = PAGE.format(title=title, subtitle=subtitle, fragment=fragment)
    path = out_dir / f"{name}.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="导出农业政策分析平台的 pyecharts 独立图表（离线 HTML）")
    parser.add_argument("--out", default=str(FIGURES_DIR / "html"), help="输出目录，默认 visualization/figures/html")
    parser.add_argument("--only", nargs="*", default=None, help="仅导出指定图表名，如 annual_bar word_cloud")
    args = parser.parse_args()

    if not VENDOR_DIR.exists():
        raise SystemExit(f"缺少本地 ECharts 资源目录：{VENDOR_DIR}")
    data = load_dashboard_data()
    charts = build_charts(data)
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    names = args.only if args.only else list(charts.keys())
    written = []
    for name in names:
        if name not in charts:
            raise SystemExit(f"未知图表名：{name}；可选：{', '.join(charts)}")
        written.append(render_offline_html(name, charts[name], out_dir))
    print(f"[pyecharts] 已导出 {len(written)} 张离线图表至：{out_dir}")
    for p in written:
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")
    print("提示：完整交互展示页面请运行 `python app/app.py`。")


if __name__ == "__main__":
    main()
