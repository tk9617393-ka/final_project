import os
import re
import sys
import time
import hashlib
from urllib.parse import urljoin
import pandas as pd
import requests
from bs4 import BeautifulSoup

# 讓 Code Runner／輸出面板等管線環境也以 UTF-8 輸出中文，避免亂碼
sys.stdout.reconfigure(encoding="utf-8")

# 以 fetcher.py 所在資料夾（final_project）為基準，不論從哪裡執行都存到 final_project/data
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class DataFetcher:
    """資料擷取類別：只抓取重疊的 5 年（2017～2021）動畫瘋與 Netflix 資料"""

    def __init__(self, data_dir="data", netflix_csv="netflix_titles.csv", min_year=2017, max_year=2021):
        # 相對路徑一律以 BASE_DIR 為基準
        self.data_dir = os.path.join(BASE_DIR, data_dir)
        os.makedirs(self.data_dir, exist_ok=True)

        # 統一鎖定 5 年區間（因為 netflix_titles.csv 只到 2021 年）
        self.min_year = min_year
        self.max_year = max_year

        # 動畫瘋公開列表頁
        self.ani_list_url = "https://ani.gamer.com.tw/animeList.php"
        self.ani_raw_path = os.path.join(self.data_dir, "ani_gamer_raw.csv")
        self.ani_hash_file = os.path.join(self.data_dir, "ani_last_hash.txt")

        # Netflix 公開 CSV（優先找 data/，找不到再找根目錄）
        self.netflix_csv_path = os.path.join(self.data_dir, netflix_csv)
        if not os.path.exists(self.netflix_csv_path):
            self.netflix_csv_path = os.path.join(BASE_DIR, netflix_csv)
        self.netflix_hash_file = os.path.join(self.data_dir, "netflix_last_hash.txt")

        self.headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        # 依動畫瘋 robots.txt（User-agent: *）禁止存取路徑
        self.disallowed_paths = [
            "/ajax/", "/token.php", "/mygather.php",
            "/search.php", "/slientAnimeVideo.php", "/viewList.php",
        ]

    def is_allowed_url(self, url):
        return all(path not in url for path in self.disallowed_paths)

    def check_update(self, raw_bytes, hash_file, label):
        """MD5 指紋偵測資料是否有更新（Week 11）"""
        new_hash = hashlib.md5(raw_bytes).hexdigest()
        old_hash = ""
        if os.path.exists(hash_file):
            with open(hash_file, "r", encoding="utf-8") as f:
                old_hash = f.read().strip()
        if new_hash != old_hash:
            with open(hash_file, "w", encoding="utf-8") as f:
                f.write(new_hash)
            print(f"-> [{label}] 首次執行或資料有更新，已更新 MD5 指紋")
        else:
            print(f"-> [{label}] 資料與上次相同，無異動")

    def _extract_year_int(self, year_text):
        match = re.search(r"(19\d{2}|20\d{2})", str(year_text))
        return int(match.group(1)) if match else None

    def _extract_views(self, card, info_block):
        eye_node = card.find(string=re.compile(r"remove_red_eye"))
        if eye_node and eye_node.parent:
            sibling = eye_node.parent.find_next_sibling()
            if sibling and re.search(r"\d", sibling.get_text(strip=True)):
                return sibling.get_text(strip=True)
            if eye_node.parent.parent:
                cleaned = re.sub(r"remove_red_eye", "", eye_node.parent.parent.get_text(" ", strip=True))
                match = re.search(r"\d+(?:\.\d+)?萬|\d+", cleaned)
                if match:
                    return match.group(0)
        prev_block = info_block.find_previous_sibling()
        if prev_block:
            match = re.search(r"\d+(?:\.\d+)?萬|\d+", prev_block.get_text(" ", strip=True))
            if match:
                return match.group(0)
        return ""

    def _parse_page(self, html_text):
        soup = BeautifulSoup(html_text, "html.parser")
        rows = []
        for info_block in soup.select("div.theme-info-block"):
            title_el = info_block.select_one("p.theme-name")
            year_el = info_block.select_one("p.theme-time")
            card = info_block.parent
            if not card or len(card.select("div.theme-info-block")) > 1:
                card = info_block

            href = card.get("href")
            if not href:
                a_tag = card.find("a", href=True) or info_block.find_parent("a", href=True)
                href = a_tag.get("href", "") if a_tag else ""
            source_url = urljoin(self.ani_list_url, href) if href else ""

            rows.append({
                "platform": "動畫瘋",
                "title": title_el.get_text(strip=True) if title_el else "",
                "release_year": year_el.get_text(strip=True) if year_el else "",
                "content_type": "",
                "raw_genre": "",
                "views": self._extract_views(card, info_block),
                "source_url": source_url,
            })
        return rows

    def _request_page(self, page, category="全部"):
        if not self.is_allowed_url(self.ani_list_url):
            return None
        params = {"page": page, "tags": "全部", "category": category, "target": "全部", "sort": 1}
        time.sleep(1)  # 爬蟲禮貌間隔
        resp = requests.get(self.ani_list_url, params=params, headers=self.headers, timeout=10)
        resp.encoding = "utf-8"
        if resp.status_code in (403, 429):
            print(f"-> 遇到 HTTP {resp.status_code}，停止抓取")
            return "STOP"
        return resp if resp.status_code == 200 else None

    def _fetch_movie_keys(self, max_pages=20):
        """只抓 2017～2021 的「電影」分類清單，用來標記 Movie / TV"""
        movie_keys = set()
        for page in range(1, max_pages + 1):
            resp = self._request_page(page=page, category="電影")
            if resp == "STOP":
                break
            if resp is None:
                continue
            rows = self._parse_page(resp.text)
            if not rows:
                break
            years = []
            for row in rows:
                y = self._extract_year_int(row["release_year"])
                if y is not None:
                    years.append(y)
                    if self.min_year <= y <= self.max_year:
                        movie_keys.add(row["source_url"] or row["title"])
            if years and max(years) < self.min_year:
                break
        return movie_keys

    def fetch_ani_gamer(self, max_pages=70, include_movie_filter=True):
        """爬取動畫瘋列表頁：跳過 2022～2026、只留 2017～2021、低於 2017 立刻停"""
        print(f"[1/2] 正在爬取動畫瘋（僅保留 {self.min_year}～{self.max_year}）...")
        ani_rows = []
        seen_keys = set()

        try:
            for page in range(1, max_pages + 1):
                resp = self._request_page(page=page)
                if resp == "STOP":
                    break
                if resp is None:
                    continue
                if page == 1:
                    self.check_update(resp.content, self.ani_hash_file, "動畫瘋")

                rows = self._parse_page(resp.text)
                if not rows:
                    break

                page_years = []
                saved_this_page = 0
                for row in rows:
                    y = self._extract_year_int(row["release_year"])
                    if y is not None:
                        page_years.append(y)
                    # 只收錄 2017～2021，其餘年份直接略過不存
                    if y is None or not (self.min_year <= y <= self.max_year):
                        continue
                    key = row["source_url"] or f"{row['title']}_{row['release_year']}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        ani_rows.append(row)
                        saved_this_page += 1

                if page_years:
                    y_min, y_max = min(page_years), max(page_years)
                    print(f"-> 第 {page} 頁（年份 {y_min}～{y_max}）：收錄 {saved_this_page} 筆，累計 {len(ani_rows)} 筆")
                    if y_max < self.min_year:
                        print(f"-> 已低於 {self.min_year} 年，提早停止翻頁")
                        break

            # 標記 Movie / TV（一樣只對 2017～2021 比對）
            if ani_rows and include_movie_filter:
                print("-> 正在標記電影／TV...")
                movie_keys = self._fetch_movie_keys()
                for row in ani_rows:
                    key = row["source_url"] or row["title"]
                    row["content_type"] = "Movie" if key in movie_keys else "TV"
                movie_cnt = sum(1 for r in ani_rows if r["content_type"] == "Movie")
                print(f"-> 完成：Movie {movie_cnt} 筆、TV {len(ani_rows) - movie_cnt} 筆")

        except Exception as e:
            print(f"-> 動畫瘋連線異常：{e}")

        if ani_rows:
            df_ani = pd.DataFrame(ani_rows)
            df_ani.to_csv(self.ani_raw_path, index=False, encoding="utf-8-sig")
            print(f"-> 已存本機備份：{self.ani_raw_path}（{len(df_ani)} 筆）")
            return df_ani

        if os.path.exists(self.ani_raw_path):
            df_ani = pd.read_csv(self.ani_raw_path)
            print(f"-> 改讀本機備份：{self.ani_raw_path}（{len(df_ani)} 筆）")
            return df_ani

        return pd.DataFrame(columns=["platform", "title", "release_year", "content_type", "raw_genre", "views", "source_url"])

    def fetch_netflix_csv(self):
        """讀取 Netflix CSV，並只保留 2017～2021（其餘 Anime/國家篩選交給 processor.py）"""
        print(f"[2/2] 正在讀取 Netflix CSV（僅保留 {self.min_year}～{self.max_year}）...")
        if not os.path.exists(self.netflix_csv_path):
            print(f"-> 找不到檔案：{self.netflix_csv_path}")
            return pd.DataFrame()

        with open(self.netflix_csv_path, "rb") as f:
            self.check_update(f.read(), self.netflix_hash_file, "Netflix")

        df_nf = pd.read_csv(self.netflix_csv_path)
        df_nf = df_nf[df_nf["release_year"].between(self.min_year, self.max_year)].copy()

        df_nf["platform"] = "Netflix"
        df_nf["content_type"] = df_nf["type"]
        df_nf["raw_genre"] = df_nf["listed_in"]
        df_nf["views"] = None
        df_nf["source_url"] = ""

        keep_cols = [
            "platform", "show_id", "title", "release_year",
            "content_type", "raw_genre", "views", "country", "source_url"
        ]
        df_nf = df_nf[keep_cols].copy()
        print(f"-> Netflix 已篩出 {self.min_year}～{self.max_year} 共 {len(df_nf)} 筆（{df_nf.shape[1]} 欄）")
        return df_nf


if __name__ == "__main__":
    fetcher = DataFetcher(min_year=2017, max_year=2021)
    df_ani = fetcher.fetch_ani_gamer(max_pages=70, include_movie_filter=True)
    df_nf = fetcher.fetch_netflix_csv()

    print("\n--- 動畫瘋前 5 筆預覽 ---")
    print(df_ani.head(5).to_string(index=False))

    print("\n--- Netflix 含 Anime 標籤統計（2017～2021）---")
    anime_nf = df_nf[df_nf["raw_genre"].str.contains("Anime", case=False, na=False)]
    print(f"筆數：{len(anime_nf)}")
    print(anime_nf["release_year"].value_counts().sort_index().to_dict())
