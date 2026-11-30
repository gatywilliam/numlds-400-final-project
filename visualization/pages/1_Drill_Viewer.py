"""Plot a player's combine drill path on the NFL field, speed over time, and top-speed leaderboard."""

import altair as alt
import matplotlib.pyplot as plt
import streamlit as st

from data import (
    BLUE,
    FEATURED_DRILLS,
    ORANGE,
    apply_filters,
    drill_attempts,
    drill_frames,
    render_page,
    require_db,
    sidebar_filters,
)
from field import path_length, plot_drill_path

YD_S_TO_MPH = 2.04545

st.set_page_config(page_title="Drill Viewer", page_icon="🏈", layout="wide")
require_db()
positions, years = sidebar_filters()


def main() -> None:
    st.title("Drill Viewer")
    st.caption("Pick an iconic combine drill and a player to see their path on the field and top speed (best attempt shown automatically).")

    attempts = apply_filters(drill_attempts(), positions, years)
    if attempts.empty:
        st.info("No players match the current filters.")
        return

    available_drills = sorted(attempts["drill_name"].unique())
    featured = [d for d in FEATURED_DRILLS if d in available_drills]

    pretty = lambda d: d.replace("_", " ").replace("-", " ").title()

    c1, c2, c3 = st.columns([2, 3, 1])
    show_all = c3.checkbox("All 56 drills", value=False)
    drill_list = available_drills if (show_all or not featured) else featured
    default_idx = drill_list.index("THREE_CONE_DRILL") if "THREE_CONE_DRILL" in drill_list else 0
    drill = c1.selectbox("Drill", drill_list, index=default_idx, format_func=pretty)

    # Keep each player's fastest attempt in the chosen drill
    in_drill = (
        attempts[attempts["drill_name"] == drill]
        .sort_values("top_speed", ascending=False)
        .drop_duplicates(subset=["nfl_id"], keep="first")
        .reset_index(drop=True)
    )
    in_drill["mph"] = in_drill["top_speed"] * YD_S_TO_MPH
    in_drill["short_label"] = (
        in_drill["display_name"].fillna("nfl_id " + in_drill["nfl_id"].astype(str))
        + " (" + in_drill["nfl_position"].fillna("?") + ")"
    )
    in_drill["option"] = in_drill["short_label"] + " — " + in_drill["mph"].map(lambda v: f"{v:.1f} mph")

    chosen_option = c2.selectbox("Player (sorted fastest first)", in_drill["option"].tolist())
    row = in_drill[in_drill["option"] == chosen_option].iloc[0]
    player_label = row["short_label"]

    frames = drill_frames(row["event_id"], row["nfl_id"], row["attempt"])
    if len(frames) < 2:
        st.warning("Not enough tracking frames for this attempt.")
        return

    elapsed = (frames["time"].iloc[-1] - frames["time"].iloc[0]).total_seconds()
    top_mph = frames["s"].max() * YD_S_TO_MPH
    m1, m2, m3 = st.columns(3)
    m1.metric("Top Speed", f"{top_mph:.1f} mph", f"{frames['s'].max():.2f} yd/s", delta_color="off")
    m2.metric("Duration", f"{elapsed:.1f} s")
    m3.metric("Distance Covered", f"{path_length(frames):.1f} yd")

    zoom = st.toggle("Zoom in on drill area", value=True)
    fig = plot_drill_path(frames, title=f"{player_label} — {pretty(drill)}", zoom=zoom)
    st.pyplot(fig)
    plt.close(fig)

    # ---- Speed over time + Top 10 Leaderboard side by side ----
    frames["elapsed_s"] = (frames["time"] - frames["time"].iloc[0]).dt.total_seconds()
    frames["mph"] = frames["s"] * YD_S_TO_MPH

    left, right = st.columns(2)
    with left:
        st.subheader("Speed During the Drill")
        hover = alt.selection_point(fields=["elapsed_s"], nearest=True, on="pointerover", empty=False)
        base = alt.Chart(frames).encode(x=alt.X("elapsed_s:Q", title="Seconds since start"))
        line = base.mark_line(color=BLUE, strokeWidth=2.5).encode(y=alt.Y("mph:Q", title="Speed (mph)"))
        pts = (
            base.mark_circle(size=60, color=BLUE)
            .encode(
                y="mph:Q",
                opacity=alt.condition(hover, alt.value(1), alt.value(0)),
                tooltip=[
                    alt.Tooltip("elapsed_s:Q", title="Seconds", format=".1f"),
                    alt.Tooltip("mph:Q", title="Speed (mph)", format=".1f"),
                ],
            )
            .add_params(hover)
        )
        rule = base.mark_rule(color="gray").encode(opacity=alt.condition(hover, alt.value(0.4), alt.value(0)))
        st.altair_chart((line + pts + rule).properties(height=320), width="stretch")

    with right:
        st.subheader(f"Top 10 Fastest — {pretty(drill)}")
        board = in_drill.copy()
        board["rank"] = board.index + 1
        board["who"] = (board["short_label"] == player_label).map({True: "Selected", False: "Others"})
        show = board.head(10)
        if player_label not in set(show["short_label"]):
            show = board[(board.index < 9) | (board["short_label"] == player_label)]

        bars = (
            alt.Chart(show)
            .mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("mph:Q", title="Top speed (mph)"),
                y=alt.Y("short_label:N", sort=alt.EncodingSortField("rank"), title=None),
                color=alt.Color("who:N", scale=alt.Scale(domain=["Others", "Selected"], range=[BLUE, ORANGE]), legend=None),
                tooltip=[
                    alt.Tooltip("rank:Q", title="Rank"),
                    alt.Tooltip("short_label:N", title="Player"),
                    alt.Tooltip("mph:Q", format=".1f", title="Top speed (mph)"),
                ],
            )
            .properties(height=320)
        )
        st.altair_chart(bars, width="stretch")
        sel_rank = int(board.loc[board["short_label"] == player_label, "rank"].iloc[0])
        st.caption(f"{player_label} ranks **#{sel_rank}** of {len(board)} players in this drill (highlighted in orange).")


render_page("drill_viewer", main)
