import os
import sys

import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 以 fetcher.py 所在資料夾（final_project）為基準；若在 Notebook 執行則改用目前工作目錄
BASE_DIR = (
    os.path.dirname(os.path.abspath(__file__))
    if "__file__" in globals()
    else os.getcwd()
)



class DataProcessor:
    """資料清洗類別：把動畫瘋與 Netflix 的原始資料清洗後合併成一張表"""

    def __init__(self, min_year=2017, max_year=2021, keep_one_version=True):
        self.min_year = min_year
        self.max_year = max_year
        self.keep_one_version = keep_one_version  # 同名同年月的作品是否只留一筆
        self.ani_path = os.path.join(BASE_DIR, "data", "ani_gamer_raw.csv")
        self.nf_path = os.path.join(BASE_DIR, "netflix_titles.csv")
        self.out_path = os.path.join(BASE_DIR, "data", "anime_combined.csv")

    # 步驟 1：讀取並檢視
    def load(self):
        self.ani = pd.read_csv(self.ani_path)
        self.nf = pd.read_csv(self.nf_path)
        print("動畫瘋（筆數, 欄數）：", self.ani.shape)
        print("Netflix（筆數, 欄數）：", self.nf.shape)
        print(self.ani[["release_year", "views"]].head(3))
        print("動畫瘋缺失值：", self.ani.isnull().sum().to_dict())

    # 步驟 2：篩選
    def filter_netflix(self):
        year = self.nf["release_year"]
        self.nf = self.nf[(year >= self.min_year) & (year <= self.max_year)]
        print("Netflix 留下 2017～2021：", len(self.nf))

        is_anime = self.nf["listed_in"].str.contains("Anime", na=False)
        self.nf = self.nf[is_anime].copy()
        print("Netflix 再留下動畫：", len(self.nf))

    # 步驟 3：型別轉換
    def parse_views(self, text):
        """把 '13.2萬' 變成 132000，'8185' 變成 8185"""
        text = str(text).strip()
        try:
            if text.endswith("萬"):
                return round(float(text[:-1]) * 10000)
            return int(text)
        except ValueError:
            return None  # 看不懂的就留空，不要填 0

    def convert_ani(self):
        print("轉換前：", self.ani.loc[0, "release_year"], "|", self.ani.loc[0, "views"])

        date_text = self.ani["release_year"].str.replace("年份：", "")
        date = pd.to_datetime(date_text, format="%Y/%m")
        self.ani["release_year"] = date.dt.year.astype("int64")
        self.ani["release_month"] = date.dt.month.astype("Int64")
        self.ani["views"] = self.ani["views"].apply(self.parse_views).astype("Int64")

        print("轉換後：", self.ani.loc[0, "release_year"], "|",
              self.ani.loc[0, "release_month"], "|", self.ani.loc[0, "views"])
        print("觀看數轉換失敗：", self.ani["views"].isna().sum(), "筆")

    # 步驟 4：統一欄位
    def unify_columns(self):
        self.nf["platform"] = "Netflix"
        self.nf["content_type"] = self.nf["type"].map({"TV Show": "TV", "Movie": "Movie"})
        self.nf["genres"] = self.nf["listed_in"].apply(lambda text: text.replace(", ", "|"))
        self.nf["title"] = self.nf["title"].str.replace("\xa0", " ").str.strip()

        self.nf = self.nf[["platform", "title", "content_type", "release_year",
                           "country", "genres"]]
        self.ani = self.ani[["platform", "title", "content_type", "release_year",
                             "release_month", "views", "source_url"]]
        print("Netflix 類別：", self.nf["content_type"].value_counts().to_dict())
        print("動畫瘋類別：", self.ani["content_type"].value_counts().to_dict())

    # 步驟 5：缺失值
    def fill_missing(self):
        print("國家空白（處理前）：", self.nf["country"].isnull().sum())
        self.nf["country"] = self.nf["country"].fillna(value="未知")
        print("國家空白（處理後）：", self.nf["country"].isnull().sum())

    # 步驟 6：重複值
    def drop_duplicate_titles(self):
        print("網址重複：", self.ani["source_url"].duplicated().sum(), "筆")

        same_work = ["title", "content_type", "release_year", "release_month"]
        repeated = self.ani[self.ani.duplicated(same_work, keep=False)]
        print(repeated[["title", "release_year", "release_month", "views"]].to_string())

        before = len(self.ani)
        if self.keep_one_version:
            self.ani = self.ani.sort_values("views", ascending=False).drop_duplicates(same_work)
        print("動畫瘋去重：", before, "→", len(self.ani))
        print("Netflix 重複：", self.nf.duplicated(["title", "content_type", "release_year"]).sum(), "筆")

    # 步驟 7：合併
    def merge(self):
        self.df = pd.concat([self.ani, self.nf], ignore_index=True)
        self.df = self.df.sort_values(["platform", "release_year", "title"]).reset_index(drop=True)
        print("合併後（筆數, 欄數）：", self.df.shape)
        print(self.df.isnull().sum().to_string())

    # 步驟 8：檢查
    def check(self):
        """存檔前確認結果合理，有任何一項不通過就停止"""
        required = ["platform", "title", "content_type", "release_year"]
        checks = {
            "筆數等於兩邊相加": len(self.df) == len(self.ani) + len(self.nf),
            "必要欄位沒有空白": self.df[required].notna().all().all(),
            "年份都在範圍內": ((self.df["release_year"] >= self.min_year)
                          & (self.df["release_year"] <= self.max_year)).all(),
            "類別只有 TV 和 Movie": self.df["content_type"].isin(["TV", "Movie"]).all(),
            "動畫瘋都有觀看數": self.ani["views"].notna().all(),
        }
        for name, passed in checks.items():
            print("通過" if passed else "失敗", "|", name)
        if not all(checks.values()):
            raise ValueError("檢查沒有通過，不存檔")

    # 步驟 9：統計與儲存
    def summarize_and_save(self):
        table = self.df.groupby(["release_year", "platform"]).size().unstack()
        print(table)
        self.df.to_csv(self.out_path, index=False, encoding="utf-8-sig")
        print("已存檔：", os.path.basename(self.out_path), len(self.df), "筆")

    def run(self):
        """依序執行全部步驟，回傳清洗後的表格"""
        steps = [self.load, self.filter_netflix, self.convert_ani, self.unify_columns,
                 self.fill_missing, self.drop_duplicate_titles, self.merge,
                 self.check, self.summarize_and_save]
        for number, step in enumerate(steps, start=1):
            print(f"\n--- 步驟 {number} ---")
            step()
        return self.df


if __name__ == "__main__":
    processor = DataProcessor()
    processor.run()
