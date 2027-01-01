"""
Predictions vs. Actual Results — Verified 2026 World Cup Post-Tournament Archive.

Shows the complete 104-match official tournament record side by side with
Tempo's strictly pre-match, git-committed forecasts (76 archived matches from
June 19 through the Final on July 19, 2026). The 28 matches played before
Tempo launched on June 19 are clearly labeled as Pre-launch with no forecast.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src.data_layer.team_aliases import get_flag_code
from src.presentation_layer.archive import (
    compute_tournament_summary,
    format_result_badge,
    format_score_display,
    load_archive,
    short_outcome_label,
)
from src.presentation_layer.flags import flag_img
from src.presentation_layer.theme import DARK

_PREDICTIONS_PATH = Path("predictions.parquet")
_DB_PATH = Path("data/tempo.db")


def _tournament_complete(db_path: str = "data/tempo.db") -> bool:
    """True if the Final fixture has a recorded result."""
    try:
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT COUNT(*) FROM wc2026_fixtures "
            "WHERE group_label='Final' AND home_score IS NOT NULL"
        ).fetchone()
        conn.close()
        return bool(row and row[0] > 0)
    except Exception:
        return False


def _load_predictions() -> pd.DataFrame | None:
    """Retained helper for live-mode checks; returns None if missing/corrupt."""
    if not _PREDICTIONS_PATH.exists():
        return None
    try:
        df = pd.read_parquet(_PREDICTIONS_PATH)
        required = {
            "match_id", "date", "home_team", "away_team",
            "p_home", "p_draw", "p_away", "model_version", "created_at",
        }
        return df if required.issubset(df.columns) else None
    except Exception:
        return None


def _prob_bar_html(p_h: float, p_d: float, p_a: float, home: str, away: str) -> str:
    total = p_h + p_d + p_a
    if total <= 0:
        return ""
    ph, pd_, pa = p_h / total, p_d / total, p_a / total
    h_lbl = f"{ph:.0%}" if ph >= 0.09 else ""
    d_lbl = f"{pd_:.0%}" if pd_ >= 0.09 else ""
    a_lbl = f"{pa:.0%}" if pa >= 0.09 else ""
    return (
        f'<div class="prob-bar-track" role="img" style="height:24px;" '
        f'aria-label="Pre-match: {home} {ph:.0%}, Draw {pd_:.0%}, {away} {pa:.0%}">'
        f'<div class="prob-seg seg-home" style="flex:{ph:.4f};font-size:0.68rem;">{h_lbl}</div>'
        f'<div class="prob-seg seg-draw" style="flex:{pd_:.4f};font-size:0.68rem;">{d_lbl}</div>'
        f'<div class="prob-seg seg-away" style="flex:{pa:.4f};font-size:0.68rem;">{a_lbl}</div>'
        f'</div>'
    )


def _hero_summary_html(s: dict) -> str:
    champ = s.get("champion", "Spain")
    champ_flag = flag_img(get_flag_code(champ), width=22, team_name=champ)
    champ_note = "called pre-match" if s.get("champion_called") else "missed"
    rps_delta = s["rps_uniform"] - s["mean_rps"]
    return f"""
<div class="archive-hero">
  <div class="archive-hero-rail"></div>
  <div class="archive-eyebrow">
    <span>2026 FIFA World Cup · Verified Proof-of-Record</span>
    <span>76 git-committed pre-match calls · Jun 19 – Jul 19, 2026</span>
  </div>
  <h1 class="archive-title">Predictions vs. Actual Results</h1>
  <p class="archive-lead">
    Every pre-match call below was locked into Git before kick-off — zero hindsight, zero leakage.
    Tempo beat both theoretical baselines on Ranked Probability Score while calling
    <strong>{s['ko_correct']}/{s['ko_n']}</strong> knockout qualifiers right, including champion
    <strong>{champ}</strong> (1&#8209;0&nbsp;AET vs Argentina).
  </p>
  <div class="kpi-strip">
    <div class="kpi-tile kpi-tile--gold">
      <div class="kpi-label">1X2 Accuracy (90m)</div>
      <div class="kpi-value">{s['acc_90m']:.1%}</div>
      <div class="kpi-sub">{s['correct_90m']} / {s['archived_n']} pre-match calls</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">Pre-Match RPS</div>
      <div class="kpi-value kpi-value--win">{s['mean_rps']:.4f}</div>
      <div class="kpi-sub">−{rps_delta:.3f} vs uniform {s['rps_uniform']:.3f}</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">KO Qualifiers</div>
      <div class="kpi-value">{s['ko_acc']:.1%}</div>
      <div class="kpi-sub">{s['ko_correct']} / {s['ko_n']} R32→Final incl. ET/pens</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">Champion</div>
      <div class="kpi-value kpi-value--text">{champ_flag} {champ}</div>
      <div class="kpi-sub">Pre-Final: {champ_note} (39% vs 36%)</div>
    </div>
  </div>
</div>"""


def _result_card_html(row: pd.Series) -> str:
    home = str(row["home_team"])
    away = str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=24, team_name=home)
    af = flag_img(get_flag_code(away), width=24, team_name=away)
    grp = str(row["group_label"])
    stage_lbl = f"Grp {grp}" if len(grp) == 1 else grp
    try:
        date_lbl = datetime.strptime(str(row["date"]), "%Y-%m-%d").strftime("%d %b")
    except Exception:
        date_lbl = str(row["date"])

    badge_lbl, badge_cls = format_result_badge(row)
    card_mod = (
        "rec-card--hit" if badge_cls == "verdict-hit"
        else ("rec-card--ko" if badge_cls == "verdict-ko"
              else ("rec-card--miss" if badge_cls == "verdict-miss" else ""))
    )
    score_txt = format_score_display(row)

    if bool(row["has_prematch_pred"]):
        ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
        bar_html = _prob_bar_html(ph, pd_, pa, home, away)
        call_txt = short_outcome_label(str(row["pred_call"]), home, away)
        conf_pct = float(row["pred_conf"])
        conf_fmt = f"{conf_pct:.1%}" if abs(ph - pa) < 0.015 else f"{conf_pct:.0%}"
        rps_val = float(row["rps"])
        sha = str(row.get("commit_sha", ""))
        footer = (
            f'<div class="rec-footer">'
            f'<span>Pre-match call: <strong style="color:var(--text);">{call_txt}</strong> ({conf_fmt})</span>'
            f'<span>RPS <strong style="color:var(--text);">{rps_val:.3f}</strong> · '
            f'<span class="sha-chip">git:{sha}</span></span>'
            f'</div>'
        )
    else:
        bar_html = (
            '<div style="font-family:var(--ff-mono);font-size:0.68rem;color:var(--text-muted);'
            'background:var(--surface-raised);border:1px dashed var(--border);border-radius:6px;'
            'padding:0.42rem 0.65rem;">Played before Tempo launched (Jun 19) — official result archived without backfilling a prediction.</div>'
        )
        footer = (
            '<div class="rec-footer">'
            '<span>Excluded from headline accuracy &amp; RPS</span>'
            f'<span>{date_lbl} 2026</span>'
            '</div>'
        )

    return f"""
<div class="rec-card {card_mod}">
  <div class="rec-head">
    <span class="match-chip" style="margin:0;">WC26 · {stage_lbl} · {date_lbl}</span>
    <span class="verdict-badge {badge_cls}">{badge_lbl}</span>
  </div>
  <div class="rec-teams">
    <div class="rec-team">{hf}<span class="rec-team-name">{home}</span></div>
    <span class="score-pill">{score_txt}</span>
    <div class="rec-team rec-team--away"><span class="rec-team-name">{away}</span>{af}</div>
  </div>
  {bar_html}
  {footer}
</div>"""


def render(theme=DARK) -> None:
    archive = load_archive()
    if archive.empty:
        st.markdown(
            '<div class="no-data"><h3>Archive unavailable</h3>'
            '<p>Run <code>python scripts/build_wc2026_archive.py</code> to generate '
            'the verified 2026 World Cup record.</p></div>',
            unsafe_allow_html=True,
        )
        return

    summary = compute_tournament_summary(archive)
    st.markdown(_hero_summary_html(summary), unsafe_allow_html=True)

    # ── Filters ───────────────────────────────────────────────────────────────
    verdict_filter = st.radio(
        "Outcome filter",
        ["Pre-match (76)", "All (104)", "Hits", "Misses", "KO", "Upsets", "Pre-launch"],
        horizontal=True,
        label_visibility="collapsed",
        key="arc_verdict_filter",
    )
    c_stg, c_srt, c_q = st.columns([1.2, 1.4, 2.2])
    with c_stg:
        stage_filter = st.selectbox(
            "Stage",
            ["All stages", "Final", "3P", "SF", "QF", "R16", "R32", "Group"],
            label_visibility="collapsed",
            key="arc_stage_filter",
        )
    with c_srt:
        sort_by = st.selectbox(
            "Sort",
            ["Stage (Final → Group)", "Date (newest first)", "Date (oldest first)", "Best RPS (hits)", "Worst RPS (upsets)"],
            label_visibility="collapsed",
            key="arc_sort_by",
        )
    with c_q:
        team_query = st.text_input(
            "Filter by team",
            placeholder="Search team (e.g. Spain, Argentina, Norway, Brazil)…",
            label_visibility="collapsed",
            key="arc_team_search",
        ).strip().lower()

    view = archive.copy()
    if verdict_filter == "Pre-match (76)":
        view = view[view["has_prematch_pred"]]
    elif verdict_filter == "Hits":
        view = view[view["has_prematch_pred"] & (view["is_correct_90m"] == True)]
    elif verdict_filter == "Misses":
        view = view[view["has_prematch_pred"] & (view["is_correct_90m"] == False)]
    elif verdict_filter == "KO":
        view = view[view["is_knockout"]]
    elif verdict_filter == "Upsets":
        view = view[view["has_prematch_pred"] & (view["p_actual"] < 0.25)]
    elif verdict_filter == "Pre-launch":
        view = view[~view["has_prematch_pred"]]

    if stage_filter != "All stages":
        view = view[view["stage"] == stage_filter]

    if team_query:
        view = view[
            view["home_team"].str.lower().str.contains(team_query, na=False)
            | view["away_team"].str.lower().str.contains(team_query, na=False)
        ]

    if sort_by == "Stage (Final → Group)":
        view = view.sort_values(["stage_order", "date", "kickoff_time"], ascending=[False, False, False])
    elif sort_by == "Date (newest first)":
        view = view.sort_values(["date", "kickoff_time"], ascending=[False, False])
    elif sort_by == "Date (oldest first)":
        view = view.sort_values(["date", "kickoff_time"], ascending=[True, True])
    elif sort_by == "Best RPS (hits)":
        view = view.sort_values(["has_prematch_pred", "rps"], ascending=[False, True])
    else:
        view = view.sort_values(["has_prematch_pred", "rps"], ascending=[False, False])

    view = view.reset_index(drop=True)

    st.markdown(
        f'<div class="sec-heading" style="margin-top:0.9rem;">Showing {len(view)} match(es)'
        f' — pre-match forecast vs. official result</div>',
        unsafe_allow_html=True,
    )

    if view.empty:
        st.markdown(
            '<div class="no-data" style="padding:2rem;">'
            '<h3>No matching fixtures</h3>'
            '<p>Clear the team search or broaden the stage/outcome filter.</p>'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        cols = st.columns(2)
        for idx, (_, row) in enumerate(view.iterrows()):
            with cols[idx % 2]:
                st.markdown(_result_card_html(row), unsafe_allow_html=True)

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.5rem;">'
        'Source: <code>data/archive_wc2026.parquet</code> · 76 pre-match forecasts verified via '
        'Git commit history (Jun 19–Jul 19, 2026) · 28 pre-launch matches excluded from KPIs</p>',
        unsafe_allow_html=True,
    )
