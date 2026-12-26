# LDA模型评价与主题数对比实验模块
import pandas as pd
from gensim.models import CoherenceModel
from pathlib import Path
from analysis.lda_model import build_dict_and_corpus, train_lda, RANDOM_SEED

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'tokenized_policies.csv'
EXPERIMENT_RESULT_PATH = BASE_DIR / 'experiments' / 'lda_experiments.csv'

# 候选主题数
CANDIDATE_TOPIC_NUMS = [5, 6, 7, 8, 9, 10]


def evaluate_single_topic_num(num_topics, dictionary, corpus, token_lists):
    '''训练单个主题数模型并计算评价指标'''
    model = train_lda(dictionary, corpus, num_topics=num_topics, seed=RANDOM_SEED)
    # 困惑度，越低越好
    perplexity = model.log_perplexity(corpus)
    # 一致性得分，越高越好
    coherence_model = CoherenceModel(
        model=model,
        texts=token_lists,
        dictionary=dictionary,
        coherence='c_v'
    )
    coherence_score = coherence_model.get_coherence()
    return {
        'num_topics': num_topics,
        'perplexity_log': round(perplexity, 6),
        'coherence_score': round(coherence_score, 6)
    }


def run_all_experiments():
    '''遍历所有候选主题数，批量完成对比实验'''
    if not INPUT_DATA_PATH.exists():
        print(f'分词数据不存在: {INPUT_DATA_PATH}，等待预处理完成')
        return None
    df = pd.read_csv(INPUT_DATA_PATH, encoding='utf-8')
    dictionary, corpus, token_lists = build_dict_and_corpus(df['tokens'])
    results = []
    for num in CANDIDATE_TOPIC_NUMS:
        print(f'正在训练主题数={num}的模型...')
        result = evaluate_single_topic_num(num, dictionary, corpus, token_lists)
        results.append(result)
    result_df = pd.DataFrame(results)
    EXPERIMENT_RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(EXPERIMENT_RESULT_PATH, index=False, encoding='utf-8')
    print(f'全部对比实验完成，结果已保存至: {EXPERIMENT_RESULT_PATH}')
    return result_df


def main():
    run_all_experiments()


if __name__ == '__main__':
    main()
