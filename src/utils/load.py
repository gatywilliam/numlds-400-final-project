"""
Download the NFL Big Data Bowl 2027 data from Kaggle and load it into SQLite.
"""

import sqlite3
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv()  # must run before importing kaggle, which authenticates on import
from kaggle.api.kaggle_api_extended import KaggleApi  # noqa: E402


def load(fresh=False):
    """
    Adapted from `load.py`.
    """
    COMPETITION = "nfl-big-data-bowl-2027"
    DATA_DIR = Path(__file__).resolve().parent.parent / "data"
    DB_PATH = DATA_DIR / "bdb2027.sqlite"

    # Download, unzip, and load into a temporary folder that is deleted afterward,
    # so only the SQLite database is left in data/
    DATA_DIR.mkdir(exist_ok=True)
    api = KaggleApi()
    try:
        api.authenticate()
    except Exception as e:
        print(f"Error authenticating with Kaggle API. Please make sure that your KAGGLE_API_KEY .env variable is set correctly.")
        raise e

    with tempfile.TemporaryDirectory() as tmp:
        try:
            api.competition_download_files(COMPETITION, path=tmp, quiet=False)
        except Exception as e:
            print(f"Error downloading files from Kaggle competition '{COMPETITION}'. Please make sure that your KAGGLE_API_KEY .env variable is set correctly and that you have accepted the competition rules on Kaggle.")
            raise e
        
        for zip_path in Path(tmp).glob("*.zip"):
            zipfile.ZipFile(zip_path).extractall(tmp)

        # Load each CSV into its own table, named after the file
        with sqlite3.connect(DB_PATH) as con:

            existing_tables = []
            existing = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table'", con)
            if fresh:
                print("Forcing a fresh load of the data...")
                for csv in Path(tmp).rglob("*.csv"):
                    if csv.stem in existing['name'].values:
                        con.execute(f"DROP TABLE IF EXISTS {csv.stem}")

            for csv in Path(tmp).rglob("*.csv"):
                if csv.stem in existing['name'].values:
                    existing_tables.append(csv.stem)
                    print(f"Warning: table {csv.stem} already exists in the database.")

            res = ""
            if len(existing_tables) > 0:
                print(f"WARNING: {len(existing_tables)} tables already exist in the database.")
                while True:
                    res = input("Do you wish to (o)verwrite existing tables, (s)kip existing tables, or (q)uit the loading process?: ")
                    if res.lower() == 'q':
                        print("Exiting data load process...")
                        return
                    elif res.lower() == 'o':
                        print("Existing tables will be overwritten.")
                        break
                    elif res.lower() == 's':
                        print("Existing tables will be skipped.")
                        break
                    else:
                        print(f"'{res}' is not a valid response. Please enter 'o', 's', or 'q'.")

            print("Loading data, this may take a few minutes...")
            for csv in Path(tmp).rglob("*.csv"):
                if csv.stem in existing_tables and res.lower() == 's':
                    print(f"Skipping {csv.name} as it already exists in the database.")
                    continue
                if csv.stem in existing_tables and res.lower() == 'o':
                    print(f"Overwriting {csv.name}...")
                    con.execute(f"DROP TABLE IF EXISTS {csv.stem}")
                else:
                    print(f"Loading {csv.name}...")
                with pd.read_csv(csv, chunksize=50000) as reader:
                    for chunk in reader:
                        chunk.to_sql(csv.stem, con, if_exists="append", index=False)


    print(f"Done. Database saved to {DB_PATH}")
