"""
Share Card — Centered Portfolio Report Card + Copy-Ready Post Caption.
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
        'Download a crisp 1200×630 PNG ready for LinkedIn, X, or your resume portfolio'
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
        ["Tournament Report Card (76 calls)", "Individual Match Proof Card"],
        horizontal=True,
        label_visibility="collapsed",
        key="sc_mode_v2",
    )

    if mode.startswith("Tournament"):
        summary = compute_tournament_summary(archive)
        sdf = stage_breakdown(archive)

        st.markdown(
            f'<div class="sc-center">{report_card_html(summary, sdf)}'
            f'<div class="sc-meta-bar"><span>PNG · 1200×630 px · 2× Retina</span>'
            f'<span>76 git-verified pre-match snapshots</span></div></div>',
            unsafe_allow_html=True,
        )

        _, c_btn, _ = st.columns([1.15, 1.3, 1.15])
        with c_btn:
            st.download_button(
                label="Download Report Card PNG",
                data=report_card_png(summary, sdf),
                file_name="tempo_wc2026_final_report_card.png",
                mime="image/png",
                type="primary",
                width="stretch",
            )

        with st.expander("Copy-ready LinkedIn / X caption"):
            caption = (
                f"I built Tempo to predict the 2026 FIFA World Cup — every forecast committed to Git before kick-off.\n\n"
                f"Final verified record (Jun 19–Jul 19, 2026):\n"
                f"• {summary['correct_90m']}/{summary['archived_n']} exact 90-min calls ({summary['acc_90m']:.1%})\n"
                f"• {summary['ko_correct']}/{summary['ko_n']} knockout qualifiers ({summary['ko_acc']:.1%}, 7/7 from QF on)\n"
                f"• {summary['mean_rps']:.4f} pre-match RPS (beats uniform {summary['rps_uniform']:.3f} & holdout 0.1671)\n"
                f"• Champion called: {summary['champion']} (1–0 AET vs Argentina)\n\n"
                f"Full interactive post-mortem: https://tempo-worldcup26.streamlit.app/\n"
                f"Code & commit log: https://github.com/Raj1952/WorldCup26"
            )
            st.code(caption, language=None)
    else:
        arch = archive[archive["has_prematch_pred"]].sort_values(
            ["stage_order", "date", "kickoff_time"], ascending=[False, False, False]
        ).reset_index(drop=True)
        labels = [
            f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']} ({r['date']})"
            for _, r in arch.iterrows()
        ]
        sel = st.selectbox("Select verified match", labels, index=0, key="sc_match_sel_v2")
        row = arch.iloc[labels.index(sel)]

        st.markdown(
            f'<div class="sc-center">{match_proof_html(row)}'
            f'<div class="sc-meta-bar"><span>PNG · 1200×630 px · 2× Retina</span>'
            f'<span>Verified · git:{row["commit_sha"]}</span></div></div>',
            unsafe_allow_html=True,
        )

        _, c_btn, _ = st.columns([1.15, 1.3, 1.15])
        with c_btn:
            fname = f"tempo_{row['home_team'].lower().replace(' ', '_')}_vs_{row['away_team'].lower().replace(' ', '_')}.png"
            st.download_button(
                label="Download Match Card PNG",
                data=match_proof_png(row),
                file_name=fname,
                mime="image/png",
                type="primary",
                width="stretch",
            )
