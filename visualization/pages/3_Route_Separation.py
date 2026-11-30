"""How getting open boosts catch rate, which routes create space, and the NFL's most open receivers."""

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from data import (
    BLUE,
    POS_COLORS,
    apply_filters,
    combine_results,
    render_page,
    require_db,
    sidebar_filters,
    targets,
)

st.set_page_config(page_title="Route Separation", page_icon="🏈", layout="wide")
require_db()
_, years = sidebar_filters(show_position=False)


def main() -> None:
    st.title("Route Separation")
    st.caption(
        "Separation = yards between the receiver and the nearest defender when the pass is thrown (targeted plays only)."
    )

    pos_filter = st.radio(
        "Receivers",
        ["All", "WR", "TE"],
        horizontal=True,
        format_func=lambda p: {"All": "All Receivers (WR & TE)", "WR": "Wide Receivers (WR)", "TE": "Tight Ends (TE)"}[p],
        label_visibility="collapsed",
    )
    receiver_groups = ["WR", "TE"] if pos_filter == "All" else [pos_filter]

    players = apply_filters(combine_results(), receiver_groups, years)
    t = targets().merge(players[["nfl_id", "display_name", "position_group"]], on="nfl_id")
    if t.empty:
        st.info("No targets match the current filters.")
        return

    # ---- 1. Catch rate by separation & Separation by route ----
    left, right = st.columns(2)

    with left:
        st.subheader("Being Open Dramatically Boosts Catch Rate")
        st.caption("Catch rate climbs from ~27% in tight coverage to ~84% when wide open.")
        bins = [0, 1, 2, 3, 4, 5, 6, np.inf]
        labels = ["0–1", "1–2", "2–3", "3–4", "4–5", "5–6", "6+"]
        t["sep_bin"] = pd.cut(t["separation"], bins=bins, labels=labels, right=False)
        catch = (
            t.groupby("sep_bin", observed=False)
            .agg(catch_rate=("pass_result", lambda s: (s == "C").mean()), targets=("nfl_id", "count"))
            .reset_index()
        )
        bars = (
            alt.Chart(catch)
            .mark_bar(color=BLUE, cornerRadiusEnd=5)
            .encode(
                x=alt.X("sep_bin:N", sort=labels, title="Separation at throw (yards)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("catch_rate:Q", title="Catch rate", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1.0])),
                tooltip=[
                    alt.Tooltip("sep_bin:N", title="Separation (yd)"),
                    alt.Tooltip("catch_rate:Q", format=".0%", title="Catch rate"),
                    alt.Tooltip("targets:Q", format=",", title="Targets"),
                ],
            )
        )
        text = bars.mark_text(dy=-8, fontWeight="bold").encode(text=alt.Text("catch_rate:Q", format=".0%"))
        st.altair_chart((bars + text).properties(height=360), width="stretch")

    with right:
        st.subheader("Which Routes Create the Most Space?")
        st.caption("Average separation on major NFL routes (routes with 50+ targets).")
        by_route = (
            t.dropna(subset=["route_ran"])
            .groupby("route_ran", as_index=False)
            .agg(
                separation=("separation", "mean"),
                catch_rate=("pass_result", lambda s: (s == "C").mean()),
                targets=("nfl_id", "count"),
            )
        )
        major = by_route[by_route["targets"] >= 50]
        if major.empty:
            major = by_route
        major = major.copy()
        major["route_label"] = major["route_ran"].str.title()

        bars = (
            alt.Chart(major)
            .mark_bar(color=BLUE, cornerRadiusEnd=4)
            .encode(
                x=alt.X("separation:Q", title="Average separation (yards)", scale=alt.Scale(domain=[0, max(7.0, major["separation"].max() + 0.8)])),
                y=alt.Y("route_label:N", sort="-x", title=None),
                tooltip=[
                    alt.Tooltip("route_label:N", title="Route"),
                    alt.Tooltip("separation:Q", format=".2f", title="Avg separation (yd)"),
                    alt.Tooltip("catch_rate:Q", format=".0%", title="Catch rate"),
                    alt.Tooltip("targets:Q", format=",", title="Targets"),
                ],
            )
        )
        text = bars.mark_text(align="left", dx=5, fontSize=11).encode(
            text=alt.Text("separation:Q", format=".1f")
        )
        st.altair_chart((bars + text).properties(height=360), width="stretch")

    st.divider()

    # ---- 2. Most open & reliable receivers ----
    st.subheader("Separation vs Catch Rate by Receiver")
    min_targets = 40 if len(years) > 1 else 20
    per_player = (
        t.groupby(["nfl_id", "display_name", "position_group"], as_index=False)
        .agg(
            avg_separation=("separation", "mean"),
            catch_rate=("pass_result", lambda s: (s == "C").mean()),
            rec_yards=("rec_yards", "sum"),
            targets=("separation", "count"),
        )
    )
    qualified = per_player[per_player["targets"] >= min_targets].copy()

    if len(qualified) < 5:
        st.info("Not enough receivers with enough targets for the current filters.")
    else:
        st.caption(
            f"Receivers with at least {min_targets} targets ({len(qualified)} players). "
            "Dot size reflects receiving yards; the top yards leaders are labeled."
        )
        dots = (
            alt.Chart(qualified)
            .mark_circle(opacity=0.75, stroke="white", strokeWidth=1)
            .encode(
                x=alt.X("avg_separation:Q", title="Average separation (yards)", scale=alt.Scale(zero=False)),
                y=alt.Y("catch_rate:Q", title="Catch rate", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
                size=alt.Size("rec_yards:Q", title="Receiving yards", scale=alt.Scale(range=[50, 400]), legend=None),
                color=alt.Color(
                    "position_group:N",
                    title="Position",
                    scale=alt.Scale(domain=["WR", "TE"], range=[POS_COLORS["WR"], POS_COLORS["TE"]]),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=[
                    alt.Tooltip("display_name:N", title="Player"),
                    alt.Tooltip("position_group:N", title="Position"),
                    alt.Tooltip("avg_separation:Q", format=".2f", title="Avg separation (yd)"),
                    alt.Tooltip("catch_rate:Q", format=".0%", title="Catch rate"),
                    alt.Tooltip("targets:Q", title="Targets"),
                    alt.Tooltip("rec_yards:Q", format=",.0f", title="Receiving yards"),
                ],
            )
        )
        top_labeled = qualified.nlargest(8, "rec_yards")
        labels_chart = (
            alt.Chart(top_labeled)
            .mark_text(align="left", dx=9, dy=-4, fontSize=11, fontWeight="bold")
            .encode(x="avg_separation:Q", y="catch_rate:Q", text="display_name:N")
        )
        st.altair_chart((dots + labels_chart).properties(height=400), width="stretch")

        st.subheader("Top 10 Most Open Receivers")
        top10 = qualified.sort_values("avg_separation", ascending=False).head(10).copy()
        top10["catch_rate_pct"] = (top10["catch_rate"] * 100).round(1)
        top10["avg_separation"] = top10["avg_separation"].round(2)
        top10["rec_yards"] = top10["rec_yards"].astype(int)
        st.dataframe(
            top10[["display_name", "position_group", "targets", "avg_separation", "catch_rate_pct", "rec_yards"]].rename(
                columns={
                    "display_name": "Player",
                    "position_group": "Pos",
                    "targets": "Targets",
                    "avg_separation": "Avg Separation (yd)",
                    "catch_rate_pct": "Catch Rate (%)",
                    "rec_yards": "Receiving Yards",
                }
            ),
            hide_index=True,
            width="stretch",
        )


render_page("route_separation", main)
