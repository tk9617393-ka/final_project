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
    """只負責爬取動畫瘋（2017～2021）並存成 data/ani_gamer_raw.csv"""

    def __init__(self, data_dir="data", min_year=2017, max_year=2021):
        self.data_dir = os.path.join(BASE_DIR, data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.min_year, self.max_year = min_year, max_year

        # 僅存取 robots.txt 允許之公開列表頁
        self.ani_list_url = "https://ani.gamer.com.tw/animeList.php"
        self.ani_raw_path = os.path.join(self.data_dir, "ani_gamer_raw.csv")
        self.ani_hash_file = os.path.join(self.data_dir, "ani_last_hash.txt")
        self.headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    def check_update(self, raw_bytes):
        """MD5 指紋偵測資料是否有更新（Week 11）"""
        new_hash = hashlib.md5(raw_bytes).hexdigest()
        old_hash = ""
        if os.path.exists(self.ani_hash_file):
            with open(self.ani_hash_file, "r", encoding="utf-8") as f:
                old_hash = f.read().strip()
        if new_hash != old_hash:
            with open(self.ani_hash_file, "w", encoding="utf-8") as f:
                f.write(new_hash)
            print("-> [動畫瘋] 首次執行或資料有更新，已更新 MD5 指紋")
        else:
            print("-> [動畫瘋] 資料與上次相同，無異動")

    def _extract_views(self, card, info):
        eye = card.find(string=re.compile(r"remove_red_eye"))
        target = eye.parent.parent if (eye and eye.parent and eye.parent.parent) else info.find_previous_sibling()
        if not target:
            return ""
        text = re.sub(r"remove_red_eye", "", target.get_text(" ", strip=True))
        m = re.search(r"\d+(?:\.\d+)?萬|\d+", text)
        return m.group(0) if m else ""

    def _parse_page(self, html_text):
        soup = BeautifulSoup(html_text, "html.parser")
        rows = []
        for info in soup.select("div.theme-info-block"):
            title_el, year_el = info.select_one("p.theme-name"), info.select_one("p.theme-time")
            card = info.parent if (info.parent and len(info.parent.select("div.theme-info-block")) == 1) else info
            a_tag = card if card.get("href") else (card.find("a", href=True) or info.find_parent("a", href=True))
            url = urljoin(self.ani_list_url, a_tag.get("href", "")) if a_tag else ""
            title = title_el.get_text(strip=True) if title_el else ""
            rows.append({
                "platform": "動畫瘋",
                "title": title,
                "release_year": year_el.get_text(strip=True) if year_el else "",
                "content_type": "TV",
                "views": self._extract_views(card, info),
                "_key": url or title,  # 內部去重與電影比對用，存檔前移除
            })
        return rows

    def _crawl_pages(self, category="全部", max_pages=70, check_md5=False):
        rows, seen = [], set()
        for page in range(1, max_pages + 1):
            time.sleep(1)
            params = {"page": page, "tags": "全部", "category": category, "target": "全部", "sort": 1}
            resp = requests.get(self.ani_list_url, params=params, headers=self.headers, timeout=10)
            resp.encoding = "utf-8"
            if resp.status_code in (403, 429):
                print(f"-> 遇到 HTTP {resp.status_code}，停止抓取")
                break
            if resp.status_code != 200:
                continue
            if check_md5 and page == 1:
                self.check_update(resp.content)

            page_rows = self._parse_page(resp.text)
            if not page_rows:
                break

            page_years, saved = [], 0
            for r in page_rows:
                m = re.search(r"(19\d{2}|20\d{2})", r["release_year"])
                y = int(m.group(1)) if m else None
                if y is not None:
                    page_years.append(y)
                if y is not None and self.min_year <= y <= self.max_year and r["_key"] not in seen:
                    seen.add(r["_key"])
                    rows.append(r)
                    saved += 1

            if category == "全部" and page_years:
                print(f"-> 第 {page} 頁（{min(page_years)}～{max(page_years)}）：收錄 {saved} 筆，累計 {len(rows)} 筆")
            if page_years and max(page_years) < self.min_year:
                break
        return rows

    def fetch_ani_gamer(self, max_pages=70, include_movie_filter=True):
        """爬取動畫瘋 2017～2021 作品，標記 Movie/TV 並存本機備份"""
        print(f"[1/1] 正在爬取動畫瘋（僅保留 {self.min_year}～{self.max_year}）...")
        ani_rows = []
        try:
            ani_rows = self._crawl_pages("全部", max_pages=max_pages, check_md5=True)
            if ani_rows and include_movie_filter:
                print("-> 正在標記電影／TV...")
                movie_keys = {r["_key"] for r in self._crawl_pages("電影", max_pages=20)}
                for r in ani_rows:
                    if r["_key"] in movie_keys:
                        r["content_type"] = "Movie"
                movie_cnt = sum(1 for r in ani_rows if r["content_type"] == "Movie")
                print(f"-> 完成：Movie {movie_cnt} 筆、TV {len(ani_rows) - movie_cnt} 筆")
        except Exception as e:
            print(f"-> 動畫瘋連線異常：{e}")

        if ani_rows:
            df = pd.DataFrame(ani_rows).drop(columns=["_key"])
            df.to_csv(self.ani_raw_path, index=False, encoding="utf-8-sig")
            print(f"-> 已存本機備份：{self.ani_raw_path}（{len(df)} 筆）")
            return df
        if os.path.exists(self.ani_raw_path):
            df = pd.read_csv(self.ani_raw_path)
            print(f"-> 改讀本機備份：{self.ani_raw_path}（{len(df)} 筆）")
            return df
        return pd.DataFrame(columns=["platform", "title", "release_year", "content_type", "views"])


if __name__ == "__main__":
    df_ani = DataFetcher().fetch_ani_gamer()
    print("\n--- 動畫瘋前 5 筆預覽 ---")
    print(df_ani.head(5).to_string(index=False))