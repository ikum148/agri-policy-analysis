# 中文分词模块
import jieba
import pandas as pd
from pathlib import Path

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
USER_DICT_PATH = BASE_DIR / 'preprocessing' / 'user_dict.txt'
STOPWORDS_PATH = BASE_DIR / 'preprocessing' / 'stopwords.txt'
INPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'cleaned_policies.csv'
OUTPUT_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'tokenized_policies.csv'


def load_stopwords(stopwords_path=STOPWORDS_PATH):
    '''加载停用词表'''
    stopwords = set()
    with open(stopwords_path, 'r', encoding='utf-8') as f:
        for line in f:
            word = line.strip()
            if word:
                stopwords.add(word)
    return stopwords


def init_jieba(user_dict_path=USER_DICT_PATH):
    '''初始化jieba，加载自定义词典'''
    jieba.load_userdict(str(user_dict_path))


def tokenize_single_text(text, stopwords):
    '''对单条文本分词，去除停用词和空白字符'''
    words = jieba.lcut(text.strip())
    filtered_words = [
        word for word in words
        if word and word not in stopwords and not word.isspace()
    ]
    return filtered_words


def tokenize_dataframe(df, text_col='content', stopwords=None):
    '''对整个DataFrame的文本列分词，新增分词结果列'''
    if stopwords is None:
        stopwords = load_stopwords()
    init_jieba()
    df = df.copy()
    df['tokens'] = df[text_col].apply(lambda x: ' '.join(tokenize_single_text(str(x), stopwords)))
    return df


def main():
    '''主流程：读取清洗后数据 -> 分词 -> 保存结果'''
    if not INPUT_DATA_PATH.exists():
        print(f'待分词文件不存在: {INPUT_DATA_PATH}，等待成员A输出清洗后数据')
        return
    df = pd.read_csv(INPUT_DATA_PATH, encoding='utf-8')
    result_df = tokenize_dataframe(df)
    result_df.to_csv(OUTPUT_DATA_PATH, index=False, encoding='utf-8')
    print(f'分词完成，结果已保存至: {OUTPUT_DATA_PATH}')


if __name__ == '__main__':
    main()

