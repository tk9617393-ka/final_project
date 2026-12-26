from analyzer import DataAnalyzer
from fetcher import DataFetcher
from processor import DataProcessor
from sqlite_import import import_anime_csv

MIN_YEAR = 2017
MAX_YEAR = 2021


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
    DataAnalyzer().run(combined)
    print("=== Pipeline complete ===")


if __name__ == "__main__":
    main()