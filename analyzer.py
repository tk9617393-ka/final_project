import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


class DataAnalyzer:

    COLORS = {"動畫瘋": "#22C55E", "Netflix": "#E50914"}
    TITLES = (
        "① 2017–2021 年各平台作品數量",
        "② 各平台 TV／Movie 類型分布",
        "③ 動畫瘋觀看數前 10 名作品",
        "④ 動畫瘋各月份平均觀看數趨勢",
    )

    def __init__(self, data_path=None):
        p1 = os.path.join(BASE_DIR, "data", "anime_combined.csv")
        p2 = os.path.join(BASE_DIR, "final_project", "data", "anime_combined.csv")
        self.data_path = data_path or (p1 if os.path.exists(p1) else p2)

        sns.set_theme(style="whitegrid")
        plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "PingFang TC", "Noto Sans CJK TC"]
        plt.rcParams["axes.unicode_minus"] = False

    def prepare_data(self, df):
        """Week 5–6：用 groupby、unstack、nlargest、sort_values、dropna 整理統計表"""
        # ① 年度作品數（寬表）
        year_df = df.groupby(["release_year", "platform"])["title"].count().unstack(fill_value=0)
        year_df = year_df[[p for p in self.COLORS if p in year_df.columns]]

        # ② 類型分布（長表，直接給 Seaborn 用）
        type_df = df.groupby(["content_type", "platform"])["title"].count().reset_index()
        type_df.columns = ["content_type", "platform", "作品數"]

        # ③ 動畫瘋觀看數前 10 名（截短過長片名，撞名時補上年份）
        ani = df[df["platform"] == "動畫瘋"].dropna(subset=["views"]).copy()
        top10 = ani.nlargest(10, "views")[["title", "views", "release_year"]].sort_values("views")
        top10["views_wan"] = top10["views"] / 10000
        short_names = [t[:12] + "…" if len(t) > 12 else t for t in top10["title"].astype(str)]
        top10["short_title"] = [
            f"{s} ({int(y)})" if short_names.count(s) > 1 else s
            for s, y in zip(short_names, top10["release_year"])
        ]

        # ④ 動畫瘋各月份作品數與平均觀看數
        ani_m = ani.dropna(subset=["release_month"]).copy()
        ani_m["release_month"] = ani_m["release_month"].astype(int)
        monthly = ani_m.groupby("release_month").agg(
            作品數=("title", "count"),
            平均觀看數=("views", "mean"),
        ).reset_index()
        monthly["平均觀看數_萬"] = monthly["平均觀看數"] / 10000
        return year_df, type_df, top10, monthly

    def plot_static_dashboard(self, stats):
        """1. 靜態 2×2 子圖（Week 7 Matplotlib + Week 8 Seaborn，不存 PNG）"""
        year_df, type_df, top10, monthly = stats
        fig, axes = plt.subplots(2, 2, figsize=(15, 10.5), layout="constrained")

        # ① 年度作品數：np.arange()＋width 偏移並排長條圖（Week 7）
        ax1 = axes[0, 0]
        x = np.arange(len(year_df.index))
        w = 0.36
        for i, p in enumerate(year_df.columns):
            offset = (i - (len(year_df.columns) - 1) / 2) * w
            vals = year_df[p].values
            ax1.bar(x + offset, vals, width=w, color=self.COLORS[p], label=p)
            for xi, v in zip(x + offset, vals):
                ax1.text(xi, v, f"{int(v)}", ha="center", va="bottom", fontsize=10)
        ax1.set_xticks(x)
        ax1.set_xticklabels(year_df.index.astype(int))
        ax1.set_xlabel("發行年份", fontsize=12)
        ax1.set_ylabel("作品數（部）", fontsize=12)
        ax1.margins(y=0.16)
        ax1.legend(title="平台", fontsize=10)

        # ② 類型分布：sns.barplot() 分組長條圖（Week 8）
        ax2 = axes[0, 1]
        types = ["TV", "Movie"]
        platforms = list(self.COLORS.keys())
        sns.barplot(
            data=type_df, x="content_type", y="作品數", hue="platform",
            order=types, hue_order=platforms, palette=self.COLORS, ax=ax2,
        )
        for ti, ct in enumerate(types):
            for pi, p in enumerate(platforms):
                sub = type_df[(type_df["content_type"] == ct) & (type_df["platform"] == p)]
                v = int(sub["作品數"].values[0]) if len(sub) > 0 else 0
                ax2.text(ti + (pi - 0.5) * 0.4, v, f"{v}", ha="center", va="bottom", fontsize=10)
        ax2.set_xlabel("作品類型", fontsize=12)
        ax2.set_ylabel("作品數（部）", fontsize=12)
        ax2.margins(y=0.16)
        ax2.legend(title="平台", fontsize=10)

        # ③ 觀看數前 10 名：barh() 水平長條圖（Week 7）
        ax3 = axes[1, 0]
        ax3.barh(top10["short_title"], top10["views_wan"], color=self.COLORS["動畫瘋"], height=0.7)
        for yi, v in enumerate(top10["views_wan"].values):
            ax3.text(v, yi, f" {v:.1f}萬", va="center", fontsize=10)
        ax3.set_xlabel("觀看數（萬）", fontsize=12)
        ax3.margins(x=0.22)

        # ④ 各月份平均觀看數：單軸折線圖（避開雙 Y 軸，改在點上標作品數）
        ax4 = axes[1, 1]
        ax4.plot(
            monthly["release_month"], monthly["平均觀看數_萬"],
            marker="o", markersize=7, lw=2.5, color="#F97316", label="平均觀看數（萬）",
        )
        for _, r in monthly.iterrows():
            ax4.text(
                r["release_month"], r["平均觀看數_萬"],
                f"{r['平均觀看數_萬']:.1f}萬\n({int(r['作品數'])}部)",
                ha="center", va="bottom", fontsize=9,
            )
        ax4.set_xticks(range(1, 13))
        ax4.set_xlabel("首播月份", fontsize=12)
        ax4.set_ylabel("平均觀看數（萬）", fontsize=12)
        ax4.margins(y=0.22)
        ax4.legend(fontsize=10)

        # 統一設定 4 張子圖標題與刻度大小
        for ax, title in zip([axes[0, 0], axes[0, 1], axes[1, 0], axes[1, 1]], self.TITLES):
            ax.set_title(title, fontsize=14, fontweight="bold", pad=10)
            ax.tick_params(axis="both", labelsize=10.5)

        fig.suptitle("動畫瘋 vs. Netflix 日本動畫統計分析總覽（2017–2021）", fontsize=17, fontweight="bold")
        plt.show()

    def plot_interactive_dashboard(self, stats):
        """2. 互動 2×2 子圖（Week 8 Plotly make_subplots + go，不存 HTML）"""
        year_df, type_df, top10, monthly = stats
        fig = make_subplots(
            rows=2, cols=2, subplot_titles=self.TITLES,
            vertical_spacing=0.16, horizontal_spacing=0.14,
        )

        # ① 年度作品數 & ② 類型分布
        for p, color in self.COLORS.items():
            if p in year_df.columns:
                vals = year_df[p]
                fig.add_trace(go.Bar(
                    x=year_df.index, y=vals, name=p, marker_color=color,
                    text=vals, textposition="outside",
                    hovertext=[f"{int(yr)} 年｜{p}：{int(v)} 部" for yr, v in zip(year_df.index, vals)],
                    hoverinfo="text",
                ), row=1, col=1)

            sub = type_df[type_df["platform"] == p].set_index("content_type")["作品數"]
            y_vals = [int(sub.get(ct, 0)) for ct in ("TV", "Movie")]
            fig.add_trace(go.Bar(
                x=["TV", "Movie"], y=y_vals, name=p, marker_color=color, showlegend=False,
                text=y_vals, textposition="outside",
                hovertext=[f"{ct}｜{p}：{v} 部" for ct, v in zip(("TV", "Movie"), y_vals)],
                hoverinfo="text",
            ), row=1, col=2)

        # ③ 觀看數前 10 名（滑鼠移上去顯示完整片名、年份與觀看數）
        hover_top = [
            f"{r['title']}<br>年份：{int(r['release_year'])} 年<br>觀看數：{int(r['views']):,}（{r['views_wan']:.1f}萬）"
            for _, r in top10.iterrows()
        ]
        fig.add_trace(go.Bar(
            x=top10["views_wan"], y=top10["short_title"], orientation="h",
            name="Top 10", marker_color=self.COLORS["動畫瘋"], showlegend=False,
            text=[f"{v:.1f}萬" for v in top10["views_wan"]], textposition="outside",
            hovertext=hover_top, hoverinfo="text",
        ), row=2, col=1)

        # ④ 各月份平均觀看數（單軸折線圖，滑鼠移上去同步看作品數）
        hover_m = [
            f"{int(r['release_month'])} 月｜平均觀看：{r['平均觀看數_萬']:.1f}萬<br>作品數：{int(r['作品數'])} 部"
            for _, r in monthly.iterrows()
        ]
        fig.add_trace(go.Scatter(
            x=monthly["release_month"], y=monthly["平均觀看數_萬"],
            name="平均觀看數（萬）", mode="lines+markers",
            line=dict(color="#F97316", width=3), marker=dict(size=8),
            hovertext=hover_m, hoverinfo="text",
        ), row=2, col=2)

        # 座標軸與整體版面（Week 8 update_layout）
        max_top = float(top10["views_wan"].max()) if len(top10) > 0 else 10
        fig.update_xaxes(title_text="發行年份", dtick=1, row=1, col=1)
        fig.update_xaxes(title_text="作品類型", row=1, col=2)
        fig.update_xaxes(title_text="觀看數（萬）", range=[0, max_top * 1.25], row=2, col=1)
        fig.update_xaxes(title_text="首播月份", dtick=1, range=[0.4, 12.6], row=2, col=2)
        fig.update_yaxes(title_text="作品數（部）", row=1, col=1)
        fig.update_yaxes(title_text="作品數（部）", row=1, col=2)
        fig.update_yaxes(title_text="平均觀看數（萬）", row=2, col=2)

        fig.update_layout(
            title="動畫瘋 vs. Netflix 日本動畫互動式儀表板（2017–2021）",
            title_x=0.5, barmode="group", height=960, template="plotly_white",
            font=dict(family="Microsoft JhengHei, PingFang TC, sans-serif", size=13),
            legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="center", x=0.5),
            margin=dict(t=120, l=135, r=60, b=55),
        )
        fig.show(renderer="vscode")

    def run(self, df=None):
        """執行視覺化：依序顯示 1 張靜態圖與 1 張互動圖"""
        if df is None:
            df = pd.read_csv(self.data_path, encoding="utf-8-sig")
            print("讀取資料：", df.shape)
        stats = self.prepare_data(df)
        self.plot_static_dashboard(stats)
        self.plot_interactive_dashboard(stats)


if __name__ == "__main__":
    DataAnalyzer().run()