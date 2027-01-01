"""
Match Detail — Side-by-Side Pre-Match Forecast vs. Actual Result Post-Mortem.

Defaults to the 2026 FIFA World Cup Final (Spain vs Argentina). Every one of
the 76 pre-match archived matches includes its real git-committed XGBoost
factor waterfall alongside the official score, RPS, log-loss, and Brier.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.data_layer.team_aliases import get_flag_code
from src.presentation_layer.archive import (
    OUTCOME_LABELS,
    format_result_badge,
    format_score_display,
    load_archive,
    short_outcome_label,
)
from src.presentation_layer.charts.waterfall import prediction_waterfall
from src.presentation_layer.flags import flag_img
from src.presentation_layer.theme import DARK


def _scoreboard_header_html(row: pd.Series) -> str:
    home = str(row["home_team"])
    away = str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=44, team_name=home)
    af = flag_img(get_flag_code(away), width=44, team_name=away)
    stage = str(row["stage"])
    grp = str(row["group_label"])
    stage_lbl = f"Group {grp}" if stage == "Group" else stage
    date_str = str(row["date"])
    venue = str(row.get("venue", "") or "")
    venue_txt = f" · {venue}" if venue else ""
    score_txt = format_score_display(row)
    badge_lbl, badge_cls = format_result_badge(row)

    note_raw = str(row.get("result_note", "") or "")
    if "extra time" in note_raw.lower():
        sub_score = f"{row['advancing_team']} won AET · 90m draw"
    elif "penalt" in note_raw.lower():
        sub_score = f"{row['advancing_team']} won on pens · 90m draw"
    else:
        sub_score = "Full Time (90m)"

    return f"""
<div class="archive-hero" style="margin-bottom:1rem;">
  <div class="archive-hero-rail"></div>
  <div class="archive-eyebrow">
    <span>WC26 · {stage_lbl} · {date_str}{venue_txt}</span>
    <span class="verdict-badge {badge_cls}">{badge_lbl}</span>
  </div>
  <div style="display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:0.9rem;margin:0.4rem 0 0.2rem;">
    <div style="display:flex;align-items:center;gap:0.65rem;min-width:0;">
      <span>{hf}</span>
      <span style="font-family:var(--ff-display);font-weight:900;font-size:clamp(1.1rem,2.3vw,1.65rem);color:var(--text);">{home}</span>
    </div>
    <div style="text-align:center;">
      <div style="font-family:var(--ff-mono);font-weight:700;font-size:clamp(1.3rem,2.8vw,2rem);color:var(--gold);line-height:1;font-variant-numeric:tabular-nums;">
        {int(row['home_score'])} – {int(row['away_score'])}
      </div>
      <div style="font-family:var(--ff-mono);font-size:0.65rem;color:var(--text-muted);margin-top:4px;text-transform:uppercase;letter-spacing:0.06em;">
        {sub_score}
      </div>
    </div>
    <div style="display:flex;align-items:center;justify-content:flex-end;gap:0.65rem;min-width:0;text-align:right;">
      <span style="font-family:var(--ff-display);font-weight:900;font-size:clamp(1.1rem,2.3vw,1.65rem);color:var(--text);">{away}</span>
      <span>{af}</span>
    </div>
  </div>
</div>"""


def _side_by_side_html(row: pd.Series) -> str:
    home = str(row["home_team"])
    away = str(row["away_team"])
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    pred_lbl = short_outcome_label(str(row["pred_call"]), home, away)
    act_code = str(row["outcome_90m"])
    act_lbl = OUTCOME_LABELS.get(act_code, "—")
    adv = str(row.get("advancing_team", "") or "")
    is_ko = bool(row["is_knockout"])
    note = str(row.get("result_note", "") or "")
    rps = float(row["rps"])
    ll = float(row["log_loss"])
    brier = float(row["brier"])
    p_act = float(row["p_actual"])
    sha = str(row.get("commit_sha", ""))
    cdate = str(row.get("commit_date", ""))[:16].replace("T", " ")

    ko_row = ""
    if is_ko and adv:
        fav = str(row.get("ko_fav_team", ""))
        ko_ok = bool(row.get("is_ko_adv_correct"))
        ko_color = "var(--win)" if ko_ok else "var(--loss)"
        ko_icon = "✓" if ko_ok else "✗"
        clean_note = "1–0 AET" if "1-0 aet" in note.lower() else ("penalties" if "penalt" in note.lower() else ("extra time" if "extra time" in note.lower() else "90 min"))
        ko_row = (
            f'<div style="margin-top:0.6rem;padding-top:0.55rem;border-top:1px solid var(--border);'
            f'font-family:var(--ff-mono);font-size:0.72rem;color:var(--text-muted);">'
            f'Advancing: <strong style="color:var(--text);">{adv}</strong> ({clean_note}) '
            f'· Pre-match fav: {fav} '
            f'<strong style="color:{ko_color};">{ko_icon}</strong></div>'
        )

    return f"""
<div class="side-grid">
  <div class="side-panel">
    <div class="side-panel-label">Pre-Match Forecast · What Tempo Predicted</div>
    <div class="prob-bar-track" style="height:34px;margin-bottom:0.5rem;"
         role="img" aria-label="{home} {ph:.0%}, Draw {pd_:.0%}, {away} {pa:.0%}">
      <div class="prob-seg seg-home" style="flex:{ph:.4f};">{ph:.0%}</div>
      <div class="prob-seg seg-draw" style="flex:{pd_:.4f};">{pd_:.0%}</div>
      <div class="prob-seg seg-away" style="flex:{pa:.4f};">{pa:.0%}</div>
    </div>
    <div class="prob-bar-labels" style="margin-bottom:0.7rem;">
      <span class="prob-label">{home} win</span>
      <span class="prob-label">Draw</span>
      <span class="prob-label">{away} win</span>
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.75rem;color:var(--text-muted);">
      Top call: <strong style="color:var(--gold);">{pred_lbl}</strong> ({float(row['pred_conf']):.1%})
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.64rem;color:var(--text-muted);margin-top:0.45rem;">
      Locked before kickoff · <span class="sha-chip">git:{sha}</span> · {cdate} UTC
    </div>
  </div>
  <div class="side-panel">
    <div class="side-panel-label">Official Result · What Actually Happened</div>
    <div class="kpi-strip" style="grid-template-columns:repeat(3,1fr);gap:0.5rem;">
      <div class="kpi-tile" style="padding:0.6rem 0.7rem;">
        <div class="kpi-label">Match RPS</div>
        <div class="kpi-value {'kpi-value--win' if rps < 0.222 else ''}" style="font-size:1.22rem;">{rps:.4f}</div>
        <div class="kpi-sub">vs 0.222 uniform</div>
      </div>
      <div class="kpi-tile" style="padding:0.6rem 0.7rem;">
        <div class="kpi-label">P(Actual)</div>
        <div class="kpi-value" style="font-size:1.22rem;color:var(--text);">{p_act:.1%}</div>
        <div class="kpi-sub">{act_lbl}</div>
      </div>
      <div class="kpi-tile" style="padding:0.6rem 0.7rem;">
        <div class="kpi-label">Log-Loss</div>
        <div class="kpi-value" style="font-size:1.22rem;color:var(--text);">{ll:.3f}</div>
        <div class="kpi-sub">Brier {brier:.3f}</div>
      </div>
    </div>
    {ko_row}
  </div>
</div>"""


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        '<h1>Match Detail — Post-Mortem</h1>'
        '<p class="subtitle">'
        'Side-by-side comparison of Tempo’s pre-match forecast, XGBoost drivers, and the official result'
        '</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    archive = load_archive()
    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    ordered = archive.sort_values(
        ["has_prematch_pred", "stage_order", "date", "kickoff_time"],
        ascending=[False, False, False, False],
    ).reset_index(drop=True)

    labels = [
        (
            f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']} "
            f"({r['date']}){' · pre-launch' if not r['has_prematch_pred'] else ''}"
        )
        for _, r in ordered.iterrows()
    ]
    sel = st.selectbox("Choose a match (all 104 official WC2026 fixtures)", labels, index=0, key="md_match_sel")
    row = ordered.iloc[labels.index(sel)]

    st.markdown(_scoreboard_header_html(row), unsafe_allow_html=True)

    if not bool(row["has_prematch_pred"]):
        st.markdown(
            '<div class="no-data" style="padding:2.2rem;">'
            '<h3>Played before Tempo launched (June 19, 2026)</h3>'
            '<p>Official score is archived above, with no backfilled prediction so our '
            'post-tournament evaluation stays strictly out-of-sample.</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    st.markdown(_side_by_side_html(row), unsafe_allow_html=True)

    # ── Factor waterfall ──────────────────────────────────────────────────────
    factors = row.get("top_factors", [])
    st.markdown(
        '<div class="sec-heading">Why Tempo leaned that way — Pre-match XGBoost waterfall</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p style="font-size:0.78rem;color:var(--text-muted);margin:-0.4rem 0 0.7rem;">'
        'Directional drivers from native XGBoost <code>pred_contribs</code>, scaled from the '
        'uniform base rate (33.3%) to the calibrated home-win probability logged before kick-off.</p>',
        unsafe_allow_html=True,
    )
    if factors:
        fig = prediction_waterfall(row)
        st.plotly_chart(fig, width="stretch", key=f"wf_arc_{row['match_id']}")
    else:
        st.info("No archived factor drivers for this match.")

    # ── Metadata strip ────────────────────────────────────────────────────────
    st.markdown(
        f"""
<div class="kpi-strip" style="margin-top:0.75rem;">
  <div class="kpi-tile">
    <div class="kpi-label">Model Version</div>
    <div style="font-family:var(--ff-mono);font-size:0.78rem;color:var(--text);word-break:break-all;margin-top:4px;">{row.get('model_version', '—')}</div>
  </div>
  <div class="kpi-tile">
    <div class="kpi-label">Pre-Match Confidence</div>
    <div class="kpi-value" style="font-size:1.3rem;">{float(row['pred_conf']):.1%}</div>
  </div>
  <div class="kpi-tile">
    <div class="kpi-label">Archived Git Commit</div>
    <div class="kpi-value" style="font-size:1.25rem;color:var(--text);">git:{row.get('commit_sha', '—')}</div>
  </div>
</div>""",
        unsafe_allow_html=True,
    )

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.25rem;">'
        'Verified against Git commit history · Strictly pre-match (commit date ≤ match date)</p>',
        unsafe_allow_html=True,
    )
