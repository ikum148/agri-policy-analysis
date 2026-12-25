# TF-IDF关键词提取模块
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from pathlib import Path

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'tokenized_policies.csv'
GLOBAL_RESULT_PATH = BASE_DIR / 'data' / 'results' / 'tfidf_keywords.csv'
DOC_RESULT_PATH = BASE_DIR / 'data' / 'results' / 'doc_tfidf_keywords.csv'

TOP_N_GLOBAL = 30
TOP_N_PER_DOC = 10


def build_tfidf_matrix(token_series):
    '''构建TF-IDF矩阵，返回vectorizer和矩阵'''
    vectorizer = TfidfVectorizer(
        tokenizer=lambda x: x.split(),
        token_pattern=None,
        max_features=5000
    )
    tfidf_matrix = vectorizer.fit_transform(token_series)
    return vectorizer, tfidf_matrix


def get_global_tfidf_keywords(vectorizer, tfidf_matrix, top_n=TOP_N_GLOBAL):
    '''计算全局平均TF-IDF，得到全局关键词排名'''
    avg_scores = tfidf_matrix.mean(axis=0).A1
    words = vectorizer.get_feature_names_out()
    result = pd.DataFrame({
        'word': words,
        'avg_tfidf': avg_scores
    }).sort_values('avg_tfidf', ascending=False).head(top_n).reset_index(drop=True)
    result.index = result.index + 1
    result = result.reset_index(names='rank')
    return result


def get_doc_keywords(df, vectorizer, tfidf_matrix, top_n=TOP_N_PER_DOC):
    '''提取每篇文档的Top N TF-IDF关键词'''
    words = vectorizer.get_feature_names_out()
    doc_results = []
    for doc_id in range(tfidf_matrix.shape[0]):
        row = tfidf_matrix[doc_id].toarray()[0]
        top_indices = row.argsort()[::-1][:top_n]
        for rank, idx in enumerate(top_indices, 1):
            if row[idx] > 0:
                doc_results.append({
                    'doc_id': df.iloc[doc_id].get('id', doc_id),
                    'title': df.iloc[doc_id].get('title', ''),
                    'rank': rank,
                    'word': words[idx],
                    'tfidf_score': row[idx]
                })
    return pd.DataFrame(doc_results)


def main():
    '''主流程：读取分词数据 -> 计算TF-IDF -> 保存结果'''
    if not INPUT_DATA_PATH.exists():
        print(f'分词数据不存在: {INPUT_DATA_PATH}，等待预处理完成')
        return
    df = pd.read_csv(INPUT_DATA_PATH, encoding='utf-8')
    vectorizer, tfidf_matrix = build_tfidf_matrix(df['tokens'])
    global_df = get_global_tfidf_keywords(vectorizer, tfidf_matrix)
    doc_df = get_doc_keywords(df, vectorizer, tfidf_matrix)
    GLOBAL_RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    global_df.to_csv(GLOBAL_RESULT_PATH, index=False, encoding='utf-8')
    doc_df.to_csv(DOC_RESULT_PATH, index=False, encoding='utf-8')
    print(f'全局TF-IDF关键词已保存至: {GLOBAL_RESULT_PATH}')
    print(f'单篇文档关键词已保存至: {DOC_RESULT_PATH}')


if __name__ == '__main__':
    main()
