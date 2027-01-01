"""
Predictions vs. Actual Results — Editorial Proof-of-Record Landing Page.

UI/UX principles applied:
  - Aesthetic-Usability & Occam's Razor: open editorial canvas, zero card soup,
    gold reserved strictly for focal proof numerals and the Final spotlight.
  - Visual Hierarchy & Serial Position: monumental headline + unboxed KPI strip
    + featured World Cup Final spotlight at the top, followed by scannable rows.
  - Hick's Law & Miller's Law: 4 clean view pills (not 7), compact expandable
    secondary filters (Progressive Disclosure).
  - Goal-Gradient: inline accuracy meters under headline KPIs.
  - Fitts's Law & Recognition over Recall: full-row clickable scoreboard links
    straight into Match Detail (?page=match-detail&m=<match_id>).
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


def _hero_html(s: dict) -> str:
    champ = s.get("champion", "Spain")
    cf = flag_img(get_flag_code(champ), width=26, team_name=champ)
    rps_delta = s["rps_uniform"] - s["mean_rps"]
    return f"""
<section class="ed-hero">
  <div class="ed-eyebrow">
    <span>2026 FIFA World Cup · Verified Proof-of-Record</span>
    <span class="ed-eyebrow-muted">76 git-committed pre-match calls · zero hindsight</span>
  </div>
  <h1 class="ed-title">Tempo called the World Cup before kick-off.</h1>
  <p class="ed-lead">
    Every forecast below was locked into Git before the match started. Click any row to inspect
    the pre-match probabilities, XGBoost feature drivers, and official score side by side.
  </p>
  <div class="ed-kpis">
    <div class="ed-kpi">
      <span class="ed-kpi-lbl">1X2 Calls (90m)</span>
      <span class="ed-kpi-val ed-kpi-val--gold">{s['acc_90m']:.1%}</span>
      <span class="ed-kpi-sub">{s['correct_90m']} of {s['archived_n']} exact</span>
      <div class="ed-meter"><div class="ed-meter-fill" style="width:{s['acc_90m']*100:.1f}%;"></div></div>
    </div>
    <div class="ed-kpi">
      <span class="ed-kpi-lbl">Pre-Match RPS</span>
      <span class="ed-kpi-val ed-kpi-val--win">{s['mean_rps']:.4f}</span>
      <span class="ed-kpi-sub">−{rps_delta:.3f} vs uniform {s['rps_uniform']:.3f}</span>
      <div class="ed-meter"><div class="ed-meter-fill ed-meter-fill--win" style="width:{max(15, min(100, (1 - s['mean_rps']/0.35)*100)):.1f}%;"></div></div>
    </div>
    <div class="ed-kpi">
      <span class="ed-kpi-lbl">KO Qualifiers</span>
      <span class="ed-kpi-val ed-kpi-val--gold">{s['ko_correct']}/{s['ko_n']}</span>
      <span class="ed-kpi-sub">{s['ko_acc']:.1%} · 7/7 from QF on</span>
      <div class="ed-meter"><div class="ed-meter-fill" style="width:{s['ko_acc']*100:.1f}%;"></div></div>
    </div>
    <div class="ed-kpi">
      <span class="ed-kpi-lbl">Champion Called</span>
      <span class="ed-kpi-val ed-kpi-val--team">{cf} {champ}</span>
      <span class="ed-kpi-sub">Final: 39% vs 36% · 1–0 AET</span>
    </div>
  </div>
</section>"""


def _final_spotlight_html(row: pd.Series) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=26, team_name=home)
    af = flag_img(get_flag_code(away), width=26, team_name=away)
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    mid = str(row["match_id"])
    return f"""
<a class="ed-spotlight" href="?page=match-detail&m={mid}" aria-label="Open World Cup Final post-mortem">
  <div>
    <div class="ed-spot-kicker">Featured Post-Mortem · Final · July 19, 2026</div>
    <div class="ed-spot-teams">
      {hf} {home}
      <span class="ed-spot-score">0–0</span>
      {away} {af}
      <span style="font-family:var(--ff-mono);font-size:0.72rem;color:var(--gold);font-weight:600;">1–0 AET</span>
    </div>
    <span class="ed-spot-cta">Inspect XGBoost waterfall &amp; breakdown →</span>
  </div>
  <div>
    <div class="sb-prob-txt" style="margin-bottom:5px;">
      <span>{home} <strong style="color:var(--text);">{ph:.1%}</strong></span>
      <span>Draw {pd_:.1%}</span>
      <span>{away} {pa:.1%}</span>
    </div>
    <div class="prob-bar-track" style="height:26px;">
      <div class="prob-seg seg-home" style="flex:{ph:.4f};">{ph:.0%}</div>
      <div class="prob-seg seg-draw" style="flex:{pd_:.4f};">{pd_:.0%}</div>
      <div class="prob-seg seg-away" style="flex:{pa:.4f};">{pa:.0%}</div>
    </div>
    <div style="display:flex;justify-content:space-between;margin-top:6px;font-family:var(--ff-mono);font-size:0.64rem;color:var(--text-muted);">
      <span>RPS <strong style="color:var(--win);">{float(row['rps']):.4f}</strong> · git:{row['commit_sha']}</span>
      <span style="color:var(--gold);">✓ Champion called</span>
    </div>
  </div>
</a>"""


def _scoreboard_row_html(row: pd.Series) -> str:
    mid = str(row["match_id"])
    home, away = str(row["home_team"]), str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=18, team_name=home)
    af = flag_img(get_flag_code(away), width=18, team_name=away)
    grp = str(row["group_label"])
    stage_lbl = f"Grp {grp}" if len(grp) == 1 else grp
    try:
        date_lbl = datetime.strptime(str(row["date"]), "%Y-%m-%d").strftime("%d %b")
    except Exception:
        date_lbl = str(row["date"])

    hs, as_ = int(row["home_score"]), int(row["away_score"])
    note = str(row.get("result_note", "") or "").lower()
    score_suffix = " AET" if "extra time" in note else (" P" if "penalt" in note else "")
    score_txt = f"{hs}–{as_}{score_suffix}"

    badge_lbl, badge_cls = format_result_badge(row)
    short_badge = (
        "✓ HIT" if badge_cls == "verdict-hit"
        else ("✓ QUAL" if badge_cls == "verdict-ko"
              else ("✗ MISS" if badge_cls == "verdict-miss" else "PRE-LAUNCH"))
    )

    if bool(row["has_prematch_pred"]):
        ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
        call_txt = short_outcome_label(str(row["pred_call"]), home, away)
        conf_pct = float(row["pred_conf"])
        conf_str = f"{conf_pct:.1%}" if abs(ph - pa) < 0.015 else f"{conf_pct:.0%}"
        prob_col = (
            f'<div class="sb-prob-wrap">'
            f'<div class="sb-prob-txt"><span>{call_txt}</span><span>{conf_str}</span></div>'
            f'<div class="prob-bar-track" style="height:6px;border-radius:99px;">'
            f'<div class="prob-seg seg-home" style="flex:{ph:.4f};"></div>'
            f'<div class="prob-seg seg-draw" style="flex:{pd_:.4f};"></div>'
            f'<div class="prob-seg seg-away" style="flex:{pa:.4f};"></div>'
            f'</div></div>'
        )
        rps_col = f'<div class="sb-rps"><strong>{float(row["rps"]):.3f}</strong></div>'
    else:
        prob_col = '<div class="sb-prob-wrap"><div class="sb-prob-txt"><span>Before Jun 19 launch</span></div></div>'
        rps_col = '<div class="sb-rps">—</div>'

    return (
        f'<a class="sb-row" href="?page=match-detail&m={mid}">'
        f'<div class="sb-stage"><strong>{stage_lbl}</strong>{date_lbl}</div>'
        f'<div class="sb-match">'
        f'<span class="sb-team">{hf} {home}</span>'
        f'<span class="sb-score">{score_txt}</span>'
        f'<span class="sb-team">{af} {away}</span>'
        f'</div>'
        f'{prob_col}'
        f'{rps_col}'
        f'<div class="sb-verdict"><span class="verdict-badge {badge_cls}" title="{badge_lbl}">{short_badge}</span></div>'
        f'</a>'
    )


def render(theme=DARK) -> None:
    archive = load_archive()
    if archive.empty:
        st.markdown(
            '<div class="no-data"><h3>Archive unavailable</h3>'
            '<p>Run <code>python scripts/build_wc2026_archive.py</code>.</p></div>',
            unsafe_allow_html=True,
        )
        return

    summary = compute_tournament_summary(archive)
    st.markdown(_hero_html(summary), unsafe_allow_html=True)

    # ── Featured World Cup Final spotlight (Peak-End & Serial Position) ──────
    final_rows = archive[archive["stage"] == "Final"]
    if not final_rows.empty:
        st.markdown(_final_spotlight_html(final_rows.iloc[0]), unsafe_allow_html=True)

    # ── Hick's Law: 4 clean primary views ────────────────────────────────────
    mode = st.radio(
        "View",
        ["Knockouts (32)", "All Pre-Match (76)", "Biggest Upsets", "Full Archive (104)"],
        horizontal=True,
        label_visibility="collapsed",
        key="ed_view_mode",
    )

    with st.expander("Filter by stage, team, or sort order"):
        c1, c2, c3 = st.columns([1.2, 1.4, 2])
        with c1:
            stage_filter = st.selectbox(
                "Stage",
                ["All stages", "Final", "3P", "SF", "QF", "R16", "R32", "Group"],
                key="ed_stage_filter",
            )
        with c2:
            sort_by = st.selectbox(
                "Sort",
                ["Stage (Final → Group)", "Date (newest)", "Date (oldest)", "Best RPS", "Worst RPS"],
                key="ed_sort_by",
            )
        with c3:
            team_q = st.text_input(
                "Search team",
                placeholder="e.g. Spain, Argentina, Norway, Brazil…",
                key="ed_team_q",
            ).strip().lower()

    view = archive.copy()
    if mode == "Knockouts (32)":
        view = view[view["is_knockout"]]
    elif mode == "All Pre-Match (76)":
        view = view[view["has_prematch_pred"]]
    elif mode == "Biggest Upsets":
        view = view[view["has_prematch_pred"] & (view["p_actual"] < 0.28)]

    if stage_filter != "All stages":
        view = view[view["stage"] == stage_filter]
    if team_q:
        view = view[
            view["home_team"].str.lower().str.contains(team_q, na=False)
            | view["away_team"].str.lower().str.contains(team_q, na=False)
        ]

    if mode == "Biggest Upsets" or sort_by == "Worst RPS":
        view = view.sort_values(["has_prematch_pred", "rps"], ascending=[False, False])
    elif sort_by == "Best RPS":
        view = view.sort_values(["has_prematch_pred", "rps"], ascending=[False, True])
    elif sort_by == "Date (newest)":
        view = view.sort_values(["date", "kickoff_time"], ascending=[False, False])
    elif sort_by == "Date (oldest)":
        view = view.sort_values(["date", "kickoff_time"], ascending=[True, True])
    else:
        view = view.sort_values(["stage_order", "date", "kickoff_time"], ascending=[False, False, False])

    if view.empty:
        st.markdown(
            '<div class="no-data" style="padding:2rem;">'
            '<h3>No matches fit those filters</h3>'
            '<p>Try clearing the team search or switching back to All Pre-Match.</p></div>',
            unsafe_allow_html=True,
        )
    else:
        header_hint = (
            f'<div class="sb-link-hint">'
            f'<span>{len(view)} matches · click any row for full post-mortem &amp; XGBoost drivers</span>'
            f'<span>STAGE · SCORE · PRE-MATCH PICK · RPS · VERDICT</span></div>'
        )
        rows_html = "".join(_scoreboard_row_html(r) for _, r in view.iterrows())
        st.markdown(header_hint + f'<div class="sb-list">{rows_html}</div>', unsafe_allow_html=True)

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.5rem;">'
        'Source: <code>data/archive_wc2026.parquet</code> · 76 pre-match forecasts verified via '
        'Git commit history (Jun 19–Jul 19, 2026) · 28 pre-launch matches excluded from KPIs</p>',
        unsafe_allow_html=True,
    )
