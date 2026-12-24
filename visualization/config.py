import matplotlib.pyplot as plt
import seaborn as sns

# 中文字体设置
plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei"
]

plt.rcParams["axes.unicode_minus"] = False

# 统一图表风格
sns.set_theme(
    style="whitegrid",
    font="Microsoft YaHei"
)

# 图表尺寸
FIG_SIZE = (10, 6)

# 图片保存路径
FIGURE_PATH = "visualization/figures/"


def save_figure(name):
    """保存图表"""
    plt.tight_layout()
    plt.savefig(
        FIGURE_PATH + name,
        dpi=300,
        bbox_inches="tight"
    )
    plt.close()