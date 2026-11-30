# numlds-400-final-project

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

## 2. Get Kaggle access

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

## 3. Download the data and build the database

### Loading the data
From the repo root:
```bash
python src/load_data.py
```
This downloads the competition files from Kaggle, loads each CSV into its own table in `data/bdb2027.sqlite` using chunked processing to avoid overwhelming memory, and then deletes the downloaded files, so only the database is kept. Each table is named after its CSV file. The `data/` folder is gitignored.

### Extracting the Data

To extract the data into usable tables, open the notebook `src/cleaning.ipynb` in your notebook editor of choice (preferably VSCode as suggested above) and run all of the cells. This will prepare the data for engineering and analysis. The following four steps are used for every table:

1. Read the relevant table from `data/bdb2027.sqlite`
2. Fix all inconsistent datatypes (e.g., `datetimes`, `ints`, etc.)
3. Find `NaN` values, outliers, and duplicates. Duplicates are generally dropped, with `NaN` values being treated differently based on their situation:
    - An entire row of `NaN` values will be dropped.
    - `NaN` values in understandable places are kept. For example, in the table created for `player_play.csv`, it is acceptable for a player on defense to have a `NaN` value in the `route_ran` field, since that field is actually not applicable to them and the value should represent that.
4. Save the data to a new SQLite table, named `df_<original_table_name>` to distinguish it from its raw counterpart.

In this step, all three `game_tracking_20XX` tables are combined into a single `df_game_tracking_all` for the sake of ease during feature engineering and data analysis.  

_Note: It is highly recommended to run the notebook in an interactive environment in order to display outputs describing the steps taken and verify that everything has worked correctly. However, executing `jupyter nbconvert --to notebook --execute src/cleaning.ipynb` in the terminal should run the notebook as a script instead._

### Summary DAG
The Directed Acyclic Graph showing the full data process: 
![DAG](DAG/project_dag.png)

## 4. Analyzing the Data -- Offensive Line Combine Performance vs. NFL Production

To view the feature engineering, data analysis, and data modeling pipeline, open the notebook `src/eda_ol/ol_eda.ipynb`. This notebook shows a step-by-step process of selecting and engineering the features relevant to the Offensive Line, exploring said features, and using them to model potential relationships between performance at the NFL Combine and their performance during NFL games.

### Findings Summary
To quickly summarize our findings, the tracking data for offensive linement can be tough to interpret without tracking data for opposing defenders. However, within the data we do have available, their change-of-direction mechanics during the Combine's Wave Drill had a strong correlation with their exit during a kick slide. Further analysis using an expanded dataset (e.g., the 2023 Big Data Bowl dataset) is expected to improve these results.

## 5. Running the Dashboard

To run the interactive dashboard, simply run `streamlit run visualization/app.py` from the root directory. The dashboard shows results of the above analysis, visualizes player movement data during drills, and provides analysis of different sets of fields. Each of the different interactive sections allows a user to filter for different players, drills, draft years, and more.
