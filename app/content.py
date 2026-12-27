"""模块五“关注领域研判与创业机会”的编辑性内容与政策依据校验。

内容对应 2026-12-26 基于当前分词版本重新训练的最终 K=5 LDA 模型。
1. 主题名称、关注研判、赛道方向均是**基于文本的解读性建议**，不是政策原文结论，也不构成投资建议；
2. 每条政策依据通过 doc_id 绑定 cleaned_policies.csv，文号、日期、链接取自真实数据；
3. 引文必须是政策正文的连续原文片段（忽略排版空白后做子串校验）。
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

import pandas as pd

from visualization.config import PROJECT_ROOT

CLEAN_PATH = PROJECT_ROOT / "data" / "processed" / "cleaned_policies.csv"
_WS_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WS_RE.sub("", str(text))


TOPIC_STORIES: dict[str, dict[str, Any]] = {
    "Topic 1": {
        "tone": "cool",
        "attention": "审慎观察",
        "attention_note": "长期议题仍在，但近期文本热度明显收缩，宜跟踪政策落地而非追短期热度。",
        "trend_tag": "波动收缩 · 2025 年明显回落",
        "verdict": "年度平均概率在 2023 年达到阶段高点 19.54% 后回落，2025 年仅 3.16%；全期斜率 -1.14 个百分点/年（R²=0.133）解释力有限，更适合视为波动调整。",
        "directions": [
            {
                "title": "深远海养殖装备与智慧渔业技术服务",
                "desc": "面向养殖企业、现代渔业园区和海洋牧场，提供重力式网箱、桁架类网箱、养殖平台及养殖工船相关的智能化装备运维、环境监测、精准投喂与数字化管理方案。",
                "basis_ids": [180],
            },
            {
                "title": "水产绿色健康养殖与尾水治理服务",
                "desc": "围绕生态健康养殖模式推广、养殖尾水治理、水产养殖用药减量与配合饲料替代，提供技术咨询、设施改造和托管运营服务，服务水产养殖绿色转型。",
                "basis_ids": [25],
            },
        ],
        "basis": [
            {
                "doc_id": 180,
                "alias": "《关于加快推进深远海养殖发展的意见》",
                "quote": "加强深远海养殖技术和设施装备研发创新，不断提高信息化、智能化、现代化水平",
            },
            {
                "doc_id": 25,
                "alias": "《关于实施2020年水产绿色健康养殖“五大行动”的通知》",
                "quote": "大力推广生态健康养殖模式，稳步推动水产养殖尾水治理，持续促进水产养殖用药减量",
            },
        ],
    },
    "Topic 2": {
        "tone": "up",
        "attention": "持续关注",
        "attention_note": "水平与动能双高：2025 年年度平均概率 23.21%，为六年来最高；全期、近期斜率均为正。",
        "trend_tag": "稳步升温 · 上升最快 No.2",
        "verdict": "年度平均概率由 2020 年 13.15% 升至 2025 年 23.21%，五年净增 10.06 个百分点；近期斜率 +2.55 个百分点/年（R²=0.891），是上升趋势最平稳的主题。",
        "directions": [
            {
                "title": "智慧渔政与渔船动态监管技术服务",
                "desc": "面向渔政部门、渔港和渔船管理单位，提供渔船动态监控、船位与进出港报告等数据治理、违规线索研判、执法辅助与监测终端运维服务。",
                "basis_ids": [215],
            },
            {
                "title": "渔船安全合规与第三方隐患排查服务",
                "desc": "面向沿海船东、船员和渔业主管部门，开展出海前安全隐患自查辅导、船员配备核查、渔港第三方专业性隐患排查、安全培训与整改闭环服务，并可配套数字化管理工具。",
                "basis_ids": [294],
            },
        ],
        "basis": [
            {
                "doc_id": 215,
                "alias": "《“中国渔政亮剑2024”系列专项执法行动方案》",
                "quote": "利用好全国渔船动态监控管理系统等信息化手段，开展动态船位实时监测，及时筛查研判渔船违规行为",
            },
            {
                "doc_id": 294,
                "alias": "《关于切实加强核定乘员10人及以上海洋渔船安全监管的通知》",
                "quote": "船籍港地渔业主管部门通过聘请行业专家、第三方专业人员以及协调渔船检验人员等方式，牵头组织开展专业性隐患排查工作",
            },
        ],
    },
    "Topic 3": {
        "tone": "hot",
        "attention": "优先关注",
        "attention_note": "近期动能与当期水平均居首：2025 年 31.70% 为五年最高值，近期斜率 +8.76 个百分点/年，且拟合优度 R²=0.992。",
        "trend_tag": "加速升温 · 上升最快 No.1",
        "verdict": "年度平均概率由 2022 年低点 9.94% 连续三年升至 2025 年 31.70%，近期斜率 +8.76 个百分点/年；全期斜率 +2.23（R²=0.310），升温主要集中在近三年。",
        "directions": [
            {
                "title": "兽药 GMP 合规咨询与质量控制服务",
                "desc": "面向兽药生产企业提供新版兽药 GMP 改造、生产线命名、检查验收申报、质量体系文件与验证检测等合规咨询，并可延伸至农药、饲料等农资合规与质量追溯服务。",
                "basis_ids": [69],
            },
            {
                "title": "动物检疫数字化与畜禽产品质量安全服务",
                "desc": "面向养殖、屠宰、流通企业及主管部门，提供动物检疫无纸化出证、检疫信息系统对接、官方兽医业务培训、屠宰质量安全风险监测与第三方检测服务。",
                "basis_ids": [227],
            },
        ],
        "basis": [
            {
                "doc_id": 69,
                "alias": "《关于进一步做好新版兽药GMP实施工作的通知》",
                "quote": "为进一步做好《兽药生产质量管理规范（2020年修订）》（以下简称新版兽药GMP）贯彻实施工作",
            },
            {
                "doc_id": 227,
                "alias": "《关于开展动物检疫监督“强基固本 提质增效”专项行动的通知》",
                "quote": "加快推进动物检疫无纸化出证",
            },
        ],
    },
    "Topic 4": {
        "tone": "base",
        "attention": "存量关注",
        "attention_note": "规模仍是基本盘：2020—2025 年总体平均概率 30.58% 居五主题之首，但近期斜率 -1.20 个百分点/年，处于持续回落通道。",
        "trend_tag": "规模领先 · 持续回落",
        "verdict": "总体平均概率 30.58% 仍为五主题最高，但年度值由 2020 年 37.09% 降至 2025 年 26.05%，全期与近期斜率分别为 -1.96、-1.20 个百分点/年，呈持续回落。",
        "directions": [
            {
                "title": "农业品牌培育与数字营销服务",
                "desc": "面向区域公用品牌、农业龙头企业和农民合作社，提供品牌定位与标准体系、包装与内容设计、电商直播运营、展会推介和消费数据服务，对接农产品消费扩容与品牌精品培育需求。",
                "basis_ids": [130],
            },
            {
                "title": "乡村农文旅融合与休闲农业运营服务",
                "desc": "面向休闲农业园区、乡村民宿、农事体验与研学基地，提供主题策划、课程设计、运营托管、品牌传播和数字化导览服务，承接农业多种功能拓展与农文旅融合需求。",
                "basis_ids": [88],
            },
        ],
        "basis": [
            {
                "doc_id": 130,
                "alias": "《农业品牌精品培育计划（2022—2025年）》",
                "quote": "推动营销与数字技术结合，创新营销模式",
            },
            {
                "doc_id": 88,
                "alias": "《关于拓展农业多种功能 促进乡村产业高质量发展的指导意见》",
                "quote": "以乡村休闲旅游业为重点拓展农业多种功能",
            },
        ],
    },
    "Topic 5": {
        "tone": "cool",
        "attention": "审慎观察",
        "attention_note": "体系性支撑议题仍在，但热度自 2021 年高点 23.37% 回落至 2025 年 15.88%，近期斜率 -1.91 个百分点/年，机会更偏稳健的存量服务。",
        "trend_tag": "高位回落 · 温和降温",
        "verdict": "年度平均概率由 2021 年高点 23.37% 回落至 2025 年 15.88%，近期斜率 -1.91 个百分点/年；2020→2025 净变化 -1.35 个百分点，属于高位后的温和降温。",
        "directions": [
            {
                "title": "新型经营主体辅导与规范化代运营服务",
                "desc": "面向农民合作社、家庭农场等主体，提供组织治理、财务规范、项目申报、品牌营销、融资对接等辅导员式专业服务；也可为地方主管部门提供辅导员培训、选聘与绩效评价支持。",
                "basis_ids": [126],
            },
            {
                "title": "产地仓储保鲜冷链设施建设与运营服务",
                "desc": "面向新型农业经营主体，提供产地冷藏保鲜设施申报咨询、建设方案、信息自动化采集配套及共用运营服务，提升农产品产后减损与错峰销售能力。",
                "basis_ids": [36],
            },
        ],
        "basis": [
            {
                "doc_id": 126,
                "alias": "《新型农业经营主体辅导员工作规程》",
                "quote": "面向农民合作社、家庭农场等新型农业经营主体，从事组织建设、规范运营、财务会计、市场营销、绿色发展、技术支持等辅导服务工作",
            },
            {
                "doc_id": 36,
                "alias": "《关于进一步加强农产品仓储保鲜冷链设施建设工作的通知》",
                "quote": "鼓励在产业重点县（市、区）整县推进，满足新型农业经营主体建设需要",
            },
        ],
    },
}


@lru_cache(maxsize=1)
def load_topic_stories() -> dict[str, dict[str, Any]]:
    docs = pd.read_csv(CLEAN_PATH, encoding="utf-8").set_index("id")
    stories: dict[str, dict[str, Any]] = {}
    for topic_id, story in TOPIC_STORIES.items():
        enriched_basis = []
        for entry in story["basis"]:
            doc_id = entry["doc_id"]
            if doc_id not in docs.index:
                raise ValueError(f"{topic_id} 引用的政策 id={doc_id} 不存在")
            row = docs.loc[doc_id]
            content_norm = _normalize(row["content"])
            quote_norm = _normalize(entry["quote"])
            if quote_norm not in content_norm:
                raise ValueError(f"{topic_id} 政策 id={doc_id} 的引文未在正文中找到：{entry['quote']}")
            enriched_basis.append(
                {
                    **entry,
                    "title": str(row["title"]),
                    "doc_number": "" if pd.isna(row["doc_number"]) else str(row["doc_number"]),
                    "publish_date": str(row["publish_date"]),
                    "year": int(row["year"]),
                    "source": str(row["source"]),
                    "url": str(row["url"]),
                }
            )
        stories[topic_id] = {**story, "basis": enriched_basis, "id": topic_id}
    return stories


if __name__ == "__main__":
    result = load_topic_stories()
    for key, value in result.items():
        print(key, value["attention"], value["trend_tag"], "| 引文校验通过:", len(value["basis"]))
