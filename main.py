"""Anime data pipeline for titles released from 2017 through 2021."""

import os

from analyzer import (
    make_content_type_chart,
    make_monthly_trend_chart,
    make_top_views_chart,
    make_year_platform_chart,
)
from fetcher import DataFetcher
from processor import DataProcessor
from sqlite_import import import_anime_csv

MIN_YEAR = 2017
MAX_YEAR = 2021
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "charts")


def main():
    print(f"=== Anime data pipeline: {MIN_YEAR}-{MAX_YEAR} ===")

    # 1. Fetch AniGamer data and keep the raw CSV backup.
    fetcher = DataFetcher(min_year=MIN_YEAR, max_year=MAX_YEAR)
    fetcher.fetch_ani_gamer()

    # 2. Filter Netflix anime by year, clean both sources, and save the combined CSV.
    processor = DataProcessor(min_year=MIN_YEAR, max_year=MAX_YEAR)
    combined = processor.run()
    print(f"Combined records: {len(combined)}")

    # 3. Import the combined data into SQLite.
    import_anime_csv()

    # 4. Generate yearly, content type, views, and monthly charts.
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    make_year_platform_chart(combined)
    make_content_type_chart(combined)
    make_top_views_chart(combined)
    make_monthly_trend_chart(combined)
    print(f"=== Pipeline complete. Charts saved to {OUTPUT_DIR} ===")


if __name__ == "__main__":
    main()
