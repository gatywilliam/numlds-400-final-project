import sqlite3 # Importing sqlite to connect to kaggle files
import pandas as pd # Importing pandas to convert tables as dataframes
import os
from pathlib import Path

def clean(verbose=False):
    """
    Adapted from `cleaning.ipynb`. Removed all prints and cell outputs, only cleaning actions are performed with verbose messages if specified.
    """
    print(f"This script will clean the dataset with minimal verbosity. For step-by-step updates, please pass `-v/--verbose` to `main.py`.\nTo view descriptive outputs and data cleaning analysis, please see `src/cleaning.ipynb`.")
    DATA_DIR = Path(__file__).resolve().parent.parent / "data"
    with sqlite3.connect(os.path.join(DATA_DIR, "bdb2027.sqlite")) as con: # Used sqlite3 to connect to database
        existing_tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table'", con)
        if verbose:
            print("Database connection established.\n\nExisting tables:")
            print(existing_tables)  # list tables
            print()

        res = ""
        if any(s.startswith("df_") for s in existing_tables['name'].values) or "game_tracking_all" in existing_tables['name'].values:
            print("WARNING: cleaned tables already exist in the database.")
            while True:
                res = input("Do you wish to (o)verwrite existing tables or (q)uit?: ")
                if res.lower() == "q":
                    print("Exiting data cleaning process...")
                    return
                elif res.lower() == "o":
                    print("Existing tables will be overwritten.")
                    break
                else:
                    print(f"'{res}' is not a valid response. Please enter 'o' or 'q'.")

            
        # PLAYERS TABLE
        if verbose:
            print("Cleaning players table...")
        df_players = pd.read_sql("SELECT * FROM players", con) # Reading the Players database

        df_players['birth_date']=pd.to_datetime(df_players['birth_date'], format='%Y-%m-%d') # Converted the birth_date column from a str to a datetime format
        float_columns=['draft_round','draft_pick_within_round','draft_overall_pick'] #Declaring float_columns which contains columns in dataframe that are floats

        df_players[float_columns]=df_players[float_columns].astype('Int64') # Converted all float_columns to integers as draft picks are integers instead of float


        df_players['drafted']=df_players['draft_round'].notna().astype(int) # Created a drafted column that converts all draft_round picks to indicate if a player was drafted (1) or not drafted(0)

        df_players['draft_round']=df_players['draft_round'].fillna(8) #There are 7 draft rounds, so all NA values are filled as 8 indicating theey were not drafted
        df_players['draft_pick_within_round']=df_players['draft_pick_within_round'].fillna(44) #There were 43 draft picks within a round rounds, so all NA values are filled as 44 indicating they were not drafted
        df_players['draft_overall_pick']=df_players['draft_overall_pick'].fillna(300) # For draft_overall_pick, used the number 300 to indicate a player was not drafted

        # Converted the cleaned dataset to sql_db and added it to bdb2027.sqlite in dataset
        df_players.to_sql(name="df_players", con=con, if_exists="replace", index=False)
        if verbose:
            print("players table cleaned and saved to database as 'df_players'.")
        
        # COMBINE TRACKING TABLE
        if verbose:
            print("Cleaning combine_tracking table...")
        df_combine_tracking = pd.read_sql("SELECT * FROM combine_tracking", con) #Loading the combine_tracking dataset
        df_combine_tracking['time']=pd.to_datetime(df_combine_tracking['time'], format='ISO8601') # Converted the time column to datetime using an ISO8601 format from a str

        df_combine_tracking[['x', 'y', 's', 'a', 'dis', 'dir']].describe() #For the float columns aka statistics, used the describe function to check for outliers
        fast = df_combine_tracking[df_combine_tracking['s'] > 12] #Checking outlier values in the s column (player speed in yards/second) to determine why were there outliers in this column
        fast['entity_type'].value_counts() #Checking the values of the entity (player or ball) and found the high 's' column was referring to ball speed which made sense
        df_combine_tracking[df_combine_tracking['entity_type'] == 'PLAYER']['s'].max() #Checking the max player speed to determine whether there were any outliers and there were none
        df_combine_tracking.duplicated(subset=['event_id', 'entity_type', 'nfl_id', 'time']).sum() # Checking any duplicated values in these columns and there were none

        df_combine_tracking.head() # Showing the first few rows of the cleaned dataset

        # Converted the cleaned dataset to sql_db and added it to bdb2027.sqlite in dataset
        df_combine_tracking.to_sql(name="df_combine_tracking", con=con, if_exists="replace", index=False)
        if verbose:
                print("combine_tracking table cleaned and saved to database as 'df_combine_tracking'.")

        # GAMES TABLE
        if verbose:
            print("Cleaning games table...")

        df_games = pd.read_sql("SELECT * FROM games", con) # Reading the games column using read_sql


        # We found that there were 2 LA Values, LAR (LA Rams) and LA (Chargers), and replaced LA with LAC to reflect this
        df_games['home_team_abbr']=df_games['home_team_abbr'].replace("LA","LAC")
        df_games['visitor_team_abbr']=df_games['visitor_team_abbr'].replace("LA","LAC")

        # Converted the cleaned dataset to sql_db and added it to bdb2027.sqlite in dataset
        df_games.to_sql(name='df_games',con=con,if_exists="replace",index=False)

        # PLAYER CAREER SUCCESSES
        # Read the player_career_successes dataset from SQL DB
        if verbose:
            print("Cleaning player_career_successes table...")
        df_player_career_successes = pd.read_sql("SELECT * FROM player_career_successes", con)


        # Converted the cleaned dataset to sql_db and added it to bdb2027.sqlite in dataset
        df_player_career_successes.to_sql(name='df_player_career_successes',con=con,if_exists="replace",index=False)

        # COMBINE RESULTS TABLE
        # Read the combine_results dataset from SQL DB
        if verbose:
            print("Cleaning combine_results table...")
        df_combine_results = pd.read_sql("SELECT * FROM combine_results", con)

        df_combine_results=df_combine_results[df_combine_results['nfl_id'] != 56040] #Got rid of player id: 56040 from data, as he was the only player to have tons of N/A Values

        # Converted the cleaned dataset to csv and added it to processed folder in dataset
        if verbose:
            print("combine_results table cleaned and saved to database as 'df_combine_results'.")
        df_combine_results.to_sql(name='df_combine_results', con=con, if_exists="replace", index=False)

        # GAME TRACKING TABLES
        # For game_tracking, there are 3 files corresponding for each year (2023,2024, 2025), rather than
        # combine them which would have resulted in excess processing time using pd.concat, (Combined file was ~ 2 GB),
        # I decided to creaete a table called game_tracking_all combining all tables using a SQL query and executed them.

        if verbose:
            print("Cleaning game_tracking tables, this may take a moment...")

        if res == "o":
            con.execute("DROP TABLE IF EXISTS game_tracking_all")
            con.commit()
        query = """
            CREATE TABLE game_tracking_all AS
            SELECT *, 2023 AS season FROM game_tracking_2023
            UNION ALL
            SELECT *, 2024 AS season FROM game_tracking_2024
            UNION ALL
            SELECT *, 2025 AS season FROM game_tracking_2025
        """
        con.execute(query)
        con.commit()

        # For each season, we are tracking how many rows corresponding for each season aka verifying
        # accuracy and completneesess for each season, and we confirmed from the dataset on Kaggle that
        # all values here match what we found.

        pd.read_sql("""
            SELECT season, COUNT(*) AS n_rows
            FROM game_tracking_all
            GROUP BY season
        """, con)

        # Created a new sql query, where we subset certain columns. For each player (nfl_id) and season,
        # we track the player ID, how many games playede that were tracked, what their max speed was, average speed was, maximum acceleration,
        # total_distance, and distance per gamee travelled.

        df_tracking_summary_year = pd.read_sql("""
            SELECT nfl_id,
                season,
                COUNT(DISTINCT game_id)                  AS games_tracked,
                MAX(s)                                   AS max_speed,
                AVG(s)                                   AS avg_speed,
                MAX(a)                                   AS max_accel,
                SUM(dis)                                 AS total_distance,
                SUM(dis) / COUNT(DISTINCT game_id)       AS distance_per_game
            FROM game_tracking_all
            GROUP BY nfl_id, season
        """, con)

        
        df_tracking_summary = pd.read_sql("""
            SELECT nfl_id,
                season,
                COUNT(DISTINCT game_id)              AS games_tracked,
                MAX(s)                               AS max_speed,
                AVG(s)                               AS avg_speed,
                MAX(a)                               AS max_accel,
                SUM(dis)                             AS total_distance,
                SUM(dis) / COUNT(DISTINCT game_id)   AS distance_per_game
            FROM game_tracking_all
            WHERE s <= 12 AND a <= 12   -- remove physically impossible frames (tracking glitches)
            GROUP BY nfl_id, season
        """, con) # Created a new dataframe called df_tracking_summary and filtered out thesee outliers
        # with the same results and were filtered 

        if verbose:
            print("game_tracking tables cleaned and saved to database as 'game_tracking_all', 'df_tracking_summary', and 'df_tracking_summary_year'.")
        df_tracking_summary_year.to_sql(name='df_tracking_summary_year', con=con, if_exists="replace", index=False) # Converted dataframe to SQL db

        if verbose:
            print("Cleaning player_play table...")
        df_player_play= pd.read_sql("SELECT * FROM player_play", con) #Using read_sql to read in player_play file


        game_id=df_player_play['game_id'].astype(str) #Converted game_id to a str
        year=game_id.str[:4].astype(int) # Extracted the year from the game_id and converted to integer
        month=game_id.str[4:6].astype(int) # Extracted the month from the game_id and converted to integer
        df_player_play['season']=year.where(month > 2, year-1) #Using a where to define season, where if month > 2, we include the nfl game in th previous season


        # For each player and season, created a new dataframe that calculates number of plays, the total tackles for loss and the average time to pressure as well
        df_play_summary=df_player_play.groupby(['nfl_id','season']).agg(plays=('play_id', 'count',),
                                                                        tackles_for_loss=('tackle_for_loss','sum'),
                                                                        avg_time_to_pressure=('time_to_pressure','mean')).reset_index() 
        df_play_summary.duplicated(subset=['nfl_id','season']).sum() # Found no duplicate values here at all after subsetting for nfl and season
        # Converted to CSV file as df_play_summary
        df_play_summary.to_sql(name='df_play_summary', con=con, if_exists="replace", index=False) # Converted dataframe to SQL db
        if verbose:
            print("player_play table cleaned and saved to database as 'df_play_summary'.")


