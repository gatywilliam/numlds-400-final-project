"""Offensive line combine movement modeling results (from src/eda_ol/ol_eda.ipynb) and live pass-protection grades."""

import base64
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from data import BLUE, GRAY, ORANGE, TEAL, query, render_page, require_db, sidebar_filters

st.set_page_config(page_title="OL Model Results", page_icon="🏈", layout="wide")
require_db()
_, years = sidebar_filters(show_position=False)

NB_PATH = Path(__file__).resolve().parent.parent.parent / "src" / "eda_ol" / "ol_eda.ipynb"


@st.cache_data
def load_notebook_figures() -> dict[str, bytes]:
    """Extract saved PNG figures from Ryan's OL EDA notebook by stable source keywords."""
    if not NB_PATH.exists():
        return {}
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    targets = {
        "model_comparison": "Held-out rank correlation by model",
        "top_features": "Most frequently selected features in the top-12 model",
        "drop_mechanics": "Pass-rush drop path",
        "kick_matching": "Matched arrivals near kick apex",
        "wave_accel": "Wave accel away from coach",
        "ten_drills": "DRILL_TITLES",
    }
    figs: dict[str, bytes] = {}
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        src = "".join(cell.get("source", []))
        for key, marker in targets.items():
            if key in figs or marker not in src:
                continue
            for out in cell.get("outputs", []):
                png_b64 = out.get("data", {}).get("image/png")
                if png_b64:
                    raw = "".join(png_b64) if isinstance(png_b64, list) else png_b64
                    figs[key] = base64.b64decode(raw)
                    break
    return figs


@st.cache_data
def ol_pass_protection() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute Empirical Bayes shrunk OL pass-protection grades live from bdb2027.sqlite."""
    ol = query(
        """
        SELECT p.nfl_id, p.display_name, p.nfl_position AS pos, p.college_name,
               p.draft_round, c.draft_year, c.ngs_athleticism_score
        FROM players p
        JOIN combine_results c USING (nfl_id)
        WHERE p.nfl_position IN ('T', 'G', 'C')
        """
    ).set_index("nfl_id")

    ids = ", ".join(map(str, ol.index))
    blocks = query(
        f"""
        SELECT pp.nfl_id, pp.lined_up_position AS spot, g.season_type AS game_type,
               100.0 * pp.peak_pressure_probability_allowed AS pressure
        FROM player_play pp
        JOIN games g USING (game_id)
        WHERE pp.lined_up_position IN ('T', 'G', 'C')
          AND pp.nfl_id IN ({ids})
          AND pp.peak_pressure_probability_allowed IS NOT NULL
        """
    )

    by_ctx = (
        blocks.pivot_table(index="spot", columns="game_type", values="pressure", aggfunc="mean")
        .reindex(index=["C", "G", "T"], columns=["PRE", "REG", "POST"])
    )
    by_ctx["All"] = blocks.groupby("spot")["pressure"].mean()
    by_ctx = by_ctx.round(1).reset_index().rename(
        columns={"spot": "Position", "PRE": "Preseason (%)", "REG": "Regular Season (%)", "POST": "Playoffs (%)", "All": "Overall (%)"}
    )

    # Empirical Bayes shrinkage toward position x game_type mean (matches src/eda_ol/ol_eda.ipynb)
    blocks["saved"] = blocks.groupby(["spot", "game_type"])["pressure"].transform("mean") - blocks["pressure"]
    g = blocks["saved"].groupby(blocks["nfl_id"])
    total, n = g.sum(), g.size()
    noise = g.var().mean()
    raw_avg = (total / n)[n >= 10]
    spread = max(raw_avg.var(ddof=0) - (noise / n[n >= 10]).mean(), 0.05 * raw_avg.var(ddof=0))
    k = noise / spread

    ol["pass_pro_pts_saved"] = (total + k * total.sum() / n.sum()) / (n + k)
    ol["pass_blocks"] = n
    ol = ol.dropna(subset=["pass_pro_pts_saved"]).reset_index()
    return ol, by_ctx


def main() -> None:
    st.title("OL Combine Movement & Blocking Model")
    st.caption(
        "Results from the team's Offensive Line modeling study (`src/eda_ol/ol_eda.ipynb`): "
        "standard combine numbers predict playing time, while 10 Hz movement mechanics predict actual NFL blocking quality."
    )

    # ---- Headline KPI Cards ----
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Pass Protection Model", "r = +0.45", "vs +0.08 base combine", delta_color="off")
    c2.metric("Run Blocking Model", "r = +0.43", "vs -0.05 base combine", delta_color="off")
    c3.metric("Overall Blocking Model", "r = +0.59", "vs -0.03 base combine", delta_color="off")
    c4.metric("Top vs Bottom Third Gap", "+1.8 pts/block", "pass · +3.3 pts run success", delta_color="off")

    st.divider()

    # ---- 1. Core Findings: Base vs Movement + Feature Engineering Lift ----
    left, right = st.columns(2)

    with left:
        st.subheader("Base Combine Tests vs 10 Hz Movement Model")
        st.caption(
            "Held-out Spearman rank correlation (50 × 5-fold CV). Standard tests rank playing time (+0.60) but not blocking quality; "
            "the top-12 movement model flips that."
        )
        model_df = pd.DataFrame(
            [
                {"Target": "Pass protection", "Model": "Base combine & college", "r": 0.08},
                {"Target": "Pass protection", "Model": "Top 12 movement features", "r": 0.45},
                {"Target": "Run blocking", "Model": "Base combine & college", "r": -0.05},
                {"Target": "Run blocking", "Model": "Top 12 movement features", "r": 0.43},
                {"Target": "Overall blocking", "Model": "Base combine & college", "r": -0.03},
                {"Target": "Overall blocking", "Model": "Top 12 movement features", "r": 0.59},
                {"Target": "Playing time", "Model": "Base combine & college", "r": 0.60},
                {"Target": "Playing time", "Model": "Top 12 movement features", "r": 0.14},
            ]
        )
        target_order = ["Pass protection", "Run blocking", "Overall blocking", "Playing time"]
        bars = (
            alt.Chart(model_df)
            .mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("Target:N", sort=target_order, title=None, axis=alt.Axis(labelAngle=0)),
                xOffset=alt.XOffset("Model:N", sort=["Base combine & college", "Top 12 movement features"]),
                y=alt.Y("r:Q", title="Held-out rank correlation (r)", scale=alt.Scale(domain=[-0.15, 0.72])),
                color=alt.Color(
                    "Model:N",
                    title=None,
                    scale=alt.Scale(domain=["Base combine & college", "Top 12 movement features"], range=[GRAY, BLUE]),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=["Target", "Model", alt.Tooltip("r:Q", format="+.2f", title="Held-out r")],
            )
        )
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#888", strokeWidth=1).encode(y="y:Q")
        st.altair_chart((bars + zero).properties(height=340), width="stretch")

    with right:
        st.subheader("Lift From Custom Movement Features")
        st.caption(
            "Adding two engineered features (step-matched kick exit & wave sustained acceleration) to 10 standard drill features."
        )
        lift_df = pd.DataFrame(
            [
                {"Feature Set": "10 standard drill features", "Grade": "Pass protection", "r": 0.15},
                {"Feature Set": "+ Kick exit", "Grade": "Pass protection", "r": 0.32},
                {"Feature Set": "+ Sustained accel", "Grade": "Pass protection", "r": 0.15},
                {"Feature Set": "+ Both derived features", "Grade": "Pass protection", "r": 0.31},
                {"Feature Set": "10 standard drill features", "Grade": "Run blocking", "r": 0.25},
                {"Feature Set": "+ Kick exit", "Grade": "Run blocking", "r": 0.23},
                {"Feature Set": "+ Sustained accel", "Grade": "Run blocking", "r": 0.40},
                {"Feature Set": "+ Both derived features", "Grade": "Run blocking", "r": 0.39},
                {"Feature Set": "10 standard drill features", "Grade": "Overall", "r": 0.37},
                {"Feature Set": "+ Kick exit", "Grade": "Overall", "r": 0.42},
                {"Feature Set": "+ Sustained accel", "Grade": "Overall", "r": 0.44},
                {"Feature Set": "+ Both derived features", "Grade": "Overall", "r": 0.47},
            ]
        )
        set_order = ["10 standard drill features", "+ Kick exit", "+ Sustained accel", "+ Both derived features"]
        chart = (
            alt.Chart(lift_df)
            .mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("Feature Set:N", sort=set_order, title=None, axis=alt.Axis(labelAngle=-12)),
                xOffset=alt.XOffset("Grade:N", sort=["Pass protection", "Run blocking", "Overall"]),
                y=alt.Y("r:Q", title="Held-out rank correlation (r)", scale=alt.Scale(domain=[0, 0.55])),
                color=alt.Color(
                    "Grade:N",
                    title=None,
                    scale=alt.Scale(domain=["Pass protection", "Run blocking", "Overall"], range=[BLUE, TEAL, ORANGE]),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=["Feature Set", "Grade", alt.Tooltip("r:Q", format="+.2f", title="Held-out r")],
            )
            .properties(height=340)
        )
        st.altair_chart(chart, width="stretch")

    st.divider()

    # ---- 2. Notebook Figures from src/eda_ol/ol_eda.ipynb ----
    st.subheader("Key Plots From the OL Modeling Study")
    figs = load_notebook_figures()
    if figs:
        tab1, tab2, tab3, tab4 = st.tabs(
            ["Model Comparison (CV)", "Top-12 Selected Features", "Key Drill Mechanics", "All 10 OL Drills"]
        )
        with tab1:
            if "model_comparison" in figs:
                st.image(figs["model_comparison"], width="stretch")
            summary = pd.DataFrame(
                [
                    {"Grade": "Pass protection", "Linemen (n)": 120, "Base r [90% CI]": "+0.08 [-0.05, +0.21]",
                     "Top-12 Movement r [90% CI]": "+0.45 [+0.34, +0.55]", "Top vs Bottom Third": "1.8 pressure prob pts/block (1.1 sd)"},
                    {"Grade": "Run blocking", "Linemen (n)": 75, "Base r [90% CI]": "-0.05 [-0.21, +0.11]",
                     "Top-12 Movement r [90% CI]": "+0.43 [+0.27, +0.57]", "Top vs Bottom Third": "3.3 success-rate pts (1.1 sd)"},
                    {"Grade": "Overall blocking", "Linemen (n)": 75, "Base r [90% CI]": "-0.03 [-0.19, +0.12]",
                     "Top-12 Movement r [90% CI]": "+0.59 [+0.45, +0.68]", "Top vs Bottom Third": "1.4 sd"},
                ]
            )
            st.dataframe(summary, hide_index=True, width="stretch")

        with tab2:
            st.caption("Which combine movement features the top-12 ridge model selects most consistently across 250 CV folds.")
            if "top_features" in figs:
                st.image(figs["top_features"], width="stretch")

        with tab3:
            st.caption("The two key mechanics driving the model: redirecting out of the kick-slide (Pass-Rush Drop) and sustained acceleration (Five-Yard Wave).")
            if "drop_mechanics" in figs:
                st.image(figs["drop_mechanics"], caption="Pass-rush drop segmentation: kick-slide, set, and retreat.", width="stretch")
            if "kick_matching" in figs:
                st.image(figs["kick_matching"], caption="Step-matched kick apex comparison (lifts solo pass protection r from +0.22 to +0.32).", width="stretch")
            if "wave_accel" in figs:
                st.image(figs["wave_accel"], caption="Five-yard wave sustained acceleration away from the coach (solo run blocking r = +0.41).", width="stretch")

        with tab4:
            st.caption("10 Hz tracking trajectories across all 10 Combine drills evaluated for offensive linemen.")
            if "ten_drills" in figs:
                st.image(figs["ten_drills"], width="stretch")
    else:
        st.info("Notebook figures not found at `src/eda_ol/ol_eda.ipynb`.")

    st.divider()

    # ---- 3. Live Pass-Protection Grades from SQLite ----
    st.subheader("Live NFL Pass-Protection Leaderboard (2023–2025 OL)")
    st.caption(
        "Computed directly from `bdb2027.sqlite`: peak pressure probability points saved per block vs. the average for the same position and game type (Empirical Bayes shrunk)."
    )

    ol_grades, by_ctx = ol_pass_protection()
    ol_filtered = ol_grades[ol_grades["draft_year"].isin(years)].copy()

    spot_choice = st.radio(
        "OL Position",
        ["All", "T", "G", "C"],
        horizontal=True,
        format_func=lambda p: {"All": "All OL (T, G, C)", "T": "Tackles (T)", "G": "Guards (G)", "C": "Centers (C)"}[p],
        label_visibility="collapsed",
    )
    if spot_choice != "All":
        ol_filtered = ol_filtered[ol_filtered["pos"] == spot_choice]

    if ol_filtered.empty:
        st.info("No offensive linemen match the current filters.")
    else:
        top15 = ol_filtered.sort_values("pass_pro_pts_saved", ascending=False).head(15).copy()
        top15["label"] = top15["display_name"] + " (" + top15["pos"] + ", " + top15["draft_year"].astype(str) + ")"
        x_max = max(5.0, float(top15["pass_pro_pts_saved"].max()) + 0.7)

        c_left, c_right = st.columns([3, 2])
        with c_left:
            bars = (
                alt.Chart(top15)
                .mark_bar(color=BLUE, cornerRadiusEnd=4)
                .encode(
                    x=alt.X(
                        "pass_pro_pts_saved:Q",
                        title="Pressure probability pts saved per block (higher = better)",
                        scale=alt.Scale(domain=[0, x_max]),
                    ),
                    y=alt.Y("label:N", sort="-x", title=None),
                    tooltip=[
                        alt.Tooltip("display_name:N", title="Player"),
                        alt.Tooltip("pos:N", title="Position"),
                        alt.Tooltip("draft_year:O", title="Combine class"),
                        alt.Tooltip("draft_round:Q", title="Draft round"),
                        alt.Tooltip("pass_blocks:Q", format=",.0f", title="Pass blocks"),
                        alt.Tooltip("pass_pro_pts_saved:Q", format="+.2f", title="Pts saved / block"),
                    ],
                )
            )
            labels = bars.mark_text(align="left", dx=5, fontSize=11).encode(
                text=alt.Text("pass_pro_pts_saved:Q", format="+.2f")
            )
            st.altair_chart((bars + labels).properties(height=420), width="stretch")

        with c_right:
            st.markdown("**Why position & game-type adjustment matters**")
            st.caption("Mean peak pressure probability allowed (%) across 57,465 pass blocks:")
            st.dataframe(by_ctx, hide_index=True, width="stretch")
            st.caption(
                "Tackles face edge rushers in open space (~8 pts more pressure than centers), and preseason games allow ~4 pts less pressure than regular season."
            )


render_page("ol_model_results", main)
