"""主题热度演变分析程序（按当前最终 K=5 模型的文档-主题分布生成四张结果表）。

输入：data/results/doc_topic_distribution.csv（成员B最终模型对全部文档的推断概率）
输出（均写入 data/results/）：
  1. yearly_topic_strength.csv  年度主题强度表：每年 5 个主题的平均概率（0–1）
  2. yearly_topic_share.csv     年度主导主题占比表：每年各主题主导文档占比（0–1）
  3. topic_evolution.csv        主题演变长表：year, topic, avg_strength, doc_count, doc_share
  4. doc_dominant_topic.csv     每篇文档的主导主题及对应概率（argmax 与最大值）

口径：
  * 强度 = 某年全部文档在该主题上概率的算术平均；
  * 主导主题 = 每篇文档在 5 个主题中概率最大者；
  * 占比 = 某年主导主题为 k 的文档数 / 该年文档总数；doc_share 与占比表同口径；
  * 所有输出由同一份当前 doc_topic_distribution.csv 派生，不读取旧缓存。

运行：python analysis/topic_evolution.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = ROOT / "data" / "results" / "doc_topic_distribution.csv"
OUT_DIR = ROOT / "data" / "results"
TOPIC_COLS = [f"Topic {i}" for i in range(1, 6)]
ROUND = 6


def build_tables(distribution: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """由文档-主题概率分布派生四张一致的主题演变表。"""
    df = distribution.copy()
    missing = [c for c in ["id", "title", "year", *TOPIC_COLS] if c not in df.columns]
    if missing:
        raise ValueError(f"doc_topic_distribution.csv 缺少列：{missing}")
    if df["id"].duplicated().any():
        raise ValueError("文档 id 存在重复")
    probs = df[TOPIC_COLS].to_numpy(dtype=float)
    if (probs < -1e-12).any() or (probs > 1 + 1e-12).any():
        raise ValueError("主题概率超出 [0,1] 范围")
    sum_err = float(np.abs(probs.sum(axis=1) - 1.0).max())
    if sum_err > 1e-4:
        raise ValueError(f"文档主题概率和明显偏离 1：max error={sum_err}")

    df["year"] = df["year"].astype(int)
    df["dominant_idx"] = probs.argmax(axis=1)
    df["dominant_topic"] = df["dominant_idx"].map(lambda i: TOPIC_COLS[int(i)])
    df["dominant_prob"] = probs.max(axis=1)

    # 1) 年度主题强度表（宽表，0–1）
    strength = df.groupby("year", sort=True)[TOPIC_COLS].mean().round(ROUND).reset_index()

    # 2) 年度主导主题占比表（宽表，0–1）
    share_rows = []
    long_rows = []
    for year, g in df.groupby("year", sort=True):
        n = len(g)
        counts = g["dominant_topic"].value_counts()
        share_row = {"year": int(year)}
        for col in TOPIC_COLS:
            count = int(counts.get(col, 0))
            doc_share = round(count / n, ROUND) if n else 0.0
            avg_strength = float(g[col].mean())
            share_row[col] = doc_share
            long_rows.append(
                {
                    "year": int(year),
                    "topic": col,
                    "avg_strength": round(avg_strength, ROUND),
                    "doc_count": count,
                    "doc_share": doc_share,
                }
            )
        share_rows.append(share_row)
    share = pd.DataFrame(share_rows, columns=["year", *TOPIC_COLS])

    # 3) 主题演变长表（按年份、主题编号自然排序）
    long_df = pd.DataFrame(long_rows, columns=["year", "topic", "avg_strength", "doc_count", "doc_share"])
    long_df["_order"] = long_df["topic"].str.extract(r"(\d+)").astype(int)
    long_df = long_df.sort_values(["year", "_order"]).drop(columns="_order").reset_index(drop=True)

    # 4) 每篇文档主导主题及概率（按 id 排序，保持原始标题/年份）
    doc_dom = (
        df[["id", "title", "year", "dominant_topic", "dominant_prob"]]
        .assign(dominant_prob=lambda x: x["dominant_prob"].round(ROUND))
        .sort_values("id")
        .reset_index(drop=True)
    )
    return {"yearly_topic_strength": strength, "yearly_topic_share": share, "topic_evolution": long_df, "doc_dominant_topic": doc_dom}


def main() -> None:
    if not INPUT_PATH.exists():
        raise SystemExit(f"缺少输入：{INPUT_PATH}")
    df = pd.read_csv(INPUT_PATH, encoding="utf-8")
    tables = build_tables(df)
    for name, frame in tables.items():
        path = OUT_DIR / f"{name}.csv"
        frame.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
        print(f"[topic_evolution] {name}: {len(frame)} rows -> {path}")
    # 控制台摘要，便于核对
    strength = tables["yearly_topic_strength"].set_index("year")
    print("年度主题强度（%，行列四舍五入显示）：")
    print((strength * 100).round(2).to_string())
    print("每年主导文档数合计：", tables["topic_evolution"].groupby("year")["doc_count"].sum().to_dict())


if __name__ == "__main__":
    main()
