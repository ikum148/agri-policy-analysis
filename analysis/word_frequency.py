# 高频词统计模块
import pandas as pd
from collections import Counter
from pathlib import Path

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'tokenized_policies.csv'
GLOBAL_RESULT_PATH = BASE_DIR / 'data' / 'results' / 'word_frequency.csv'
YEARLY_RESULT_PATH = BASE_DIR / 'data' / 'results' / 'yearly_word_frequency.csv'

TOP_N_GLOBAL = 30
TOP_N_YEARLY = 20


def count_words(token_series):
    '''输入分词后的空格分隔字符串序列，返回词频Counter'''
    all_words = []
    for token_str in token_series:
        words = str(token_str).split()
        all_words.extend(words)
    return Counter(all_words)


def get_global_top_words(df, top_n=TOP_N_GLOBAL):
    '''统计全局高频词'''
    counter = count_words(df['tokens'])
    result = pd.DataFrame(counter.most_common(top_n), columns=['word', 'count'])
    return result


def get_yearly_top_words(df, top_n=TOP_N_YEARLY):
    '''分年度统计高频词'''
    yearly_results = []
    for year, group in df.groupby('year'):
        counter = count_words(group['tokens'])
        top_words = counter.most_common(top_n)
        for rank, (word, count) in enumerate(top_words, 1):
            yearly_results.append({
                'year': year,
                'rank': rank,
                'word': word,
                'count': count
            })
    return pd.DataFrame(yearly_results)


def main():
    '''主流程：读取分词数据 -> 统计词频 -> 保存结果'''
    if not INPUT_DATA_PATH.exists():
        print(f'分词数据不存在: {INPUT_DATA_PATH}，等待预处理完成')
        return
    df = pd.read_csv(INPUT_DATA_PATH, encoding='utf-8')
    global_df = get_global_top_words(df)
    yearly_df = get_yearly_top_words(df)
    GLOBAL_RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    global_df.to_csv(GLOBAL_RESULT_PATH, index=False, encoding='utf-8')
    yearly_df.to_csv(YEARLY_RESULT_PATH, index=False, encoding='utf-8')
    print(f'全局词频已保存至: {GLOBAL_RESULT_PATH}')
    print(f'分年度词频已保存至: {YEARLY_RESULT_PATH}')


if __name__ == '__main__':
    main()
