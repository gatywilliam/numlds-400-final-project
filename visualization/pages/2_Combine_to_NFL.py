"""How combine athleticism and speed connect to draft position, NFL playing time, and star players."""

import altair as alt
import pandas as pd
import streamlit as st

from data import (
    BLUE,
    ORANGE,
    POS_COLORS,
    POSITION_GROUPS,
    apply_filters,
    combine_results,
    render_page,
    require_db,
    sidebar_filters,
    with_percentiles,
)

st.set_page_config(page_title="Combine to NFL", page_icon="🏈", layout="wide")
require_db()
positions, years = sidebar_filters()


def main() -> None:
    st.title("Combine to NFL")
    st.caption(
        "Do better combine athletes get drafted earlier and play more in the NFL? "
        "Here are the clearest relationships across the 2023–2025 draft classes."
    )

    df = apply_filters(with_percentiles(combine_results()), positions, years)
    if df.empty:
        st.info("No players match the current filters.")
        return

    # ---- 1. Playing time by athleticism tier + Athleticism by draft round ----
    left, right = st.columns(2)

    with left:
        st.subheader("NFL Playing Time by Athleticism Tier")
        metric_choice = st.radio(
            "Outcome",
            ["career_snaps", "career_games_started"],
            horizontal=True,
            format_func=lambda m: "Career Snaps" if m == "career_snaps" else "Games Started",
            label_visibility="collapsed",
        )
        outcome_label = "Avg career snaps" if metric_choice == "career_snaps" else "Avg games started"

        ath = df.dropna(subset=["ngs_athleticism_score_pct", metric_choice]).copy()
        labels = ["Bottom 25%", "25–50%", "50–75%", "Top 25%"]
        if len(ath) < 8:
            st.info("Not enough players for these filters.")
        else:
            ath["tier"] = pd.cut(ath["ngs_athleticism_score_pct"], bins=[0, 25, 50, 75, 100], labels=labels, include_lowest=True)
            tiers = ath.groupby("tier", observed=False).agg(avg=(metric_choice, "mean"), players=("nfl_id", "count")).reset_index()

            bars = (
                alt.Chart(tiers)
                .mark_bar(color=BLUE, cornerRadiusEnd=5)
                .encode(
                    x=alt.X("tier:N", sort=labels, title="NGS athleticism score within position", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("avg:Q", title=outcome_label),
                    tooltip=[
                        alt.Tooltip("tier:N", title="Group"),
                        alt.Tooltip("avg:Q", format=".1f", title=outcome_label),
                        alt.Tooltip("players:Q", title="Players"),
                    ],
                )
            )
            fmt = ".0f" if metric_choice == "career_snaps" else ".1f"
            text = bars.mark_text(dy=-8, fontWeight="bold").encode(text=alt.Text("avg:Q", format=fmt))
            st.altair_chart((bars + text).properties(height=340), width="stretch")

    with right:
        st.subheader("Athleticism Score by Draft Round")
        st.caption("Earlier draft picks consistently post higher NGS athleticism scores.")
        scored = df.dropna(subset=["ngs_athleticism_score", "draft_round"]).copy()
        if scored.empty:
            st.info("No drafted players with athleticism scores for these filters.")
        else:
            scored["draft_round"] = scored["draft_round"].astype(int)
            by_round = scored.groupby("draft_round", as_index=False).agg(
                avg_score=("ngs_athleticism_score", "mean"),
                players=("nfl_id", "count"),
            )
            bars = (
                alt.Chart(by_round)
                .mark_bar(color=BLUE, cornerRadiusEnd=5)
                .encode(
                    x=alt.X("draft_round:O", title="Draft round", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("avg_score:Q", title="Avg athleticism score", scale=alt.Scale(domain=[0, 92])),
                    tooltip=[
                        alt.Tooltip("draft_round:O", title="Draft round"),
                        alt.Tooltip("avg_score:Q", format=".1f", title="Avg score"),
                        alt.Tooltip("players:Q", title="Players"),
                    ],
                )
            )
            text = bars.mark_text(dy=-8, fontWeight="bold").encode(text=alt.Text("avg_score:Q", format=".1f"))
            st.altair_chart((bars + text).properties(height=340), width="stretch")

    st.divider()

    # ---- 2. Stars spotlight: Athleticism vs Career Snaps ----
    st.subheader("Athleticism vs NFL Snaps — Pro Bowl & All-Pro Stars")
    st.caption("Orange dots are Pro Bowl or All-Pro players. High athleticism helps, though some stars (like Puka Nacua) broke out anyway.")
    scatter_df = df.dropna(subset=["ngs_athleticism_score", "career_snaps"]).copy()
    if scatter_df.empty:
        st.info("Not enough data for these filters.")
    else:
        base = alt.Chart(scatter_df).encode(
            x=alt.X("ngs_athleticism_score:Q", title="NGS athleticism score", scale=alt.Scale(zero=False)),
            y=alt.Y("career_snaps:Q", title="Career NFL snaps"),
        )
        dots = base.mark_circle(size=75, stroke="white", strokeWidth=1).encode(
            color=alt.Color(
                "honors:N",
                title=None,
                scale=alt.Scale(domain=["Other players", "Pro Bowl / All-Pro"], range=[BLUE, ORANGE]),
                legend=alt.Legend(orient="top"),
            ),
            opacity=alt.condition(alt.datum.honors == "Pro Bowl / All-Pro", alt.value(1), alt.value(0.45)),
            order=alt.Order("honors:N"),
            tooltip=[
                alt.Tooltip("display_name:N", title="Player"),
                alt.Tooltip("position_group:N", title="Position"),
                alt.Tooltip("draft_round:Q", title="Draft round"),
                alt.Tooltip("ngs_athleticism_score:Q", title="Athleticism score"),
                alt.Tooltip("career_snaps:Q", format=",", title="Career snaps"),
                alt.Tooltip("honors:N", title="Honors"),
            ],
        )
        stars_only = scatter_df[scatter_df["honors"] == "Pro Bowl / All-Pro"]
        star_labels = (
            alt.Chart(stars_only)
            .mark_text(align="left", dx=7, dy=-4, fontSize=11, fontWeight="bold", color=ORANGE)
            .encode(
                x="ngs_athleticism_score:Q",
                y="career_snaps:Q",
                text="display_name:N",
            )
        )
        st.altair_chart((dots + star_labels).properties(height=420), width="stretch")

    st.divider()

    # ---- 3. 40-yard dash by position ----
    st.subheader("40-Yard Dash Speed by Position")
    st.caption("Each dot is one player (left = faster). Hover any dot to see the player.")
    forty = df.dropna(subset=["forty"])
    if forty.empty:
        st.info("No 40-yard dash times for these filters.")
    else:
        order = forty.groupby("position_group")["forty"].median().sort_values().index.tolist()
        strip = (
            alt.Chart(forty)
            .mark_circle(size=65, opacity=0.75, stroke="white", strokeWidth=0.8)
            .encode(
                x=alt.X("forty:Q", title="40-yard dash (seconds)", scale=alt.Scale(zero=False)),
                y=alt.Y("position_group:N", sort=order, title=None),
                yOffset="jitter:Q",
                color=alt.Color(
                    "position_group:N",
                    scale=alt.Scale(domain=POSITION_GROUPS, range=[POS_COLORS[p] for p in POSITION_GROUPS]),
                    legend=None,
                ),
                tooltip=[
                    alt.Tooltip("display_name:N", title="Player"),
                    alt.Tooltip("nfl_position:N", title="Position"),
                    alt.Tooltip("forty:Q", format=".2f", title="40-yd dash (s)"),
                    alt.Tooltip("combine_weight:Q", title="Weight (lb)"),
                    alt.Tooltip("draft_round:Q", title="Draft round"),
                ],
            )
            .transform_calculate(jitter="random()")
            .properties(height=max(160, 52 * len(order)))
        )
        st.altair_chart(strip, width="stretch")


render_page("combine_to_nfl", main)
