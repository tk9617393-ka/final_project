import os
import sqlite3

import pandas as pd


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "data", "anime_combined.csv")
DB_PATH = os.path.join(BASE_DIR, "data", "anime.db")


def import_anime_csv():
    df = pd.read_csv(CSV_PATH, encoding="utf-8-sig")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS anime (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT,
                title TEXT,
                content_type TEXT,
                release_year INTEGER,
                release_month INTEGER,
                views INTEGER,
                source_url TEXT,
                country TEXT,
                genres TEXT
            )
            """
        )
        conn.execute("DELETE FROM anime")
        df.to_sql("anime", conn, if_exists="append", index=False)
        conn.execute("DROP TABLE IF EXISTS anime_import")

        count = conn.execute("SELECT COUNT(*) FROM anime").fetchone()[0]
        platforms = conn.execute(
            "SELECT platform, COUNT(*) FROM anime GROUP BY platform"
        ).fetchall()

    print("資料庫:", DB_PATH)
    print("匯入筆數:", count)
    print("各平台筆數:", dict(platforms))


if __name__ == "__main__":
    import_anime_csv()
