# 农业政策文本挖掘分析平台

> 课程设计项目 · 农业政策文本主题挖掘与热点演变分析
> Python · Jieba · TF-IDF · Gensim LDA · **pyecharts 2.1.0** · Flask

以 **2020—2025 年农业农村部官网公开的 295 篇农业政策文本**为样本，按一条清晰的研究叙事组织全部分析与页面：

**收集了什么数据 → 政策文本主要关注什么 → LDA 识别出哪些主题 → 这些主题如何随时间变化 → 哪些领域值得关注 → 对应什么创业机会**

![平台总览](reports/figures/01_platform_overview.png)

---

## 快速开始

看板运行环境：Windows + Python 3.11（Anaconda Python 3.11.5 验证）。运行看板需要 `Flask`、`pyecharts==2.1.0`、`pandas`、`numpy`、`scikit-learn`；完整重训还需 `gensim`、`jieba`（见 `requirements.txt`）。

```bash
pip install -r requirements.txt
python app/app.py
# 打开 http://127.0.0.1:5000
```

- 换端口：cmd `set PORT=5050 && python app/app.py`；PowerShell `$env:PORT=5050; python app/app.py`。
- 页面只读取已保存的 CSV / JSON 结果，不重新训练模型。ECharts 5.5.1 与 echarts-wordcloud 2.1.0 位于 `app/assets/vendor/`，**离线可展示**，不依赖外网 CDN。
- 只读数据接口：`GET /api/summary`（含年度主题均值、近期斜率、全期斜率、实验与稳定性数据）；健康检查：`GET /healthz`。

```bash
# 导出 19 个可离线打开的独立 pyecharts 图表 HTML -> visualization/figures/html/
python visualization/generate_charts.py

# 命令行核对指标并重写派生年度结果 data/results/yearly_evolution.csv、topic_evolution_summary.csv
python -m visualization.data_loader

# 校验 app/content.py 中全部 10 条政策原文引文
PYTHONPATH=. python app/content.py

# 按当前分词快照重新训练 LDA 候选实验与最终 K=5 模型（约 2 分钟，单进程）
python analysis/rebuild_current_results.py

# 用主题热度演变分析程序，从当前最终模型 doc_topic_distribution.csv 重新生成四张演变表
python analysis/topic_evolution.py
```

---

## 页面设计：学术报告式研究叙事

本轮根据反馈对界面与数据口径做了系统性修订：

- **删除**首页大型农业插画、麦穗图形、浮动徽章、深色渐变 Hero、图标与营销式装饰，改为“研究简报”式排版：标题 → 研究问题 → 三项核心事实 → 六步研究路径 → 五个递进模块。
- **减少卡片与装饰**：取消阴影、渐变、大圆角、胶囊标签堆叠与悬浮动画；模块以细分隔线、扁平图表区、留白和文字层级组织，圆角不超过 2px。
- **统一字体与颜色**：页面与所有图表统一 Microsoft YaHei；主色为低饱和松柏绿，正文墨色，陶土色只用于强调“上升/需关注”；五个主题各有一个固定低饱和色，在关键词图、折线图、研判表中一致复用；柱形、热力图、折线均为扁平无渐变样式。
- **叙事主线**：每个模块标题本身就是一个研究问题，并在顶部“研究路径”与每个图表下方“解读”中前后呼应。

| 研究环节 | 模块 | 页面回答的问题 | 主要产物 |
| --- | --- | --- | --- |
| ① | 模块一：数据概况 | 我们收集了什么数据？ | 年度文本数量柱状图、文本长度直方图、数据解读 |
| ② | 模块二：文本特征分析 | 政策文本主要关注什么？ | 高频词 Top30、词云 Top100、TF-IDF Top30、排名迁移对照表、关键词发现 |
| ③ | 模块三：LDA 主题建模 | LDA 识别出了哪些主题？ | 候选 K 评价、K=5 选择依据；**主题点击切换工作台**：Top15 关键词权重图、主题解释、年度切片、高概率代表文档 |
| ④ | 模块四：年度主题演变 | 这些主题如何随时间变化？ | 年度强度/主导文档占比**双视图热力图**、带 **DataZoom 时间轴**的近期上升主题折线、口径说明与精简解读 |
| ⑤ | 模块五：关注领域研判 | 哪些领域值得关注？ | “2025 年水平 × 近期动能”研判表；每个创业方向绑定对应政策依据与引文，可**在原文全文中定位高亮证据** |
| ⑥ | 交互工具 | 数据能否筛选、下载、回到原文？ | **全局年份筛选**（图表高亮/直方图重算/年度切片/趋势缩放/检索联动）、**每图数据 CSV 下载**、**政策原文全文检索**与证据定位对话框 |

配套报告截图（均为最终页面实际渲染捕获，1440 宽）：

| 文件 | 内容 |
| --- | --- |
| [01_platform_overview.png](reports/figures/01_platform_overview.png) | 标题、研究问题、核心指标、六步研究路径、年份筛选条 |
| [02_data_overview.png](reports/figures/02_data_overview.png) | 模块一：年度数量与文本长度 |
| [03_word_frequency_cloud.png](reports/figures/03_word_frequency_cloud.png) | 模块二：高频词柱状图与词云 |
| [04_tfidf_analysis.png](reports/figures/04_tfidf_analysis.png) | 模块二：TF-IDF 排名图与方法对照 |
| [05_model_evaluation.png](reports/figures/05_model_evaluation.png) | 模块三：模型评价与 K=5 选择依据 |
| [06_topic_keywords.png](reports/figures/06_topic_keywords.png) | 模块三：点击切换式主题工作台（Top15 关键词、年度切片、代表文档） |
| [07_annual_topic_heatmap.png](reports/figures/07_annual_topic_heatmap.png) | 模块四：年度主题强度热力图与指标切换；另有 [主导文档占比视图](reports/figures/11_topic_share_heatmap.png) |
| [08_annual_topic_trends.png](reports/figures/08_annual_topic_trends.png) | 模块四：近期上升最快主题、时间轴 DataZoom、计算口径与精简解读 |
| [09_attention_priorities.png](reports/figures/09_attention_priorities.png) | 模块五：关注领域研判表 |
| [10_opportunity_regulatory_quality.png](reports/figures/10_opportunity_regulatory_quality.png) | 模块五：每条创业方向绑定政策条款的证据卡片 |
| [12_policy_evidence_located.png](reports/figures/12_policy_evidence_located.png) | 证据定位：原文对话框内高亮对应条款，附主导主题与概率 |
| [13_policy_search.png](reports/figures/13_policy_search.png) | 政策原文检索：关键词高亮、年份/主题过滤、命中数与元数据 |

---

## 数据一致性复核（本轮重要修订）

### 1. 已核对并统一到“当前分词快照”

复核发现原提交的两类结果与当前 `data/processed/tokenized_policies.csv` 不一致，均已修正：

| 结果 | 原问题 | 处理 | 现状 |
| --- | --- | --- | --- |
| `word_frequency.csv`、`yearly_word_frequency.csv`、`tfidf_keywords.csv`、`doc_tfidf_keywords.csv` | 含“1、农村部、□”等旧分词噪声；部分词计数与当前分词不符 | 用现有 `analysis/word_frequency.py`、`analysis/tfidf.py` 重算 | 与当前分词一致；Top30 全部为有意义的词 |
| `lda_topics.json`、`doc_topic_distribution.csv`、`experiments/lda_experiments.csv` | 主题词含“加快、新、一批、依法”等当前分词计数为 0 的旧词，模型来自更早分词快照 | 沿用成员B模型函数与参数（seed=42、passes=10、alpha/eta='auto'），基于当前分词重训 K=5–10 与最终 K=5，重新生成三个文件及派生表 | 指标、主题词、文档概率、页面解释、报告、机会研判全部一致 |

原始数据 `data/raw/policies.csv` 与清洗后 `cleaned_policies.csv` 未改动；清洗/分词/原始均为 295 条且编号一一对应。当前词典规模 8,290 词、语料 345,011 词次；文档主题分布 295 行，每个文档五个主题概率和与 1 的最大误差约 2.4×10⁻⁶。

### 2. 模型选择的真实指标

重训实验结果（`experiments/lda_experiments.csv`）：

| K | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Coherence (c_v) | 0.523074 | 0.487380 | 0.467528 | **0.532156** | 0.511170 | 0.488072 |
| log_perplexity | −7.444122 | −7.414621 | −7.428618 | −7.383620 | −7.374072 | −7.369570 |
| Perplexity = 2^(−log_perplexity) | 174.14 | 170.62 | 172.28 | 166.99 | 165.89 | **165.37** |

- 单次 seed=42 时 **K=8 的 Coherence 最高**，K=5 以 0.5231 居第二（仅低 0.0091），不再声称“K=5 候选最高”。
- 多随机种子稳健性检查（`experiments/lda_stability_check.csv`，seed=42/1/7/2024）：K=5 平均 Coherence **0.5073** > K=8 **0.4997**；K=8 仅在 seed=42 时更高，对初始化更敏感。
- K=8 出现“秸秆—文化—远洋渔业—生猪—船员”等难以统一命名的混合主题；K=10 虽 Perplexity 最低但 Coherence 仅 0.4881。最终综合“一致性第一梯队 + 多种子平均更稳健 + 可解释性与简约性”选择 **K=5**。

### 3. 当前五个主题（解释性命名，待小组定稿）

| 主题 | 建议名称 | 代表关键词（权重前 5） | 总体平均概率 |
| --- | --- | --- | ---: |
| Topic 1 | 渔业发展与生物安全防控 | 渔业、养殖、防控、水生、执法 | 13.81% |
| Topic 2 | 渔政执法与渔船安全监管 | 执法、渔政、捕捞、渔业、渔船 | 17.19% |
| Topic 3 | 兽药农药监管与畜禽质量安全 | 兽药、动物、农药、秸秆、畜禽 | 19.09% |
| Topic 4 | 乡村产业融合与品牌培育 | 乡村、产业、农民、农产品、支持 | 30.58% |
| Topic 5 | 新型经营主体与农业社会化服务 | 服务、主体、经营、合作社、新型 | 19.33% |

> 总体平均概率为 295 篇文档主题概率的均值（%），与按年度均值再平均略有差异。主题名称为基于关键词、高概率代表文档与趋势的解读性命名，非模型自动输出，需小组确认。

---

## 年度“上升最快”主题：口径修正

**旧口径问题：** 直接用 2020—2025 全区间线性斜率排序并称“上升最快”，容易把低基数、早期一次性峰值误读为持续上升。

**修正后的口径：**

1. **主指标——近期动能：** 最近三年（2023—2025）年度平均主题概率对年份的最小二乘斜率，单位“百分点/年”，衡量当前正在发生的升温速度；
2. **稳健性校验：** 同时要求 2020—2025 全区间斜率同向为正；
3. **水平与动能分开：** 2025 年年度平均概率表示当期热度水平，总体平均概率表示历史规模；不把“上升快”等同于“热度最高”。

| 主题 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 全区间斜率（R²） | 近期斜率（R²） | 关注研判 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| T3 兽药农药监管与畜禽质量安全 | 17.24 | 21.12 | 9.94 | 14.17 | 21.61 | **31.70** | +2.23（0.310） | **+8.76（0.992）** | 优先关注 · 上升最快 No.1 |
| T2 渔政执法与渔船安全监管 | 13.15 | 16.86 | 13.28 | 18.12 | 19.13 | 23.21 | +1.77（0.756） | **+2.55（0.891）** | 持续关注 · 上升 No.2 |
| T4 乡村产业融合与品牌培育 | 37.09 | 27.56 | 37.66 | 28.46 | 26.21 | 26.05 | −1.96（0.459） | −1.20（0.799） | 存量关注 · 规模最大但回落 |
| T5 新型经营主体与农业社会化服务 | 17.23 | 23.37 | 23.24 | 19.70 | 16.20 | 15.88 | −0.91（0.250） | −1.91（0.813） | 审慎观察 · 高位回落 |
| T1 渔业发展与生物安全防控 | 15.29 | 11.10 | 15.88 | 19.54 | 16.85 | 3.16 | −1.14（0.134） | −8.19（0.870） | 审慎观察 · 波动收缩 |

- **两种口径前二一致：T3 > T2**，且只有这两个主题近期与全区间斜率均为正，其余三个两种斜率均为负，结论稳健。
- T3 自 2022 年低点 9.94% 连续三年升至 2025 年 31.70%，近期净增 17.53 个百分点、近期 R²=0.992，是当前最明确的热点；其全区间 R² 仅 0.310，说明升温集中在近三年。
- T2 从 13.15% 升至 23.21%，五年净增 10.06 个百分点；全期 R²=0.756、近期 R²=0.891，上升最平稳。
- T4 总体平均概率 30.58% 仍是最大存量议题，但处于回落通道，不能称为上升风口。
- 年度平均概率反映采集文本的主题分布，受年度样本量（2025 年 45 篇）与文本结构影响，**不等同于财政投入、执行力度或真实社会影响**，也不能作因果推断。

> 旧版此处的 T2“先升后降仍排第二”现象，本质是旧模型快照与全区间斜率的低基数效应叠加；重训 + 近期动能口径修正后已消除。完整推导见 [报告 4.5 节](reports/report.md) 与 [交付说明](reports/day2_day3_delivery_notes.md)。

---

## 创业机会研判（解释性，非投资建议）

按“先列近期上升主题（动能降序），其余按 2025 年水平降序”得到关注顺序：**T3 → T2 → T4 → T5 → T1**。每条机会均绑定 2 份真实政策（`doc_id` 自动读取文号、发布日期、官网链接；引文忽略空白后做正文连续子串校验，10/10 通过）。概要如下：

| 顺序 | 主题 | 研判 | 潜在创业方向（基于条款的推断） | 政策依据示例 |
| ---: | --- | --- | --- | --- |
| 01 | T3 兽药农药监管与畜禽质量安全 | 优先关注 · 加速升温 | ① 兽药 GMP 合规咨询与质量控制服务；② 动物检疫数字化与畜禽产品质量安全服务 | 农办牧〔2021〕35号《关于进一步做好新版兽药GMP实施工作的通知》；农办牧〔2024〕14号动物检疫监督专项行动通知 |
| 02 | T2 渔政执法与渔船安全监管 | 持续关注 · 稳步升温 | ① 智慧渔政与渔船动态监管技术服务；② 渔船安全合规与第三方隐患排查服务 | 农渔发〔2024〕7号“中国渔政亮剑2024”方案；2025年加强10人以上海洋渔船安全监管通知 |
| 03 | T4 乡村产业融合与品牌培育 | 存量关注 · 规模最大但回落 | ① 农业品牌培育与数字营销服务；② 乡村农文旅融合与休闲农业运营服务 | 农办市〔2022〕8号《农业品牌精品培育计划（2022—2025年）》；农产发〔2021〕7号拓展农业多种功能指导意见 |
| 04 | T5 新型经营主体与农业社会化服务 | 审慎观察 · 温和回落 | ① 新型经营主体辅导与规范化代运营服务；② 产地仓储保鲜冷链设施建设与运营服务 | 农办经〔2022〕4号《新型农业经营主体辅导员工作规程》；农办市〔2020〕8号加强农产品仓储保鲜冷链设施建设通知 |
| 05 | T1 渔业发展与生物安全防控 | 审慎观察 · 近期收缩 | ① 深远海养殖装备与智慧渔业技术服务；② 水产绿色健康养殖与尾水治理服务 | 农渔发〔2023〕14号关于加快推进深远海养殖发展的意见；农办渔〔2020〕8号水产绿色健康养殖“五大行动”通知 |

> 以上方向是**基于政策文本的推断性研判**，不是政策原文承诺，也不构成投资建议；热度回落不等于政策缺位。完整关键词、趋势、政策引文与方向说明见 [app/content.py](app/content.py) 与页面模块五。

---

## 目录结构

```text
agri-policy-analysis/
├── README.md  requirements.txt
├── app/
│   ├── app.py                      # Flask 路由：/、/api/summary、/healthz、本地 vendor
│   ├── content.py                  # 模块五五条赛道的研判、方向、政策依据与引文校验
│   ├── templates/index.html        # 研究叙事式单页模板
│   ├── static/css/dashboard.css    # 学术报告风格样式（扁平、无阴影/渐变/插画）
│   ├── static/js/dashboard.js      # 导航高亮、滚动进度、出现动画、移动端菜单
│   └── assets/vendor/              # ECharts 5.5.1、echarts-wordcloud 2.1.0 与说明
├── analysis/
│   ├── tokenizer.py word_frequency.py tfidf.py lda_model.py model_evaluation.py
│   ├── rebuild_current_results.py  # 按当前分词快照一键重训/重写 LDA 结果
│   └── topic_evolution.py          # 主题热度演变分析程序：生成年度强度/主导占比/长表/逐篇主导主题四表
├── experiments/
│   ├── lda_experiments.csv         # 已重训：K=5–10 指标
│   └── lda_stability_check.csv     # 新增：K=5/8 四种子稳健性检查（保留 4 位小数）
├── data/
│   ├── raw/policies.csv            # 原始数据，未改动
│   ├── processed/                  # cleaned/tokenized，未改动
│   ├── models/                     # 已与当前分词重训同步的最终 K=5 模型缓存（lda_final.model*）
│   └── results/
│       ├── word_frequency.csv、yearly_word_frequency.csv、tfidf_keywords.csv、doc_tfidf_keywords.csv  # 已重算
│       ├── lda_topics.json、doc_topic_distribution.csv   # 已按当前分词重训
│       ├── yearly_topic_strength.csv     # 年度主题强度表（每年5主题平均概率，0–1）
│       ├── yearly_topic_share.csv        # 年度主导主题占比表（每年各主题主导文档占比）
│       ├── topic_evolution.csv           # 主题演变长表：year/topic/avg_strength/doc_count/doc_share
│       ├── doc_dominant_topic.csv        # 每篇文档主导主题及对应概率（295行）
│       ├── yearly_evolution.csv          # 年度平均主题概率（%，展示层兼容派生）
│       └── topic_evolution_summary.csv   # 全期/近期斜率、R²、净变化、峰谷等
├── visualization/
│   ├── config.py                   # 统一字体、低饱和色板、五个主题元数据
│   ├── charts.py                   # 19 个 pyecharts 图表（含主导占比热力图与 DataZoom 时间轴）
│   ├── data_loader.py              # 只读数据服务、近期动能口径、派生 CSV
│   ├── generate_charts.py          # 导出离线独立图表 HTML
│   └── figures/html/               # 19 个独立交互图表
└── reports/
    ├── report.md                   # 课程设计报告阶段稿（已同步新结果与口径）
    ├── day2_day3_delivery_notes.md # 本轮修改与交接说明
    └── figures/                    # 最终截图 01–10
```

> 说明：`data/results/lda_model.gensim*`、`corpus.mm*`、`dictionary.gensim` 与 `data/models/lda_final.model*`（同一次重训副本，已验证可加载：5 主题、8,290 词）均为本次重训生成的模型缓存；页面只读取 JSON/CSV，不依赖这些二进制文件。

---

## 验证记录（2026-12-28 第五天交互完善后）

**数据一致性（重生成四表后重新审计）：**

- raw / cleaned / tokenized 均 295 行、id 一一对应；全局词频 Top30、年度词频 120 行与当前分词重算一致；TF-IDF Top30 词表顺序一致、权重误差 ~9×10⁻¹⁷。
- 当前 [doc_topic_distribution.csv](data/results/doc_topic_distribution.csv) 295 行、id/年份对应，每行五主题概率和误差 ≤2×10⁻⁶；[yearly_evolution.csv](data/results/yearly_evolution.csv) 与复算最大差 4.67×10⁻⁵ pp（仅舍入）；`topic_evolution_summary.csv` 全期/近期斜率逐项复算一致。
- 用 [analysis/topic_evolution.py](analysis/topic_evolution.py) 根据当前最终 K=5 分布重生成四表后：
  - 年度强度 vs 当前均值最大绝对差 **4.67×10⁻⁷**；年度主导占比 vs 当前逐篇 argmax 分组最大绝对差 **4.44×10⁻⁷**；
  - 长表 30 行，与年度强度/占比表逐项完全一致；每年强度、占比之和为 100%（舍入内）；主导文档数每年合计 **50/50/50/50/50/45**；
  - `doc_dominant_topic.csv` 295 行，与当前 `doc_topic_distribution.csv` 逐篇 argmax **0 篇不一致**，主导概率最大差 **0.0**。
- `app/content.py`：五主题 × 两依据 = 10 条引文全部在对应政策正文中逐字校验通过；每条创业方向均绑定到其对应政策依据，证据定位只在当前收录原文内高亮命中片段。

**页面与交互：**

- `python -m visualization.data_loader` 正常：KPI 295 篇 / 2020—2025 / 5 主题；K=5 Coherence 0.523074、Perplexity 174.14；近期上升主题 `['Topic 3','Topic 2']`。
- 页面 20 段内联脚本（1 段文档初始化 + 19 段图表）与 [dashboard.js](app/static/js/dashboard.js) 全部通过 Node `--check`；19 个 ECharts 实例 / 19 个 canvas 均创建，浏览器控制台 0 异常。
- **主题点击切换**：点击 T1/T5 等按钮后仅对应面板可见，关键词图 canvas 宽 >0，年度切片随主题更新；支持方向键、Home、End 键盘切换。
- **年份筛选**：点击 2024 后年度柱状图高亮该年、直方图重算为 2024 年 50 篇分布（均值/中位数/极值同步）、主题年度切片显示当年强度与主导占比、热力图仅高亮所选年份、折线 DataZoom 联动到该邻近年份，下载链接与政策检索添加 year 参数；恢复全部年份后图表还原。
- **年度演变图**：热力图可在“平均主题强度 / 主导文档占比”间切换，均正常绘制；折线图含 slider + inside 两个 DataZoom，时间轴可见，拖动/年度联动均生效。
- **证据关联**：点击 T3 证据“查看原文证据”打开对话框，标题、主导主题/概率、文号、日期、官网链接完整；原文中对应条款被高亮且自动滚动至可见区域（长文 id=180 定位滚动 249px 验证通过）。
- **政策原文检索**：空查询显示就绪提示；`兽药` + 2021 年命中 9 篇、标题/摘要关键词高亮；`深远海养殖` 命中 13 篇；不存在词返回 0 与调整提示；点击标题/查看原文打开对话框；证据卡“在原文检索中查找”会重置为全部年份并检索到对应政策。
- **图表数据下载**：12 个下载入口对应 CSV 接口，年度/长度/主题关键词/热度/占比/趋势等返回 200，带 BOM 与附件名，筛选后的年份/主题参数生效。
- 移动端 390×844：页面 `scrollWidth=390` 无横向溢出、控制台 0 异常；主题标签可横向滑动并自动居中当前主题，关键词图、证据卡、检索与全屏高亮对话框均可用。
- 报告截图在 [reports/figures/](reports/figures/) 由最终页面实际捕获；独立导出的 19 个 HTML 位于 `visualization/figures/html/`。
