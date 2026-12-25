import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
from plotly.subplots import make_subplots

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


class DataAnalyzer:
    """視覺化分析類別：靜態 1×2 統計圖 + 互動 1×2 圖表"""

    COLORS = {"動畫瘋": "#22C55E", "Netflix": "#E50914"}

    def __init__(self, data_path=None):
        self.data_path = data_path or os.path.join(BASE_DIR, "data", "anime_combined.csv")
        sns.set_theme(style="whitegrid")
        plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "PingFang TC", "Noto Sans CJK TC", "SimHei"]
        plt.rcParams["axes.unicode_minus"] = False

    def load_data(self, df=None):
        """讀取資料（可直接傳入 DataFrame，或從 CSV 讀取）"""
        if df is None:
            if not os.path.exists(self.data_path):
                raise FileNotFoundError(
                    f"找不到資料檔：{self.data_path}\n請先執行 processor.py 產生 anime_combined.csv。"
                )
            df = pd.read_csv(self.data_path, encoding="utf-8-sig")
            print(f"讀取資料成功：{self.data_path}（共 {len(df)} 筆）")

        df = df.copy()
        df["release_year"] = pd.to_numeric(df["release_year"], errors="coerce")
        if "views" in df.columns:
            df["views"] = pd.to_numeric(df["views"], errors="coerce")
        return df.dropna(subset=["platform", "release_year"])

    def prepare_data(self, df):
        """整理圖表需要的統計表"""
        # 1. 各年份平台作品數
        year_df = df.groupby(["release_year", "platform"])["title"].count().unstack(fill_value=0)
        year_df.index = year_df.index.astype(int)
        year_df = year_df[[p for p in self.COLORS if p in year_df.columns]]

        # 2. 各平台 TV / Movie 分布
        type_df = df.groupby(["content_type", "platform"])["title"].count().reset_index(name="作品數")

        # 3. 動畫瘋觀看數前 10 名
        if "views" in df.columns:
            ani = df[df["platform"] == "動畫瘋"].dropna(subset=["views"]).copy()
        else:
            ani = pd.DataFrame()

        if not ani.empty:
            top10 = ani.nlargest(10, "views")[["title", "views", "release_year"]].sort_values("views")
            top10["views_wan"] = top10["views"] / 10000
            top10["short_title"] = top10["title"].astype(str).apply(
                lambda t: t[:12] + "…" if len(t) > 12 else t
            )
            dup = top10["short_title"].duplicated(keep=False)
            top10.loc[dup, "short_title"] = (
                top10.loc[dup, "short_title"] + " (" + top10.loc[dup, "release_year"].astype(int).astype(str) + ")"
            )
        else:
            top10 = pd.DataFrame(columns=["title", "views", "release_year", "views_wan", "short_title"])

        return year_df, type_df, top10

    def plot_static_dashboard(self, year_df, type_df):
        """1. 靜態統計圖（1×2：年度數量 + 類型分布）"""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))

        # 左圖：年度作品數（Matplotlib 並排長條圖）
        x = np.arange(len(year_df.index))
        w = 0.36
        for i, p in enumerate(year_df.columns):
            offset = (i - (len(year_df.columns) - 1) / 2) * w
            bars = ax1.bar(x + offset, year_df[p].values, width=w, color=self.COLORS[p], label=p)
            ax1.bar_label(bars, fmt="%.0f", padding=3, fontsize=10)
        ax1.set_title("① 2017–2021 年各平台作品數量", fontsize=13, fontweight="bold", pad=10)
        ax1.set_xticks(x)
        ax1.set_xticklabels(year_df.index)
        ax1.set_xlabel("發行年份", fontsize=11)
        ax1.set_ylabel("作品數（部）", fontsize=11)
        ax1.margins(y=0.16)
        ax1.legend(title="平台")

        # 右圖：TV / Movie 分布（Seaborn 分組長條圖）
        sns.barplot(
            data=type_df, x="content_type", y="作品數", hue="platform",
            order=["TV", "Movie"], hue_order=list(self.COLORS.keys()),
            palette=self.COLORS, ax=ax2,
        )
        for c in ax2.containers:
            ax2.bar_label(c, fmt="%.0f", padding=3, fontsize=10)
        ax2.set_title("② 各平台 TV／Movie 類型分布", fontsize=13, fontweight="bold", pad=10)
        ax2.set_xlabel("作品類型", fontsize=11)
        ax2.set_ylabel("作品數（部）", fontsize=11)
        ax2.margins(y=0.16)
        ax2.legend(title="平台")

        fig.suptitle("動畫瘋 vs. Netflix 日本動畫統計分析（2017–2021）", fontsize=15, fontweight="bold")
        plt.tight_layout()
        plt.show()

    def plot_interactive_dashboard(self, year_df, top10):
        """2. 互動圖表（Plotly 1×2：年度數量 + 動畫瘋觀看數前 10 名）"""
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("① 2017–2021 年各平台作品數量", "② 動畫瘋觀看數前 10 名作品"),
            horizontal_spacing=0.18,
        )

        # 左圖：年度作品數
        for p, color in self.COLORS.items():
            if p in year_df.columns:
                vals = year_df[p]
                fig.add_trace(go.Bar(
                    x=year_df.index, y=vals, name=p, marker_color=color,
                    text=vals, textposition="outside",
                    hovertext=[f"{yr} 年｜{p}：{int(v)} 部" for yr, v in zip(year_df.index, vals)],
                    hoverinfo="text",
                ), row=1, col=1)

        # 右圖：動畫瘋觀看數前 10 名
        if not top10.empty:
            hover_top = [
                f"{r['title']}<br>年份：{int(r['release_year'])} 年<br>觀看數：{int(r['views']):,}（{r['views_wan']:.1f}萬）"
                for _, r in top10.iterrows()
            ]
            fig.add_trace(go.Bar(
                x=top10["views_wan"], y=top10["short_title"], orientation="h",
                name="動畫瘋 Top 10", marker_color=self.COLORS["動畫瘋"], showlegend=False,
                text=[f"{v:.1f}萬" for v in top10["views_wan"]], textposition="outside",
                hovertext=hover_top, hoverinfo="text",
            ), row=1, col=2)

        max_top = float(top10["views_wan"].max()) if not top10.empty else 10
        fig.update_xaxes(title_text="發行年份", dtick=1, row=1, col=1)
        fig.update_yaxes(title_text="作品數（部）", row=1, col=1)
        fig.update_xaxes(title_text="觀看數（萬）", range=[0, max_top * 1.25], row=1, col=2)

        fig.update_layout(
            title="動畫瘋 vs. Netflix 日本動畫互動分析（2017–2021）",
            title_x=0.5, barmode="group", height=540, template="plotly_white",
            font=dict(family="Microsoft JhengHei, PingFang TC, sans-serif", size=13),
            legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="center", x=0.25),
            margin=dict(t=100, l=60, r=40, b=60),
        )
        # 用瀏覽器開啟最穩定，不依賴 nbformat，終端機與 Jupyter 都能跑
        fig.show(renderer="browser")

    def run(self, df=None):
        """執行視覺化：依序顯示靜態 1×2 圖與互動 1×2 圖"""
        df = self.load_data(df)
        year_df, type_df, top10 = self.prepare_data(df)
        self.plot_static_dashboard(year_df, type_df)
        self.plot_interactive_dashboard(year_df, top10)


if __name__ == "__main__":
    DataAnalyzer().run()