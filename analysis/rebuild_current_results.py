"""按当前分词快照重训 LDA 候选实验与最终 K=5 模型（组员3数据口径复核脚本）。

背景：仓库原提交的 LDA 结果来自较早分词快照；本脚本沿用 analysis/lda_model.py 的
构词典、训练、主题词提取与文档推断函数，以及同一随机种子/迭代参数，在当前
data/processed/tokenized_policies.csv 上重新生成：
  * experiments/lda_experiments.csv          （候选 K=5–10 的 c_v 与 log_perplexity）
  * data/results/lda_topics.json             （最终 K=5，每主题 Top15 关键词）
  * data/results/doc_topic_distribution.csv  （最终模型对 295 篇文档的推断概率）
  * data/results/lda_model.gensim* / dictionary.gensim / corpus.mm（可选模型缓存）

运行（Windows 需主模块保护，CoherenceModel 显式 processes=1）：
    python analysis/rebuild_current_results.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy.linalg  # noqa: E402

# 兼容 SciPy >= 1.13 移除 scipy.linalg.triu 后 Gensim 4.3 的导入问题
if not hasattr(scipy.linalg, "triu"):
    scipy.linalg.triu = np.triu

from gensim import corpora  # noqa: E402
from gensim.models import CoherenceModel  # noqa: E402

from analysis.lda_model import (  # noqa: E402
    CORPUS_PATH, DICT_PATH, DOC_TOPIC_PATH, INPUT_DATA_PATH, MODEL_PATH, PASSES,
    RANDOM_SEED, TOPIC_RESULT_PATH, build_dict_and_corpus, extract_topic_keywords,
    get_document_topics, train_lda,
)


def main() -> None:
    df = pd.read_csv(INPUT_DATA_PATH, encoding="utf-8")
    dictionary, corpus, token_lists = build_dict_and_corpus(df["tokens"])
    print(f"docs={len(df)} dict={len(dictionary)} tokens={sum(len(x) for x in token_lists)}", flush=True)

    rows = []
    for k in range(5, 11):
        model = train_lda(dictionary, corpus, num_topics=k, passes=PASSES, seed=RANDOM_SEED)
        coherence = CoherenceModel(model=model, texts=token_lists, dictionary=dictionary, coherence="c_v", processes=1)
        rows.append(
            {
                "num_topics": k,
                "perplexity_log": round(float(model.log_perplexity(corpus)), 6),
                "coherence_score": round(float(coherence.get_coherence()), 6),
            }
        )
        print(rows[-1], flush=True)
    exp_path = ROOT / "experiments" / "lda_experiments.csv"
    exp_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(exp_path, index=False, encoding="utf-8", lineterminator="\n")
    print(f"saved {exp_path}")

    final = train_lda(dictionary, corpus, num_topics=5, passes=PASSES, seed=RANDOM_SEED)
    topics = extract_topic_keywords(final)
    doc_topic_df = get_document_topics(final, corpus)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    dictionary.save(str(DICT_PATH))
    corpora.MmCorpus.serialize(str(CORPUS_PATH), corpus)
    final.save(str(MODEL_PATH))
    with open(TOPIC_RESULT_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)
        f.write("\n")
    out = pd.concat([df[["id", "title", "year"]].reset_index(drop=True), doc_topic_df.reset_index(drop=True)], axis=1)
    out.to_csv(DOC_TOPIC_PATH, index=False, encoding="utf-8", lineterminator="\n")
    print(f"saved final K=5 model and topics -> {TOPIC_RESULT_PATH.name}, {DOC_TOPIC_PATH.name}")


if __name__ == "__main__":
    main()
