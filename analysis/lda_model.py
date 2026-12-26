# LDA主题模型模块
import pandas as pd
import json
from gensim import corpora, models
from pathlib import Path

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'tokenized_policies.csv'
DICT_PATH = BASE_DIR / 'data' / 'results' / 'dictionary.gensim'
CORPUS_PATH = BASE_DIR / 'data' / 'results' / 'corpus.mm'
MODEL_PATH = BASE_DIR / 'data' / 'results' / 'lda_model.gensim'
TOPIC_RESULT_PATH = BASE_DIR / 'data' / 'results' / 'lda_topics.json'
DOC_TOPIC_PATH = BASE_DIR / 'data' / 'results' / 'doc_topic_distribution.csv'

# 固定随机种子，保证结果可复现
RANDOM_SEED = 42
DEFAULT_TOPIC_NUM = 5
PASSES = 10
TOP_WORDS_PER_TOPIC = 15


def build_dict_and_corpus(token_series):
    '''从分词结果构建词典和语料库'''
    token_lists = [str(tokens).split() for tokens in token_series]
    dictionary = corpora.Dictionary(token_lists)
    # 过滤极端词频，减少噪声
    dictionary.filter_extremes(no_below=3, no_above=0.8, keep_n=10000)
    corpus = [dictionary.doc2bow(doc) for doc in token_lists]
    return dictionary, corpus, token_lists


def train_lda(dictionary, corpus, num_topics=DEFAULT_TOPIC_NUM, passes=PASSES, seed=RANDOM_SEED):
    '''训练LDA模型'''
    lda_model = models.LdaModel(
        corpus=corpus,
        id2word=dictionary,
        num_topics=num_topics,
        random_state=seed,
        passes=passes,
        alpha='auto',
        eta='auto'
    )
    return lda_model


def extract_topic_keywords(lda_model, top_n=TOP_WORDS_PER_TOPIC):
    '''提取每个主题的关键词和权重'''
    topics = []
    for topic_id in range(lda_model.num_topics):
        topic_terms = lda_model.show_topic(topic_id, topn=top_n)
        topics.append({
            'topic_id': f'Topic {topic_id + 1}',
            'keywords': [{'word': word, 'weight': round(float(weight), 6)} for word, weight in topic_terms]
        })
    return topics


def get_document_topics(lda_model, corpus):
    '''获取每篇文档的主题概率分布'''
    doc_topic_dist = []
    for doc_bow in corpus:
        topic_probs = lda_model.get_document_topics(doc_bow, minimum_probability=0)
        prob_dict = {f'Topic {tid + 1}': round(float(prob), 6) for tid, prob in topic_probs}
        doc_topic_dist.append(prob_dict)
    return pd.DataFrame(doc_topic_dist)


def main():
    '''主流程：读取数据 -> 构建语料 -> 训练模型 -> 保存结果'''
    if not INPUT_DATA_PATH.exists():
        print(f'分词数据不存在: {INPUT_DATA_PATH}，等待预处理完成')
        return
    df = pd.read_csv(INPUT_DATA_PATH, encoding='utf-8')
    dictionary, corpus, _ = build_dict_and_corpus(df['tokens'])
    lda_model = train_lda(dictionary, corpus)
    topics = extract_topic_keywords(lda_model)
    doc_topic_df = get_document_topics(lda_model, corpus)

    # 保存词典、语料、模型和主题结果
    dictionary.save(str(DICT_PATH))
    corpora.MmCorpus.serialize(str(CORPUS_PATH), corpus)
    lda_model.save(str(MODEL_PATH))
    with open(TOPIC_RESULT_PATH, 'w', encoding='utf-8') as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)

    # 保存文档-主题概率分布，保留编号、标题和年份，便于后续年度分析
    doc_topic_out = pd.concat(
        [df[['id', 'title', 'year']].reset_index(drop=True),
         doc_topic_df.reset_index(drop=True)],
        axis=1
    )
    doc_topic_out.to_csv(DOC_TOPIC_PATH, index=False, encoding='utf-8')

    print(f'LDA模型训练完成，结果已保存至: {TOPIC_RESULT_PATH}')
    print(f'文档主题分布已保存至: {DOC_TOPIC_PATH}')


if __name__ == '__main__':
    main()
