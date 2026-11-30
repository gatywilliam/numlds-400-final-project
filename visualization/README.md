# Visualization website

A streamlined Streamlit website highlighting the most interesting findings from the NFL Big Data Bowl 2027 data.

## Run

From the repo root, with the venv active and the database built (`python src/load_data.py`):

```bash
pip install -r requirements.txt
streamlit run visualization/app.py
```

It opens at http://localhost:8501.

## Pages

| File | Page |
|---|---|
| `app.py` | **Key Highlights**: headline stats, size vs speed by position, and athleticism vs draft rate |
| `pages/1_Drill_Viewer.py` | **Drill Viewer**: field path plot for iconic combine drills, speed over time, and top-10 fastest leaderboard |
| `pages/2_Combine_to_NFL.py` | **Combine to NFL**: playing time by athleticism tier, athleticism by draft round, Pro Bowl / All-Pro stars, and 40-yard dash by position |
| `pages/3_Route_Separation.py` | **Route Separation**: catch rate by separation, separation by route, and most open receivers |
| `pages/4_Player_Spotlight.py` | **Player Spotlight**: look up any player's combine percentiles and NFL stats, or compare two players |
| `pages/5_OL_Model_Results.py` | **OL Model Results**: offensive line 10 Hz combine movement model vs. baseline, key notebook figures, and live NFL pass-protection grades |

Simple sidebar filters (position and draft year) apply across pages.

Shared code:

- `data.py`: cached SQLite queries, color palette, featured drills, and sidebar filters.
- `field.py`: NFL field drawing and drill path plot, adapted from `src/local_eda_wgaty.ipynb`.
