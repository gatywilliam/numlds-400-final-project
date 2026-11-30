"""Look up one player's combine percentiles and NFL stats, or compare two players side by side."""

import altair as alt
import pandas as pd
import streamlit as st

from data import (
    BLUE,
    DRILLS,
    ORANGE,
    apply_filters,
    combine_results,
    nfl_production,
    render_page,
    require_db,
    sidebar_filters,
    with_percentiles,
)

st.set_page_config(page_title="Player Spotlight", page_icon="🏈", layout="wide")
require_db()
positions, years = sidebar_filters()


def main() -> None:
    st.title("Player Spotlight")
    st.caption("See how any player tested compared with others at their position, plus their NFL stats.")

    everyone = with_percentiles(combine_results())
    listed = apply_filters(everyone, positions, years).copy()
    if listed.empty:
        st.info("No players match the current filters.")
        return

    # Sort Pro Bowl / All-Pro stars first, then alphabetically, so defaults are recognizable stars
    listed["is_star"] = listed["honors"] == "Pro Bowl / All-Pro"
    listed["drill_count"] = listed[[f"{c}_pct" for c in DRILLS]].notna().sum(axis=1)
    listed = listed.sort_values(["is_star", "drill_count", "display_name"], ascending=[False, False, True])

    label_fn = lambda r: (
        f"{'⭐ ' if r.is_star else ''}{r.display_name} ({r.position_group}, {r.college_name}, {r.draft_year})"
    )
    options = {label_fn(r): r.nfl_id for r in listed.itertuples()}
    option_keys = list(options)

    c1, c2 = st.columns(2)
    p1 = c1.selectbox("Player", option_keys, index=0)
    p2 = c2.selectbox("Compare with (optional)", ["None"] + [o for o in option_keys if o != p1])

    chosen = [options[p1]] + ([options[p2]] if p2 != "None" else [])
    sel = everyone[everyone["nfl_id"].isin(chosen)].set_index("nfl_id").loc[chosen].reset_index()
    sel["player"] = sel["display_name"]
    colors = [BLUE, ORANGE][: len(sel)]

    # ---- Player summary cards ----
    cols = st.columns(len(sel))
    for col, r in zip(cols, sel.itertuples()):
        with col:
            star_tag = " ⭐ Pro Bowl / All-Pro" if r.honors == "Pro Bowl / All-Pro" else ""
            st.subheader(f"{r.display_name}{star_tag}")
            drafted = (
                f"Round {int(r.draft_round)}, pick #{int(r.draft_overall_pick)}"
                if pd.notna(r.draft_round)
                else "Undrafted"
            )
            st.markdown(f"**{r.nfl_position}** · {r.college_name} · {r.draft_year} · {drafted}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Games Played", f"{r.career_games_active:.0f}" if pd.notna(r.career_games_active) else "-")
            m2.metric("Games Started", f"{r.career_games_started:.0f}" if pd.notna(r.career_games_started) else "-")
            m3.metric("NFL Snaps", f"{r.career_snaps:,.0f}" if pd.notna(r.career_snaps) else "-")

    st.divider()

    # ---- Combine percentiles ----
    st.subheader("Combine Results vs Position Group")
    st.caption("100 = best at their position, 50 = average (dashed line). Hover any bar for the exact measurement.")
    long = pd.DataFrame(
        [
            {"player": row["player"], "drill": drill_label, "percentile": row[f"{c}_pct"], "result": row[c]}
            for _, row in sel.iterrows()
            for c, (drill_label, _) in DRILLS.items()
        ]
    ).dropna(subset=["percentile"])

    if long.empty:
        st.info("No combine measurements recorded for this player.")
    else:
        order = [v[0] for v in DRILLS.values() if v[0] in set(long["drill"])]
        bars = (
            alt.Chart(long)
            .mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("percentile:Q", title="Percentile within position group", scale=alt.Scale(domain=[0, 108])),
                y=alt.Y("drill:N", sort=order, title=None),
                yOffset=alt.YOffset("player:N", sort=list(sel["player"])),
                color=alt.Color(
                    "player:N",
                    sort=list(sel["player"]),
                    scale=alt.Scale(range=colors),
                    title=None,
                    legend=alt.Legend(orient="top") if len(sel) > 1 else None,
                ),
                tooltip=[
                    alt.Tooltip("player:N", title="Player"),
                    alt.Tooltip("drill:N", title="Drill"),
                    alt.Tooltip("result:Q", title="Result"),
                    alt.Tooltip("percentile:Q", format=".0f", title="Percentile"),
                ],
            )
        )
        middle = alt.Chart(pd.DataFrame({"x": [50]})).mark_rule(color="#888", strokeDash=[4, 4]).encode(x="x:Q")
        chart = bars + middle
        if len(sel) == 1:
            labels = bars.mark_text(align="left", dx=5, fontSize=11).encode(
                text=alt.Text("percentile:Q", format=".0f")
            )
            chart = chart + labels
        st.altair_chart(chart.properties(height=max(200, 38 * len(order) * len(sel) + 30)), width="stretch")

    # ---- NFL production ----
    st.subheader("NFL On-Field Stats (2023–2025)")
    prod = nfl_production().set_index("nfl_id")
    stats = {
        "plays": "Plays",
        "targets": "Targets",
        "receptions": "Receptions",
        "receiving_yards": "Receiving Yards",
        "avg_separation_yd": "Avg Separation (yd)",
        "tackles": "Tackles",
        "sacks": "Sacks",
        "pressures_allowed": "Pressures Allowed",
        "sacks_allowed": "Sacks Allowed",
    }
    table = pd.DataFrame({r.display_name: prod.reindex([r.nfl_id])[list(stats)].iloc[0] for r in sel.itertuples()})
    table.index = [stats[i] for i in table.index]
    table = table[(table.fillna(0) != 0).any(axis=1)]
    if table.empty:
        st.info("No NFL play-by-play stats recorded for this player in the dataset.")
    else:
        st.dataframe(table, width="stretch")


render_page("player_spotlight", main)
