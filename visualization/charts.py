"""pyecharts 图表构建器（学术报告风格，统一字体 / 色板 / 坐标轴规范）。

全部图表共用：Microsoft YaHei 字体、低饱和松柏绿主色、细虚线网格、无渐变扁平填充。
页面 app/app.py 与独立导出 generate_charts.py 均调用本模块。
"""
from __future__ import annotations

import json
import re
from typing import Any

from pyecharts import options as opts
from pyecharts.charts import Bar, HeatMap, Line, WordCloud
from pyecharts.commons.utils import JsCode

from visualization.config import FONT_FAMILY, PALETTE, TOPIC_BY_ID, TOPIC_META

INK = PALETTE["ink"]
TEXT = PALETTE["text"]
MUTED = PALETTE["muted"]
GRID = PALETTE["grid"]
PRIMARY = PALETTE["primary"]
PRIMARY_MID = PALETTE["primary_mid"]
PRIMARY_LIGHT = PALETTE["primary_light"]
ACCENT = PALETTE["accent"]
OCHRE = PALETTE["ochre"]
AXIS_LINE = "#C9D1CC"


def _init(height: str, width: str = "100%") -> opts.InitOpts:
    return opts.InitOpts(
        width=width,
        height=height,
        bg_color="transparent",
        animation_opts=opts.AnimationOpts(animation_duration=600, animation_easing="cubicOut"),
    )


def _grid(chart, left=56, right=24, top=32, bottom=32, contain_label=False):
    chart.options["grid"] = {
        "show": False, "left": left, "right": right, "top": top, "bottom": bottom,
        "containLabel": contain_label,
    }
    return chart


def _text_style(size=12, color=TEXT, weight="normal"):
    return opts.TextStyleOpts(color=color, font_size=size, font_family=FONT_FAMILY, font_weight=weight)


def _tooltip(trigger="item", axis_pointer="line"):
    return opts.TooltipOpts(
        trigger=trigger,
        axis_pointer_type=axis_pointer,
        background_color="#1F2D2A",
        border_width=0,
        textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
    )


def _category_axis(margin=11, size=12.5, color=TEXT, weight="normal", show_line=False):
    return opts.AxisOpts(
        type_="category",
        axisline_opts=opts.AxisLineOpts(
            is_show=show_line, linestyle_opts=opts.LineStyleOpts(color=AXIS_LINE, width=1)
        ),
        axistick_opts=opts.AxisTickOpts(is_show=False),
        axislabel_opts=opts.LabelOpts(
            color=color, font_size=size, font_weight=weight, font_family=FONT_FAMILY, margin=margin
        ),
        splitline_opts=opts.SplitLineOpts(is_show=False),
    )


def _value_axis(name="", min_=None, max_=None, interval=None, color=MUTED, formatter=None):
    return opts.AxisOpts(
        type_="value",
        name=name,
        name_textstyle_opts=_text_style(12, MUTED),
        name_gap=16,
        min_=min_, max_=max_, interval=interval,
        axisline_opts=opts.AxisLineOpts(is_show=False),
        axistick_opts=opts.AxisTickOpts(is_show=False),
        axislabel_opts=opts.LabelOpts(
            color=color, font_size=11.5, font_family=FONT_FAMILY,
            formatter=formatter if formatter is not None else "{value}",
        ),
        splitline_opts=opts.SplitLineOpts(
            is_show=True, linestyle_opts=opts.LineStyleOpts(color=GRID, type_="dashed", width=1)
        ),
    )


# ===========================================================================
# 模块一：数据概况
# ===========================================================================
def annual_count_bar(overall: dict[str, Any]) -> Bar:
    rows = overall["year_counts"]
    years = [str(r["year"]) for r in rows]
    counts = [r["count"] for r in rows]
    bar = Bar(init_opts=_init("324px"))
    bar.add_xaxis(years)
    items = []
    for year, count in zip(years, counts):
        color = PRIMARY if year == years[-1] else PRIMARY_MID
        items.append(
            opts.BarItem(
                name=year, value=count,
                itemstyle_opts=opts.ItemStyleOpts(color=color, border_radius=[2, 2, 0, 0]),
                label_opts=opts.LabelOpts(
                    is_show=True, position="top", formatter=f"{count}", color=TEXT,
                    font_size=12, font_family=FONT_FAMILY, font_weight="bold",
                ),
            )
        )
    bar.add_yaxis("政策文本数量", items, bar_width="38%", category_gap="46%", color=PRIMARY_MID, z=3)
    bar.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="axis", axis_pointer_type="shadow", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(
                r"""function(params){var p=params[0];return p.axisValue+' 年<br/>政策文本数量：<b>'+p.value+'</b> 篇';}"""
            ),
        ),
        legend_opts=opts.LegendOpts(is_show=False),
        xaxis_opts=_category_axis(margin=12, size=12.5, color=TEXT, weight="bold"),
        yaxis_opts=_value_axis(
            name="文本数量（篇）", min_=0, max_=int((max(counts) // 10 + 1) * 10), interval=10, color=MUTED
        ),
    )
    return _grid(bar, left=60, right=20, top=40, bottom=34)


def length_histogram(overall: dict[str, Any]) -> Bar:
    hist = overall["length"]["hist"]
    labels = [h["label"] for h in hist]
    counts = [h["count"] for h in hist]
    total = sum(counts)
    peak = max(counts)
    bar = Bar(init_opts=_init("324px"))
    bar.add_xaxis(labels)
    items = []
    for h, count in zip(hist, counts):
        is_peak = count == peak
        items.append(
            opts.BarItem(
                name=h["label"], value=count,
                itemstyle_opts=opts.ItemStyleOpts(
                    color=PRIMARY if is_peak else "#7FA79D", border_radius=[2, 2, 0, 0]
                ),
                label_opts=opts.LabelOpts(
                    is_show=True, position="top", formatter=str(count),
                    color=TEXT, font_size=11, font_family=FONT_FAMILY, font_weight="bold",
                ),
            )
        )
    bar.add_yaxis("政策文本数量", items, bar_width="52%", category_gap="34%", color="#7FA79D", z=3)
    formatter = r"""function(params){var p=params[0];return p.axisValue+' 字<br/>政策文本数量：<b>'+p.value+'</b> 篇';}"""
    bar.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="axis", axis_pointer_type="shadow", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(formatter),
        ),
        legend_opts=opts.LegendOpts(is_show=False),
        xaxis_opts=opts.AxisOpts(
            type_="category",
            axisline_opts=opts.AxisLineOpts(is_show=False),
            axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(color=MUTED, font_size=10.5, font_family=FONT_FAMILY, rotate=30, margin=10),
            splitline_opts=opts.SplitLineOpts(is_show=False),
        ),
        yaxis_opts=_value_axis(name="文本数量（篇）", min_=0, max_=90, interval=20, color=MUTED),
    )
    return _grid(bar, left=60, right=18, top=40, bottom=64)


# ===========================================================================
# 模块二：文本特征分析
# ===========================================================================
def _horizontal_rank_bar(
    rows: list[dict[str, Any]], *, name_key: str, value_key: str, series_name: str, height: str,
    color: str, top_color: str, value_axis_name: str, axis_max: float, label_formatter,
    tooltip_formatter, integer_axis: bool = True, y_label_size: float = 12.2,
) -> Bar:
    names = [str(r[name_key]) for r in rows][::-1]
    values = [r[value_key] for r in rows][::-1]
    ranks = [r["rank"] for r in rows][::-1]
    bar = Bar(init_opts=_init(height))
    bar.add_xaxis(names)
    items = []
    for rank, name, value in zip(ranks, names, values):
        items.append(
            opts.BarItem(
                name=name, value=round(float(value), 6) if not integer_axis else int(value),
                itemstyle_opts=opts.ItemStyleOpts(color=top_color if rank <= 3 else color, border_radius=[0, 2, 2, 0]),
                label_opts=opts.LabelOpts(
                    is_show=True, position="right", formatter=label_formatter,
                    color=TEXT if rank <= 3 else MUTED, font_size=11, font_family=FONT_FAMILY,
                    font_weight="bold" if rank <= 3 else "normal", distance=7,
                ),
            )
        )
    bar.add_yaxis(
        series_name=series_name, y_axis=items, bar_width="54%", category_gap="36%", color=color,
        label_opts=opts.LabelOpts(is_show=True, position="right", font_family=FONT_FAMILY), z=3,
    )
    bar.reversal_axis()
    bar.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="item", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(tooltip_formatter),
        ),
        legend_opts=opts.LegendOpts(is_show=False),
        xaxis_opts=opts.AxisOpts(
            type_="value", name=value_axis_name, name_textstyle_opts=_text_style(11.5, MUTED),
            name_gap=34, name_location="middle", min_=0, max_=axis_max, split_number=5,
            axisline_opts=opts.AxisLineOpts(is_show=False), axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=_text_style(10.5, PALETTE["faint"]),
            splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(color=GRID, type_="dashed", width=1)),
        ),
        yaxis_opts=opts.AxisOpts(
            type_="category", axisline_opts=opts.AxisLineOpts(is_show=False),
            axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(
                color=TEXT, font_size=y_label_size, font_family=FONT_FAMILY, margin=10, interval=0
            ),
            splitline_opts=opts.SplitLineOpts(is_show=False),
        ),
    )
    bottom_margin = 60 if value_axis_name else 30
    return _grid(bar, left=18, right=72, top=16, bottom=bottom_margin, contain_label=True)


def word_frequency_bar(words: dict[str, Any]) -> Bar:
    rows = words["top30"]
    return _horizontal_rank_bar(
        rows, name_key="word", value_key="count", series_name="出现频次", height="584px",
        color="#5B9187", top_color=PRIMARY, value_axis_name="出现频次（次）", axis_max=8400,
        label_formatter=JsCode("function(p){return p.value.toLocaleString('en-US');}"),
        tooltip_formatter=r"""function(p){return '<b>'+p.data.name+'</b><br/>出现频次：'+Number(p.value).toLocaleString('en-US')+' 次';}""",
        integer_axis=True,
    )


def word_cloud_chart(words: dict[str, Any]) -> WordCloud:
    palette = ["#1F5F55", "#3F6F8F", "#A6583E", "#73805A", "#866A8F", "#A87936", "#3F8578", "#5B9187"]
    data = [(item["word"], item["count"]) for item in words["cloud"]]
    wc = WordCloud(init_opts=_init("584px"))
    wc.add(
        series_name="高频词云", data_pair=data, shape="circle", word_gap=5, word_size_range=[15, 68],
        rotate_step=0, is_draw_out_of_bound=False,
        tooltip_opts=opts.TooltipOpts(
            is_show=True, background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(r"""function(p){return '<b>'+p.name+'</b><br/>出现频次：'+Number(p.value).toLocaleString('en-US')+' 次';}"""),
        ),
        textstyle_opts=opts.TextStyleOpts(font_family=FONT_FAMILY, font_weight="bold"),
    )
    # pyecharts 2.1.0 WordCloud 与 ECharts 5 扩展的字段兼容性规范化（详见 vendor/README.md）
    series = wc.options["series"][0]
    series.pop("girdSize", None)
    series["gridSize"] = 5
    series["rotationRange"] = [0, 0]
    series["rotationStep"] = 0
    series["textStyle"] = {"fontFamily": FONT_FAMILY, "fontWeight": "bold"}
    series["emphasis"] = {"textStyle": {"shadowBlur": 0}}
    for idx, item in enumerate(series["data"]):
        item["textStyle"] = {"color": palette[idx % len(palette)]}
    wc.set_global_opts(title_opts=opts.TitleOpts(is_show=False), legend_opts=opts.LegendOpts(is_show=False), tooltip_opts=opts.TooltipOpts(is_show=True))
    return wc


def tfidf_bar(words: dict[str, Any]) -> Bar:
    rows = [{"rank": w["rank"], "word": w["word"], "value": round(w["score"], 4)} for w in words["tfidf_top30"]]
    return _horizontal_rank_bar(
        rows, name_key="word", value_key="value", series_name="平均TF-IDF权重", height="584px",
        color="#BC9259", top_color="#8B6226", value_axis_name="平均 TF-IDF 权重", axis_max=0.12,
        label_formatter=JsCode("function(p){return Number(p.value).toFixed(4);}"),
        tooltip_formatter=r"""function(p){return '<b>'+p.data.name+'</b><br/>全局平均 TF-IDF：'+Number(p.value).toFixed(4);}""",
        integer_axis=False,
    )


# ===========================================================================
# 模块三：LDA主题建模
# ===========================================================================
def model_evaluation_chart(lda: dict[str, Any]) -> Bar:
    experiments = lda["experiments"]
    selected_k = lda["selected_k"]
    ks = [str(e["k"]) for e in experiments]
    coherence = [round(e["coherence"], 4) for e in experiments]
    perplexity = [round(e["perplexity"], 2) for e in experiments]
    bar = Bar(init_opts=_init("356px"))
    bar.add_xaxis(ks)
    items = []
    for e in experiments:
        is_selected = e["k"] == selected_k
        items.append(
            opts.BarItem(
                name=str(e["k"]), value=round(e["coherence"], 4),
                itemstyle_opts=opts.ItemStyleOpts(color=PRIMARY if is_selected else PRIMARY_LIGHT, border_radius=[2, 2, 0, 0]),
                label_opts=opts.LabelOpts(
                    is_show=True, position="top", formatter=f"{e['coherence']:.4f}",
                    color=TEXT if is_selected else MUTED, font_size=11, font_family=FONT_FAMILY,
                    font_weight="bold" if is_selected else "normal", distance=6,
                    text_border_color="rgba(255,255,255,0.9)", text_border_width=2,
                ),
            )
        )
    bar.add_yaxis("Coherence（越高越好）", items, yaxis_index=0, color=PRIMARY, bar_width="36%", category_gap="46%", z=2)
    bar.extend_axis(
        yaxis=opts.AxisOpts(
            name="Perplexity（越低越好）", name_textstyle_opts=_text_style(11.5, ACCENT), name_gap=16,
            min_=162, max_=178, interval=4,
            axisline_opts=opts.AxisLineOpts(is_show=False), axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=_text_style(11, ACCENT), splitline_opts=opts.SplitLineOpts(is_show=False),
        )
    )
    line = (
        Line().add_xaxis(ks).add_yaxis(
            "Perplexity（越低越好）", y_axis=perplexity, yaxis_index=1, is_smooth=False, is_symbol_show=True,
            symbol="circle", symbol_size=7, color=ACCENT,
            linestyle_opts=opts.LineStyleOpts(width=2.2, color=ACCENT),
            itemstyle_opts=opts.ItemStyleOpts(color=ACCENT, border_color="#FFFFFF", border_width=1.5),
            label_opts=opts.LabelOpts(
                is_show=False, position="bottom", distance=8,
                formatter=JsCode("function(p){var v=Array.isArray(p.value)?p.value[p.value.length-1]:p.value;return Number(v).toFixed(1);}"),
                color=ACCENT, font_size=10.5, font_family=FONT_FAMILY,
                text_border_color="rgba(255,255,255,0.9)", text_border_width=2,
            ), z=6,
        )
    )
    bar.overlap(line)
    bar.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="axis", axis_pointer_type="shadow", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(
                r"""function(params){var r=params[0].axisValue;var out='<b>候选主题数 K = '+r+'</b>';params.forEach(function(p){var raw=Array.isArray(p.value)?p.value[p.value.length-1]:p.value;var v=p.seriesName.indexOf('Coherence')>=0?Number(raw).toFixed(4):Number(raw).toFixed(2);out+='<br/>'+p.seriesName+'：<b>'+v+'</b>';});return out;}"""
            ),
        ),
        legend_opts=opts.LegendOpts(
            is_show=True, pos_top="0px", pos_left="center", item_width=16, item_height=9, item_gap=20,
            textstyle_opts=_text_style(12, TEXT),
        ),
        xaxis_opts=opts.AxisOpts(
            type_="category", name="候选主题数 K", name_location="middle", name_gap=32,
            name_textstyle_opts=_text_style(11.5, MUTED),
            axisline_opts=opts.AxisLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(color=AXIS_LINE, width=1)),
            axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(color=TEXT, font_size=12.5, font_weight="bold", font_family=FONT_FAMILY, margin=10),
            splitline_opts=opts.SplitLineOpts(is_show=False),
        ),
        yaxis_opts=opts.AxisOpts(
            name="Coherence（越高越好）", name_textstyle_opts=_text_style(11.5, PRIMARY), name_gap=18,
            min_=0.44, max_=0.54, interval=0.02,
            axisline_opts=opts.AxisLineOpts(is_show=False), axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(
                color=MUTED, font_size=11, font_family=FONT_FAMILY,
                formatter=JsCode("function(v){return Number(v).toFixed(2);}"),
            ),
            splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(color=GRID, type_="dashed", width=1)),
        ),
    )
    return _grid(bar, left=64, right=68, top=58, bottom=54)


def topic_keyword_bar(topic: dict[str, Any], top_n: int = 15, height: str = "368px") -> Bar:
    rows = [{"rank": rank, "word": k["word"], "value": k["weight"]} for rank, k in enumerate(topic["keywords"][:top_n], start=1)]
    color, ink = topic["color"], topic["ink"]
    return _horizontal_rank_bar(
        rows, name_key="word", value_key="value", series_name=f"{topic['id']} 关键词权重", height=height,
        color=color, top_color=ink, value_axis_name="", axis_max=0.022,
        label_formatter=JsCode("function(p){return Number(p.value).toFixed(4);}"),
        tooltip_formatter=(
            r"""function(p){return '<b>""" + topic["id"] + " · " + topic["short_name"] + r"""</b><br/>关键词：'+p.data.name+'<br/>主题-词概率：'+Number(p.value).toFixed(4)+'（'+(p.value*100).toFixed(2)+'%）';}"""
        ),
        integer_axis=False, y_label_size=12.2,
    )


# ===========================================================================
# 模块四：年度主题演变
# ===========================================================================
def topic_heatmap(yearly: dict[str, Any], height: str = "380px", metric: str = "strength") -> HeatMap:
    years = [str(y) for y in yearly["years"]]
    if metric == "share":
        source = yearly["dominant_share_pct"]
        series_name = "年度主导文档占比"
        metric_text = "年度主导主题占比"
    else:
        source = yearly["strength_pct"]
        series_name = "年度平均主题概率"
        metric_text = "年度平均主题概率"
    y_labels = [f"T{m['number']} {m['short_name']}" for m in TOPIC_META]
    full_names = [m["name"] for m in TOPIC_META]
    data = []
    max_value = 0.0
    for xi, year in enumerate(yearly["years"]):
        for yi, meta in enumerate(TOPIC_META):
            value = round(source[meta["id"]][xi], 2)
            max_value = max(max_value, value)
            data.append([xi, yi, value])
    heat = HeatMap(init_opts=_init(height))
    heat.add_xaxis(years)
    heat.add_yaxis(
        series_name=series_name, yaxis_data=y_labels, value=data,
        label_opts=opts.LabelOpts(
            is_show=True, position="inside",
            formatter=JsCode("function(p){return Number(p.value[2]).toFixed(1)+'%';}"),
            color="#132D27", font_size=12.5, font_weight="bold", font_family=FONT_FAMILY,
        ),
        itemstyle_opts=opts.ItemStyleOpts(border_color="#FFFFFF", border_width=3, border_radius=0),
    )
    tooltip_js = (
        "function(p){var ys=" + repr(years) + ";var names=" + repr(full_names)
        + ";var d=p.value;return '<b>'+ys[d[0]]+' 年 · '+names[d[1]]+'</b><br/>"
        + metric_text + "：'+Number(d[2]).toFixed(2)+'%';}"
    )
    heat.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="item", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(tooltip_js),
        ),
        legend_opts=opts.LegendOpts(is_show=False),
        xaxis_opts=opts.AxisOpts(
            type_="category", axisline_opts=opts.AxisLineOpts(is_show=False),
            axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(color=TEXT, font_size=12.5, font_weight="bold", font_family=FONT_FAMILY, margin=10),
            splitarea_opts=opts.SplitAreaOpts(is_show=False), splitline_opts=opts.SplitLineOpts(is_show=False),
        ),
        yaxis_opts=opts.AxisOpts(
            type_="category", axisline_opts=opts.AxisLineOpts(is_show=False),
            axistick_opts=opts.AxisTickOpts(is_show=False),
            axislabel_opts=opts.LabelOpts(color=TEXT, font_size=12.5, font_family=FONT_FAMILY, margin=12),
            splitarea_opts=opts.SplitAreaOpts(is_show=False), splitline_opts=opts.SplitLineOpts(is_show=False),
        ),
        visualmap_opts=opts.VisualMapOpts(
            min_=0, max_=float(int(max_value) + (1 if max_value > int(max_value) else 0)),
            is_calculable=True, orient="horizontal", pos_left="center", pos_bottom="8px",
            item_width=14, item_height=220,
            range_color=["#F4F2EA", "#E4ECE4", "#C8DCD3", "#A1C3B8", "#78A99C"],
            range_text=["高", "低"], precision=0, textstyle_opts=_text_style(11, MUTED),
        ),
    )
    return _grid(heat, left=255, right=34, top=22, bottom=78)


def _trend_label(topic_id: str, rising: bool) -> str:
    names = {
        "Topic 1": "T1 渔业发展与生物安全",
        "Topic 2": "T2 渔政执法与渔船监管",
        "Topic 3": "T3 兽药农药与畜禽质量安全",
        "Topic 4": "T4 乡村产业与品牌培育",
        "Topic 5": "T5 经营主体与农业社会化服务",
    }
    return names[topic_id] + ("（升）" if rising else "（参照）")


def topic_trend_line(yearly: dict[str, Any], height: str = "432px") -> Line:
    years = [str(y) for y in yearly["years"]]
    rising_ids = yearly["rising_ids"]
    trends = yearly["trend_by_id"]
    line = Line(init_opts=_init(height))
    line.add_xaxis(years)
    ordered = [TOPIC_BY_ID[tid] for tid in rising_ids if tid in TOPIC_BY_ID] + [m for m in TOPIC_META if m["id"] not in rising_ids]
    for meta in ordered:
        tid = meta["id"]
        is_rising = tid in rising_ids
        values = [round(v, 2) for v in trends[tid]["values"]]
        line.add_yaxis(
            series_name=_trend_label(tid, is_rising), y_axis=values, is_smooth=False, is_symbol_show=True,
            symbol="circle" if is_rising else "emptyCircle", symbol_size=7 if is_rising else 5,
            z=10 if is_rising else 2, color=meta["color"] if is_rising else meta["light"],
            linestyle_opts=opts.LineStyleOpts(
                width=2.8 if is_rising else 1.6, color=meta["color"] if is_rising else meta["light"],
                type_="solid" if is_rising else "dashed",
            ),
            itemstyle_opts=opts.ItemStyleOpts(
                color=meta["color"] if is_rising else "#FFFFFF",
                border_color=meta["color"] if is_rising else meta["light"], border_width=2 if is_rising else 1.5,
            ),
            label_opts=opts.LabelOpts(
                is_show=False, position="top", distance=8,
                formatter=JsCode("function(p){if(p.dataIndex===0)return '';var v=Array.isArray(p.value)?p.value[p.value.length-1]:p.value;return Number(v).toFixed(1)+'%';}"),
                color=meta["ink"] if is_rising else MUTED, font_size=11, font_weight="bold", font_family=FONT_FAMILY,
            ),
            tooltip_opts=opts.TooltipOpts(is_show=True),
        )
    line.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="axis", axis_pointer_type="line", background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=12),
            formatter=JsCode(
                r"""function(params){var list=Array.isArray(params)?params:[params];var first=list[0]||{};var title=first.axisValue||first.name||'';var out='<b>'+title+' 年 · 年度平均主题概率</b>';list.forEach(function(p){var raw=Array.isArray(p.value)?p.value[p.value.length-1]:p.value;out+='<br/>'+p.marker+p.seriesName+'：<b>'+Number(raw).toFixed(2)+'%</b>';});return out;}"""
            ),
        ),
        legend_opts=opts.LegendOpts(
            is_show=True, pos_top="0px", pos_left="center", item_width=17, item_height=9, item_gap=14,
            textstyle_opts=_text_style(11.2, TEXT), inactive_color="#BFC8C3",
        ),
        xaxis_opts=_category_axis(margin=12, size=12.5, color=TEXT, weight="bold", show_line=True),
        yaxis_opts=_value_axis(
            name="年度平均主题概率（%）", min_=0, max_=40, interval=5, color=MUTED,
            formatter=JsCode("function(v){return v+'%';}"),
        ),
    )
    line.set_global_opts(
        datazoom_opts=[
            opts.DataZoomOpts(type_="slider", xaxis_index=0, range_start=0, range_end=100, pos_bottom="6px", height=18, is_show_detail=True),
            opts.DataZoomOpts(type_="inside", xaxis_index=0, range_start=0, range_end=100, is_zoom_on_mouse_wheel=True),
        ]
    )
    # 时间轴滑块与整体学术配色统一（ECharts dataZoom 原生默认蓝色）
    for dz in line.options.get("dataZoom", []):
        if dz.get("type") == "slider":
            dz.opts.update(
                {
                    "borderColor": "#C9D1CC",
                    "backgroundColor": "#F4F5F1",
                    "fillerColor": "rgba(31,95,85,0.14)",
                    "handleStyle": {"color": "#1F5F55", "borderColor": "#1F5F55"},
                    "moveHandleStyle": {"color": "#1F5F55"},
                    "textStyle": {"color": "#687873", "fontFamily": FONT_FAMILY, "fontSize": 10.5},
                    "brushSelect": False,
                }
            )
    return _grid(line, left=68, right=38, top=70, bottom=62)


def topic_sparkline(values: list[float], color: str, year_labels: list[str], height: str = "68px", width: str = "180px") -> Line:
    rounded = [round(v, 2) for v in values]
    line = Line(init_opts=_init(height, width=width))
    line.add_xaxis([str(y) for y in year_labels])
    line.add_yaxis(
        series_name="年度平均主题概率", y_axis=rounded, is_smooth=False, is_symbol_show=True,
        symbol="circle", symbol_size=3.5, color=color,
        linestyle_opts=opts.LineStyleOpts(width=1.8, color=color),
        itemstyle_opts=opts.ItemStyleOpts(color=color, border_color="#FFFFFF", border_width=1),
        label_opts=opts.LabelOpts(is_show=False),
    )
    line.set_global_opts(
        tooltip_opts=opts.TooltipOpts(
            trigger="axis", is_confine=True, background_color="#1F2D2A", border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#FFFFFF", font_family=FONT_FAMILY, font_size=11.5),
            formatter=JsCode(r"""function(params){var p=Array.isArray(params)?params[0]:params;var raw=Array.isArray(p.value)?p.value[p.value.length-1]:p.value;return p.axisValue+' 年：'+Number(raw).toFixed(2)+'%';}"""),
        ),
        legend_opts=opts.LegendOpts(is_show=False),
        xaxis_opts=opts.AxisOpts(type_="category", boundary_gap=False, is_show=False, axisline_opts=opts.AxisLineOpts(is_show=False), axistick_opts=opts.AxisTickOpts(is_show=False), splitline_opts=opts.SplitLineOpts(is_show=False)),
        yaxis_opts=opts.AxisOpts(type_="value", is_show=False, min_=round(min(rounded) - 2, 1), max_=round(max(rounded) + 2, 1), splitline_opts=opts.SplitLineOpts(is_show=False)),
    )
    return _grid(line, left=3, right=5, top=6, bottom=4)


# ===========================================================================
# 嵌入页面
# ===========================================================================
def chart_fragment(chart) -> str:
    html = chart.render_embed()
    match = re.search(r"<body[^>]*>(.*?)</body>", html, re.S)
    if not match:
        raise RuntimeError("无法从 pyecharts render_embed() 输出中提取图表片段")
    return match.group(1).strip()


def build_charts(data: dict[str, Any]) -> dict[str, Any]:
    charts: dict[str, Any] = {}
    charts["annual_bar"] = annual_count_bar(data["overview"])
    charts["length_hist"] = length_histogram(data["overview"])
    charts["word_freq_bar"] = word_frequency_bar(data["words"])
    charts["word_cloud"] = word_cloud_chart(data["words"])
    charts["tfidf_bar"] = tfidf_bar(data["words"])
    charts["model_eval"] = model_evaluation_chart(data["lda"])
    for topic in data["lda"]["topics"]:
        charts[f"topic_{topic['number']}"] = topic_keyword_bar(topic)
    charts["topic_heatmap"] = topic_heatmap(data["yearly"])
    charts["topic_share_heatmap"] = topic_heatmap(data["yearly"], metric="share")
    charts["topic_trend"] = topic_trend_line(data["yearly"])
    for topic in data["lda"]["topics"]:
        trend = data["yearly"]["trend_by_id"][topic["id"]]
        charts[f"spark_{topic['number']}"] = topic_sparkline(trend["values"], topic["color"], data["yearly"]["years"])
    return charts
