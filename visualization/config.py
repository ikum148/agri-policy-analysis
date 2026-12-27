"""农业政策分析平台 · 可视化统一配置（学术报告风格 · pyecharts）。

组员3维护。页面与独立图表共用同一套字体、色板和主题元数据：
* 全文与图表统一使用无衬线中文字体（Microsoft YaHei）；
* 主色为低饱和松柏绿，正文墨色，仅用陶土色强调“上升/需关注”；
* 五个主题各有一个固定低饱和色，在关键词图、折线图、赛道研判中保持一致。
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = DATA_DIR / "results"
FIGURES_DIR = PROJECT_ROOT / "visualization" / "figures"
REPORTS_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"
VENDOR_DIR = PROJECT_ROOT / "app" / "assets" / "vendor"

# 学术报告风格色板：少色、低饱和、无渐变装饰
PALETTE = {
    "ink": "#1F2D2A",
    "text": "#2F403A",
    "muted": "#687873",
    "faint": "#8A9691",
    "line": "#D9DFDA",
    "grid": "#E3E8E4",
    "paper": "#F5F4EF",
    "surface": "#FFFFFF",
    "subtle": "#F7F8F5",
    "primary": "#1F5F55",
    "primary_mid": "#4F867B",
    "primary_light": "#B9CEC7",
    "primary_pale": "#E6EEEA",
    "accent": "#A6583E",
    "accent_mid": "#C27B5F",
    "accent_pale": "#F2E7E1",
    "ochre": "#A87936",
}

# 统一字体：页面、SVG/Canvas 图表、提示框均使用同一字体栈
FONT_FAMILY = '"Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif'

# ---------------------------------------------------------------------------
# 重新训练后的最终主题（当前分词 + RANDOM_SEED=42 + K=5）。
# 关键词与权重来自 data/results/lda_topics.json；名称为解读性命名，待小组确认。
# ---------------------------------------------------------------------------
TOPIC_META = [
    {
        "number": 1,
        "id": "Topic 1",
        "name": "渔业发展与生物安全防控",
        "short_name": "渔业发展与生物安全防控",
        "color": "#3F8578",
        "ink": "#2E6B60",
        "light": "#A6C9BF",
        "soft": "rgba(63,133,120,0.07)",
        "tagline": "渔业 · 养殖 · 水生生物保护 · 绿色防控",
        "summary": "聚焦渔业高质量发展、水产绿色健康养殖与水生生物资源养护，同时涵盖病虫害防控、动物病原实验室等生物安全议题。",
    },
    {
        "number": 2,
        "id": "Topic 2",
        "name": "渔政执法与渔船安全监管",
        "short_name": "渔政执法与渔船安全监管",
        "color": "#A87936",
        "ink": "#8B6226",
        "light": "#DCC49A",
        "soft": "rgba(168,121,54,0.08)",
        "tagline": "渔政 · 捕捞 · 渔船 · 伏季休渔 · 专项执法",
        "summary": "以渔政亮剑、海洋伏季休渔、渔船安全监管为核心，强调执法监管、船舶与船员管理及渔业生产秩序。",
    },
    {
        "number": 3,
        "id": "Topic 3",
        "name": "兽药农药监管与畜禽质量安全",
        "short_name": "兽药农药监管与畜禽质量安全",
        "color": "#3F6F8F",
        "ink": "#315D7A",
        "light": "#A9C3D4",
        "soft": "rgba(63,111,143,0.08)",
        "tagline": "兽药 · 农药 · 动物检疫 · 畜禽养殖 · 质量安全",
        "summary": "围绕兽药农药等农业投入品监管、动物检疫与畜禽屠宰质量安全，也涉及畜禽粪污资源化与秸秆综合利用等绿色生产议题。",
    },
    {
        "number": 4,
        "id": "Topic 4",
        "name": "乡村产业融合与品牌培育",
        "short_name": "乡村产业融合与品牌培育",
        "color": "#866A8F",
        "ink": "#6D5676",
        "light": "#CEBFD3",
        "soft": "rgba(134,106,143,0.08)",
        "tagline": "乡村产业 · 农产品 · 品牌 · 文化 · 绿色 · 农民培育",
        "summary": "覆盖乡村特色产业、农产品加工与品牌培育、休闲农业与乡村文化、高素质农民培育及农业绿色发展。",
    },
    {
        "number": 5,
        "id": "Topic 5",
        "name": "新型经营主体与农业社会化服务",
        "short_name": "新型经营主体与农业社会化服务",
        "color": "#73805A",
        "ink": "#5C6845",
        "light": "#C7CEB1",
        "soft": "rgba(115,128,90,0.08)",
        "tagline": "合作社 · 家庭农场 · 社会化服务 · 冷链设施 · 惠农项目",
        "summary": "聚焦农民合作社、家庭农场等新型农业经营主体培育，以及农业生产托管、辅导员服务、仓储冷链与设施农业等支撑体系。",
    },
]

TOPIC_BY_ID = {t["id"]: t for t in TOPIC_META}
