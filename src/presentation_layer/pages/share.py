"""
Share Card — Portfolio Report Card & Individual Match Proof Exports (1200×630 PNG).
"""

from __future__ import annotations

import streamlit as st

from src.presentation_layer.archive import (
    compute_tournament_summary,
    load_archive,
    stage_breakdown,
)
from src.presentation_layer.components.share_card import (
    match_proof_html,
    match_proof_png,
    report_card_html,
    report_card_png,
    share_card_css,
)
from src.presentation_layer.theme import DARK


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        '<h1>Share Card — Proof of Record</h1>'
        '<p class="subtitle">'
        'Export a 1200×630 LinkedIn-ready tournament report card or an individual match proof card'
        '</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    archive = load_archive()
    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    st.markdown(share_card_css(), unsafe_allow_html=True)

    mode = st.radio(
        "Card type",
        ["Tournament Report Card (76 pre-match calls)", "Individual Match Proof Card"],
        horizontal=True,
        key="sc_mode",
    )

    if mode.startswith("Tournament"):
        summary = compute_tournament_summary(archive)
        sdf = stage_breakdown(archive)

        st.markdown('<div class="sec-heading">Preview — 2026 World Cup Final Report Card</div>', unsafe_allow_html=True)
        st.markdown(report_card_html(summary, sdf), unsafe_allow_html=True)

        png_bytes = report_card_png(summary, sdf)
        st.download_button(
            label="Download Report Card PNG  (1200×630)",
            data=png_bytes,
            file_name="tempo_wc2026_final_report_card.png",
            mime="image/png",
            type="primary",
        )
    else:
        arch = archive[archive["has_prematch_pred"]].sort_values(
            ["stage_order", "date", "kickoff_time"], ascending=[False, False, False]
        ).reset_index(drop=True)
        labels = [
            f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']} ({r['date']})"
            for _, r in arch.iterrows()
        ]
        sel = st.selectbox("Select verified match", labels, index=0, key="sc_match_sel")
        row = arch.iloc[labels.index(sel)]

        st.markdown('<div class="sec-heading">Preview — Match Proof Card</div>', unsafe_allow_html=True)
        st.markdown(match_proof_html(row), unsafe_allow_html=True)

        png_bytes = match_proof_png(row)
        fname = f"tempo_{row['home_team'].lower().replace(' ', '_')}_vs_{row['away_team'].lower().replace(' ', '_')}.png"
        st.download_button(
            label="Download Match Card PNG  (1200×630)",
            data=png_bytes,
            file_name=fname,
            mime="image/png",
            type="primary",
        )

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.25rem;">'
        'All numbers verified against 76 git-committed pre-match snapshots · '
        '28 pre-launch matches (Jun 11–18) excluded from KPIs</p>',
        unsafe_allow_html=True,
    )
