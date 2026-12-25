import os
import sys
import webbrowser

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "final_project", "data", "anime_combined.csv")
OUTPUT_DIR = os.path.join(BASE_DIR, "charts")

sns.set_theme(style="whitegrid")
plt.rcParams["font.family"] = "Microsoft JhengHei"
plt.rcParams["axes.unicode_minus"] = False


def save_matplotlib(fig, name):
    path = os.path.join(OUTPUT_DIR, f"{name}.png")
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print("已輸出:", path)


def make_year_platform_chart(df):
    table = df.groupby(["release_year", "platform"]).size().unstack(fill_value=0)

    fig, ax = plt.subplots(figsize=(10, 6))
    table.plot(kind="bar", ax=ax, width=0.75)
    ax.set_title("2017-2021 年各平台作品數量")
    ax.set_xlabel("年份")
    ax.set_ylabel("作品數")
    ax.tick_params(axis="x", rotation=0)
    ax.legend(title="平台")
    for container in ax.containers:
        ax.bar_label(container, padding=2)
    save_matplotlib(fig, "01_year_platform")

    fig = px.bar(
        table.reset_index().melt(id_vars="release_year", var_name="平台", value_name="作品數"),
        x="release_year",
        y="作品數",
        color="平台",
        barmode="group",
        text="作品數",
        title="2017-2021 年各平台作品數量",
    )
    fig.update_layout(xaxis_title="年份", yaxis_title="作品數")
    fig.write_html(os.path.join(OUTPUT_DIR, "01_year_platform.html"))


def make_content_type_chart(df):
    table = df.groupby(["platform", "content_type"]).size().rename("作品數").reset_index()

    fig, ax = plt.subplots(figsize=(9, 6))
    sns.barplot(data=table, x="platform", y="作品數", hue="content_type", ax=ax)
    ax.set_title("各平台 TV／Movie 類型分布")
    ax.set_xlabel("平台")
    ax.set_ylabel("作品數")
    ax.legend(title="類型")
    for container in ax.containers:
        ax.bar_label(container, padding=2)
    save_matplotlib(fig, "02_content_type")

    fig = px.bar(
        table,
        x="platform",
        y="作品數",
        color="content_type",
        barmode="group",
        text="作品數",
        title="各平台 TV／Movie 類型分布",
    )
    fig.update_layout(xaxis_title="平台", yaxis_title="作品數")
    fig.write_html(os.path.join(OUTPUT_DIR, "02_content_type.html"))


def make_top_views_chart(df):
    ani = df[df["platform"] == "動畫瘋"].dropna(subset=["views"]).copy()
    top = ani.nlargest(10, "views")[["title", "views", "release_year"]]
    top = top.sort_values("views")

    fig, ax = plt.subplots(figsize=(10, 7))
    bars = ax.barh(top["title"], top["views"] / 10000, color="#4C78A8")
    ax.set_title("動畫瘋 觀看數前 10 名作品")
    ax.set_xlabel("觀看數（萬）")
    ax.set_ylabel("作品")
    ax.bar_label(bars, fmt="%.1f萬", padding=3)
    save_matplotlib(fig, "03_top_10_views")

    top_plot = top.sort_values("views", ascending=False)
    fig = px.bar(
        top_plot,
        x="views",
        y="title",
        orientation="h",
        text=top_plot["views"].map(lambda value: f"{value / 10000:.1f}萬"),
        hover_data={"release_year": True, "views": ":,"},
        title="動畫瘋觀看數前 10 名作品",
    )
    fig.update_layout(xaxis_title="觀看數", yaxis_title="作品")
    fig.write_html(os.path.join(OUTPUT_DIR, "03_top_10_views.html"))


def make_monthly_trend_chart(df):
    ani = df[(df["platform"] == "動畫瘋") & df["release_month"].notna()].copy()
    ani["release_month"] = ani["release_month"].astype(int)
    monthly = ani.groupby("release_month").agg(
        作品數=("title", "size"),
        平均觀看數=("views", "mean"),
    ).reset_index()

    fig, ax1 = plt.subplots(figsize=(11, 6))
    ax1.plot(monthly["release_month"], monthly["作品數"], marker="o", color="#4C78A8")
    ax1.set_xlabel("月份")
    ax1.set_ylabel("作品數", color="#4C78A8")
    ax1.set_xticks(range(1, 13))

    ax2 = ax1.twinx()
    ax2.plot(monthly["release_month"], monthly["平均觀看數"] / 10000,
             marker="s", color="#F58518")
    ax2.set_ylabel("平均觀看數（萬）", color="#F58518")
    ax1.set_title("動畫瘋各月份作品數與平均觀看數趨勢")
    save_matplotlib(fig, "04_monthly_trend")

    fig = px.line(
        monthly,
        x="release_month",
        y="作品數",
        markers=True,
        title="動畫瘋各月份作品數趨勢",
    )
    fig.update_layout(xaxis=dict(tickmode="linear", dtick=1), xaxis_title="月份",
                      yaxis_title="作品數")
    fig.write_html(os.path.join(OUTPUT_DIR, "04_monthly_trend.html"))


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    print("讀取資料:", df.shape)

    make_year_platform_chart(df)
    make_content_type_chart(df)
    make_top_views_chart(df)
    make_monthly_trend_chart(df)
    print("全部圖表已完成，輸出資料夾:", OUTPUT_DIR)

    dashboard_path = os.path.join(OUTPUT_DIR, "index.html")
    dashboard = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>動畫資料互動式圖表</title>
    <style>
        body { margin: 0; font-family: "Microsoft JhengHei", sans-serif; background: #f5f7fa; }
        h1 { text-align: center; padding: 18px 10px 8px; }
        nav { text-align: center; padding: 8px; }
        nav a { display: inline-block; margin: 4px; padding: 8px 12px; color: #fff; background: #4c78a8; border-radius: 6px; text-decoration: none; }
        section { margin: 18px auto; max-width: 1200px; height: 620px; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 10px #d8dee8; }
        iframe { width: 100%; height: 100%; border: 0; }
    </style>
</head>
<body>
    <h1>動畫資料互動式圖表</h1>
    <nav>
        <a href="#year">年度平台數量</a>
        <a href="#type">TV／Movie 類型</a>
        <a href="#top">觀看數前 10 名</a>
        <a href="#month">月份趨勢</a>
    </nav>
    <section id="year"><iframe src="01_year_platform.html" title="年度平台數量"></iframe></section>
    <section id="type"><iframe src="02_content_type.html" title="TV／Movie 類型"></iframe></section>
    <section id="top"><iframe src="03_top_10_views.html" title="觀看數前 10 名"></iframe></section>
    <section id="month"><iframe src="04_monthly_trend.html" title="月份趨勢"></iframe></section>
</body>
</html>
"""
    with open(dashboard_path, "w", encoding="utf-8") as dashboard_file:
        dashboard_file.write(dashboard)
    print("互動式圖表首頁:", dashboard_path)
    webbrowser.open(f"file:///{dashboard_path.replace(os.sep, '/')}")


if __name__ == "__main__":
    main()