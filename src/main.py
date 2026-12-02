import subprocess
import sys
from utils import clean, load
from pathlib import Path
import argparse
import os

argument_parser = argparse.ArgumentParser(description="Load and clean NFL Big Data Bowl 2027 data.")
argument_parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output for the cleaning process.")
argument_parser.add_argument("-f", "--fresh", action="store_true", help="Force a fresh load and cleaning of the data, even if the database already exists.")
argument_parser.add_argument("-a", "--app", action="store_true", help="Skip straight to launching the Streamlit app, do not load or clean data.")
args = argument_parser.parse_args()

def main():
    run_setup = False
    db_path = Path(__file__).resolve().parent.parent / "data" / "bdb2027.sqlite"
    if not args.app:
        if not db_path.exists():
            run_setup = True
            print("Loading data, this may take a few minutes...")
            load.load()
        elif args.fresh:
            run_setup = True
            print("Forcing a fresh load and cleaning of the data, this may take a few minutes...")
            load.load()
        else:
            res = input(f"Database already exists at {db_path}. Do you wish to proceed with loading process anyways? (y/n): ")
            while True:
                if res.lower() == 'n':
                    print("Skipping data loading process...")
                    break
                elif res.lower() == 'y':
                    print("Proceeding with data load process...")
                    break
                else:
                    res = input(f"Invalid input '{res}'. Please enter 'y' or 'n'.")

        if run_setup:
            clean.clean(verbose=args.verbose)
        else:
            res = input("Do you wish to re-run the data cleaning process? (y/n): ")
            while True:
                if res.lower() == 'n':
                    print("Skipping data cleaning process...")
                    break
                elif res.lower() == 'y':
                    print("Proceeding with data cleaning process...")
                    clean.clean(verbose=args.verbose)
                    break
                else:
                    res = input(f"Invalid input '{res}'. Please enter 'y' or 'n'.")
        print(f"Data loading and cleaning process completed. Database is available at {db_path}.\n")

    print("Launching Streamlit app at localhost:8501...")
    viz_path = Path(__file__).resolve().parent.parent / "visualization"
    subprocess.run([sys.executable, "-m", "streamlit", "run", f"{os.path.join(viz_path, 'app')}.py"])


if __name__ == "__main__":
    main()