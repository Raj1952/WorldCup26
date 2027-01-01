"""
Share Card page — one prediction, no dashboard chrome, PNG download.

§CLAUDE.md C6 checkpoint: match + exact numbers shown before export button.
PNG: 1200×630 (2× the 600px HTML preview width), crisp on Retina/LinkedIn.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.presentation_layer.theme import DARK
from src.presentation_layer.components.share_card import (
    share_card_css,
    share_html,
    share_png,
)
from src.presentation_layer.pages.today import _tournament_complete

_PREDICTIONS_PATH = Path("predictions.parquet")
_DB_PATH = Path("data/tempo.db")

_REQUIRED_COLS = frozenset({
    "match_id", "date", "home_team", "away_team",
    "p_home", "p_draw", "p_away",
    "model_version", "created_at",
})


@st.cache_data(ttl=120)
def _load() -> pd.DataFrame | None:
    if not _PREDICTIONS_PATH.exists():
        return None
    try:
        df = pd.read_parquet(_PREDICTIONS_PATH)
        if not _REQUIRED_COLS.issubset(df.columns):
            return None
        return df
    except Exception:
        return None


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        "<h1>Share Card</h1>"
        '<p class="subtitle">'
        "Here you can export a match prediction card"
        "</p>"
        "</div>",
        unsafe_allow_html=True,
    )

    df = _load()
    if df is None:
        if _PREDICTIONS_PATH.exists():
            st.markdown(
                '<div class="no-data"><h3>Predictions file is missing or corrupted</h3>'
                "<p>Last refresh may have failed — re-run "
                "<code>python pipelines/refresh.py</code>.</p></div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="no-data"><h3>No predictions available</h3>'
                "<p>Run <code>python pipelines/refresh.py</code> first.</p></div>",
                unsafe_allow_html=True,
            )
        return

    # Concrete predictions only — p_home.notna() is the correct guard per §0.5/§3
    matches = (
        df[df["p_home"].notna()]
        .sort_values(["date", "kickoff_time"])
        .reset_index(drop=True)
    )
    if matches.empty:
        if _tournament_complete(db_path=str(_DB_PATH)):
            st.markdown(
                '<div class="no-data">'
                '<h3>The 2026 World Cup is complete</h3>'
                '<p>All 104 matches have finished — no upcoming match cards remain.</p>'
                '</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="no-data"><h3>No matches with known teams available</h3></div>',
                unsafe_allow_html=True,
            )
        return

    # Match selector
    labels = [
        f"{r['home_team']} vs {r['away_team']}  ·  {r['date']}"
        for _, r in matches.iterrows()
    ]
    choice = st.selectbox(
        "Select match",
        labels,
        label_visibility="collapsed",
        key="sc_match_sel",
    )
    row = matches.iloc[labels.index(choice)]

    # ── C6: show exact numbers before the export button ───────────────────────
    home = str(row["home_team"])
    away = str(row["away_team"])
    p_h  = float(row["p_home"])
    p_d  = float(row["p_draw"])
    p_a  = float(row["p_away"])
    ts   = str(row.get("created_at", ""))[:16].replace("T", " ")
    mv   = str(row.get("model_version", ""))

    # ── HTML preview ──────────────────────────────────────────────────────────
    st.markdown(
        '<div class="sec-heading">Preview</div>',
        unsafe_allow_html=True,
    )
    st.markdown(share_card_css(), unsafe_allow_html=True)
    st.markdown(
        f'<div class="sc-card-scroll-wrap" style="display:flex;justify-content:flex-start;'
        f'margin:0.6rem 0 1.25rem;">'
        f"{share_html(row)}</div>",
        unsafe_allow_html=True,
    )

    # ── Numbers summary + download ────────────────────────────────────────────
    st.markdown(
        '<div class="sec-heading">Export — PNG 1200×630</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div style="background:var(--surface);border:1px solid var(--border);'
        f'border-radius:var(--radius-md);padding:0.8rem 1rem;margin-bottom:0.75rem;">'
        f'<span style="font-family:\'Archivo\',sans-serif;font-weight:800;'
        f'font-size:0.95rem;color:var(--text);">{home} vs {away}</span><br>'
        f'<span style="font-family:\'JetBrains Mono\',monospace;font-size:0.72rem;">'
        f'Home <span style="color:var(--win);">{p_h:.1%}</span> · '
        f'Draw <span style="color:var(--draw);">{p_d:.1%}</span> · '
        f'Away <span style="color:var(--loss);">{p_a:.1%}</span></span><br>'
        f'<span style="font-family:\'JetBrains Mono\',monospace;font-size:0.65rem;'
        f'color:var(--text-muted);">Model: {mv} · Data as of {ts}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )

    png = share_png(row)
    fname = (
        f"tempo_{home.lower().replace(' ','_')}"
        f"_vs_{away.lower().replace(' ','_')}.png"
    )
    st.download_button(
        label="Download PNG  (1200×630 · 2×)",
        data=png,
        file_name=fname,
        mime="image/png",
        type="primary",
        width="content",
    )

    # Data stamp
    try:
        pred_ts = pd.read_parquet(_PREDICTIONS_PATH, columns=["created_at"])["created_at"].max()
        ts_str  = pd.to_datetime(pred_ts).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        ts_str = "unknown"

    st.markdown(
        f'<p class="data-stamp" style="margin-top:1.25rem;">'
        f"Predictions as of <code>{ts_str}</code> · Updates daily via batch</p>",
        unsafe_allow_html=True,
    )
