"""
Home page of the Streamlit website for the NFL Big Data Bowl 2027 project.

Run from the repo root:
    streamlit run visualization/app.py
"""

import altair as alt
import pandas as pd
import streamlit as st

from data import (
    BLUE,
    POS_COLORS,
    POSITION_GROUPS,
    apply_filters,
    combine_results,
    render_page,
    require_db,
    sidebar_filters,
    targets,
    with_percentiles,
)

st.set_page_config(page_title="NFL Combine Highlights", page_icon="🏈", layout="wide")
require_db()
positions, years = sidebar_filters()


def main() -> None:
    st.title("🏈 NFL Combine to Field: Key Highlights")
    st.caption(
        "A simple look at the most interesting patterns from the 2023–2025 NFL Combine and NFL play-by-play data."
    )

    df = apply_filters(with_percentiles(combine_results()), positions, years)
    if df.empty:
        st.info("No players match the current filters.")
        return

    # ---- Headline metrics ----
    forty_df = df.dropna(subset=["forty"])
    t_df = targets().merge(df[["nfl_id"]], on="nfl_id")

    # Top vs bottom athleticism draft rate
    ath = df.dropna(subset=["ngs_athleticism_score_pct"]).copy()
    labels = ["Bottom 25%", "25–50%", "50–75%", "Top 25%"]
    ath["tier"] = pd.cut(ath["ngs_athleticism_score_pct"], bins=[0, 25, 50, 75, 100], labels=labels, include_lowest=True)
    tier_draft = ath.groupby("tier", observed=False).agg(draft_rate=("drafted", "mean"), players=("nfl_id", "count")).reset_index()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Combine Players", f"{len(df):,}")

    if not forty_df.empty:
        fastest = forty_df.loc[forty_df["forty"].idxmin()]
        col2.metric("Fastest 40-Yard Dash", f"{fastest['forty']:.2f} s", f"{fastest['display_name']} ({fastest['position_group']})", delta_color="off")
    else:
        col2.metric("Fastest 40-Yard Dash", "-")

    top_rate = tier_draft.loc[tier_draft["tier"] == "Top 25%", "draft_rate"].iloc[0] if not tier_draft.empty else float("nan")
    bot_rate = tier_draft.loc[tier_draft["tier"] == "Bottom 25%", "draft_rate"].iloc[0] if not tier_draft.empty else float("nan")
    if pd.notna(top_rate) and pd.notna(bot_rate):
        col3.metric("Top 25% Athletes Drafted", f"{top_rate:.0%}", f"vs {bot_rate:.0%} for bottom 25%", delta_color="off")
    else:
        col3.metric("Top 25% Athletes Drafted", "-")

    wide_open = t_df[t_df["separation"] >= 6]
    tight = t_df[t_df["separation"] < 1]
    if not wide_open.empty and not tight.empty:
        wo_rate = (wide_open["pass_result"] == "C").mean()
        ti_rate = (tight["pass_result"] == "C").mean()
        col4.metric("Wide-Open Catch Rate (6+ yd)", f"{wo_rate:.0%}", f"vs {ti_rate:.0%} when tightly covered", delta_color="off")
    else:
        col4.metric("Pro Bowl / All-Pro Players", f"{(df['honors'] == 'Pro Bowl / All-Pro').sum()}")

    st.divider()

    # ---- Two flagship charts right on the home page ----
    left, right = st.columns(2)

    with left:
        st.subheader("Size vs Speed by Position")
        st.caption("Each dot is a player. Lighter skill players cluster at the fast end; linemen are heavier and slower.")
        size_speed = forty_df.dropna(subset=["combine_weight"])
        if size_speed.empty:
            st.info("No weight and 40-yard dash data for these filters.")
        else:
            chart = (
                alt.Chart(size_speed)
                .mark_circle(size=65, opacity=0.75, stroke="white", strokeWidth=0.8)
                .encode(
                    x=alt.X("combine_weight:Q", title="Weight (lb)", scale=alt.Scale(zero=False)),
                    y=alt.Y("forty:Q", title="40-yard dash (s)", scale=alt.Scale(zero=False)),
                    color=alt.Color(
                        "position_group:N",
                        title="Position",
                        scale=alt.Scale(domain=POSITION_GROUPS, range=[POS_COLORS[p] for p in POSITION_GROUPS]),
                        legend=alt.Legend(orient="top"),
                    ),
                    tooltip=[
                        alt.Tooltip("display_name:N", title="Player"),
                        alt.Tooltip("position_group:N", title="Position"),
                        alt.Tooltip("combine_weight:Q", title="Weight (lb)"),
                        alt.Tooltip("forty:Q", format=".2f", title="40-yd dash (s)"),
                        alt.Tooltip("draft_round:Q", title="Draft round"),
                    ],
                )
                .properties(height=360)
            )
            st.altair_chart(chart, width="stretch")

    with right:
        st.subheader("Top Athletes Get Drafted Much More Often")
        st.caption("Share of players drafted, grouped by NGS athleticism score within their position.")
        if tier_draft["players"].sum() < 8:
            st.info("Not enough players for these filters.")
        else:
            bars = (
                alt.Chart(tier_draft)
                .mark_bar(color=BLUE, cornerRadiusEnd=5)
                .encode(
                    x=alt.X("tier:N", sort=labels, title="Athleticism tier within position", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("draft_rate:Q", title="Drafted", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1.08])),
                    tooltip=[
                        alt.Tooltip("tier:N", title="Group"),
                        alt.Tooltip("draft_rate:Q", format=".0%", title="Draft rate"),
                        alt.Tooltip("players:Q", title="Players"),
                    ],
                )
            )
            text = bars.mark_text(dy=-8, fontWeight="bold").encode(
                text=alt.Text("draft_rate:Q", format=".0%")
            )
            st.altair_chart((bars + text).properties(height=360), width="stretch")

    st.divider()
    st.subheader("Explore More")
    st.markdown(
        """
- **Drill Viewer** — Watch any player's path on the NFL field during iconic combine drills (3-cone, 40-yard dash, shuttle, and more).
- **Combine to NFL** — See how athleticism connects to draft round, playing time, and Pro Bowl / All-Pro stars.
- **Route Separation** — See how getting open boosts catch rate, which routes create the most space, and the NFL's most open receivers.
- **Player Spotlight** — Look up any player's combine percentiles and NFL stats, or compare two players side by side.
- **OL Model Results** — Ryan's offensive line modeling study: how 10 Hz combine movement mechanics predict pass & run blocking far better than standard combine tests.
"""
    )


render_page("home", main)
