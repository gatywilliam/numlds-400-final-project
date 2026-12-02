# Northwestern MLDS 400 Final Project

Our project for the [NFL Big Data Bowl 2027](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027).


## 1. Clone the repo and create a virtual environment

```bash
git clone https://github.com/gatywilliam/numlds-400-final-project.git
cd numlds-400-final-project
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Activate the venv (`source .venv/bin/activate`) every time you open a new terminal. Run `deactivate` to leave it.

**Notebooks:** open a `.ipynb` file, click **Select Kernel** (top right in VS Code), and choose the `.venv` Python. If the notebook can't import packages, it's on the wrong kernel.

## 2. Get Kaggle Access

1. Sign in to Kaggle and **accept the competition rules** on the [rules page](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/rules). The download fails with "403 Forbidden" until you do.
2. Go to [kaggle.com/settings/api](https://www.kaggle.com/settings/api) and click **Generate New Token**.
3. Copy the example env file and paste your token into it:

```bash
cp .env.example .env
```

```
KAGGLE_API_TOKEN=your-token-here
```

`.env` is gitignored. _Never_ commit your token.

## 3. Running the Pipeline and Dashboard

The entire pipeline can be run from start to finish by running: 
```bash
python src/main.py
```
from the repository's root directory. This will:
1. Download the competition files from Kaggle, load each CSV into its own table in `data/bdb2027.sqlite` using chunked processing to avoid overwhelming memory, and then delets the downloaded files, so only the database is kept. Each table is named after its CSV file. The `data/` folder is gitignored. **This step is likely to take a few minutes.**
2. Extract the data into usable tables, each following the four steps below. To see the full process of exploring the data and determining what needs to be cleaned, please see [cleaning.pdf](assets/cleaning.pdf). _Do not_ run `src/cleaning.ipynb` as well as `main.py`, as it will perform duplicate operations and encounter problems. 
    1. Read the relevant table from `data/bdb2027.sqlite`
    2. Fix all inconsistent datatypes (e.g., `datetimes`, `ints`, etc.)
    3. Find `NaN` values, outliers, and duplicates. Duplicates are generally dropped, with `NaN` values being treated differently based on their situation:
        - An entire row of `NaN` values will be dropped.
        - `NaN` values in understandable places are kept. For example, in the table created for `player_play.csv`, it is acceptable for a player on defense to have a `NaN` value in the `route_ran` field, since that field is actually not applicable to them and the value should represent that.
    4. Save the data to a new SQLite table, named `df_<original_table_name>` to distinguish it from its raw counterpart.
3. Launch the Streamlit visualization dashboard, which can be accessed at the address `localhost:8501` in a browser. The dashboard show will show results of the Offensive Line analysis (more details below), visualizes player movement data during drills, and provides analysis of different sets of fields. Each of the different interactive sections allows a user to filter for different players, drills, draft years, and more. The Streamlit app can be closed by pressing `Ctrl+C` in the terminal where `main.py` was run.

There are three command line flags that `main.py` can interpret:
- `-v` or `--verbose`: This enables verbose outputs during the cleaning process.
- `-f` or `--fresh`: This will force a fresh loading and cleaning of the data, skipping the relevant prompts. This is redundant for the initial run.
- `-a` or `--app`: This will skip directly to the Streamlit app without loading or cleaning the data. For every subsequent run after the first, it is heavily advised to pass this flag, as it will skip the prompts asking if the user wishes to reload the data or overwrite existing tables.

## 4. Analyzing the Data

### Offensive Line Combine Performance vs. NFL Production
To view the feature engineering, data analysis, and data modeling pipeline, please see [ol_eda.pdf](assets/ol_eda.pdf). This notebook shows a step-by-step process of selecting and engineering the features relevant to the Offensive Line, exploring said features, and using them to model potential relationships between performance at the NFL Combine and their performance during NFL games.

#### Findings Summary
To quickly summarize our initial findings, the tracking data for offensive linement can be tough to interpret without tracking data for opposing defenders. However, within the data we do have available, their change-of-direction mechanics during the Combine's Wave Drill had a strong correlation with their exit during a kick slide. Further analysis using an expanded dataset (e.g., the 2023 Big Data Bowl dataset) is expected to improve these results.

### Wide Receiver & Tight End Combine Performance vs. NFL Production
This work is currently incomplete and _has not_ been merged to main. The findings have lead to no substantive conclusions at this time, although analysis is ongoing for a potential Big Data Bowl submission.

## Summary DAG
The Directed Acyclic Graph showing the full data process: 
![DAG](DAG/project_dag.png)


## Contributors
Adam Cooper ([@ajcoop03](https://github.com/ajcoop03)), William Gaty ([@gatywilliam](https://github.com/gatywilliam)), Vojtech Naar ([@vojtechnaar](https://github.com/vojtechnaar)), Ryan Parks ([@rhparks34](https://github.com/rhparks34)), and Ananth Venkatachalam ([@Ananthv5](https://github.com/Ananthv5))
