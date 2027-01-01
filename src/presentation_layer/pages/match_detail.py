"""
Match Detail — Open Editorial Post-Mortem with Deep-Linking (?m=<match_id>).

Supports direct links from Predictions, Match Space, Model Report, and Bracket,
plus Prev/Next match navigation at the bottom for effortless exploration.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.data_layer.team_aliases import get_flag_code
from src.presentation_layer.archive import (
    OUTCOME_LABELS,
    format_result_badge,
    load_archive,
    short_outcome_label,
)
from src.presentation_layer.charts.waterfall import prediction_waterfall
from src.presentation_layer.flags import flag_img
from src.presentation_layer.theme import DARK


def _scoreboard_html(row: pd.Series) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=48, team_name=home)
    af = flag_img(get_flag_code(away), width=48, team_name=away)
    stage = str(row["stage"])
    grp = str(row["group_label"])
    stage_lbl = f"Group {grp}" if stage == "Group" else stage
    venue = str(row.get("venue", "") or "")
    venue_txt = f" · {venue}" if venue else ""
    badge_lbl, badge_cls = format_result_badge(row)

    note_raw = str(row.get("result_note", "") or "")
    if "extra time" in note_raw.lower():
        sub_score = f"{row['advancing_team']} won AET · 90m draw"
    elif "penalt" in note_raw.lower():
        sub_score = f"{row['advancing_team']} won on pens · 90m draw"
    else:
        sub_score = "Full Time · 90 min"

    return f"""
<section class="ed-hero" style="margin-bottom:0.5rem;">
  <div class="ed-eyebrow">
    <span>WC26 · {stage_lbl} · {row['date']}{venue_txt}</span>
    <span class="verdict-badge {badge_cls}">{badge_lbl}</span>
  </div>
  <div style="display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:1.1rem;padding:0.5rem 0;">
    <div style="display:flex;align-items:center;gap:0.75rem;min-width:0;">
      <span>{hf}</span>
      <span style="font-family:var(--ff-display);font-weight:900;font-size:clamp(1.25rem,2.8vw,2.15rem);color:var(--text);letter-spacing:-0.025em;">{home}</span>
    </div>
    <div style="text-align:center;">
      <div style="font-family:var(--ff-mono);font-weight:700;font-size:clamp(1.7rem,3.6vw,2.75rem);color:var(--gold);line-height:1;font-variant-numeric:tabular-nums;">
        {int(row['home_score'])}–{int(row['away_score'])}
      </div>
      <div style="font-family:var(--ff-mono);font-size:0.65rem;color:var(--text-muted);margin-top:6px;text-transform:uppercase;letter-spacing:0.08em;">
        {sub_score}
      </div>
    </div>
    <div style="display:flex;align-items:center;justify-content:flex-end;gap:0.75rem;min-width:0;text-align:right;">
      <span style="font-family:var(--ff-display);font-weight:900;font-size:clamp(1.25rem,2.8vw,2.15rem);color:var(--text);letter-spacing:-0.025em;">{away}</span>
      <span>{af}</span>
    </div>
  </div>
</section>"""


def _split_analysis_html(row: pd.Series) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    pred_lbl = short_outcome_label(str(row["pred_call"]), home, away)
    act_lbl = OUTCOME_LABELS.get(str(row["outcome_90m"]), "—")
    adv = str(row.get("advancing_team", "") or "")
    note = str(row.get("result_note", "") or "")
    rps = float(row["rps"])
    ll = float(row["log_loss"])
    brier = float(row["brier"])
    p_act = float(row["p_actual"])
    cdate = str(row.get("commit_date", ""))[:16].replace("T", " ")

    ko_line = ""
    if bool(row["is_knockout"]) and adv:
        fav = str(row.get("ko_fav_team", ""))
        ko_ok = bool(row.get("is_ko_adv_correct"))
        clean_note = "1–0 AET" if "1-0 aet" in note.lower() else ("penalties" if "penalt" in note.lower() else ("extra time" if "extra time" in note.lower() else "90 min"))
        kcol = "var(--win)" if ko_ok else "var(--loss)"
        ksym = "✓" if ko_ok else "✗"
        ko_line = (
            f'<div style="margin-top:0.85rem;font-family:var(--ff-mono);font-size:0.74rem;color:var(--text-muted);">'
            f'Advancing: <strong style="color:var(--text);">{adv}</strong> ({clean_note}) · '
            f'Favored: {fav} <strong style="color:{kcol};">{ksym}</strong></div>'
        )

    return f"""
<div class="ed-split">
  <div class="ed-split-col">
    <div class="side-panel-label">What Tempo Predicted · Before Kick-Off</div>
    <div class="prob-bar-track" style="height:34px;margin-bottom:0.5rem;"
         role="img" aria-label="{home} {ph:.0%}, Draw {pd_:.0%}, {away} {pa:.0%}">
      <div class="prob-seg seg-home" style="flex:{ph:.4f};">{ph:.0%}</div>
      <div class="prob-seg seg-draw" style="flex:{pd_:.4f};">{pd_:.0%}</div>
      <div class="prob-seg seg-away" style="flex:{pa:.4f};">{pa:.0%}</div>
    </div>
    <div class="prob-bar-labels" style="margin-bottom:0.8rem;">
      <span class="prob-label">{home} win</span>
      <span class="prob-label">Draw</span>
      <span class="prob-label">{away} win</span>
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.78rem;color:var(--text-muted);">
      Top call: <strong style="color:var(--gold);">{pred_lbl}</strong> ({float(row['pred_conf']):.1%})
      · <span class="sha-chip">git:{row['commit_sha']}</span> · {cdate} UTC
    </div>
  </div>
  <div class="ed-split-col">
    <div class="side-panel-label">What Actually Happened · Scoring Metrics</div>
    <div class="ed-kpis" style="grid-template-columns:repeat(3,1fr);border-top:none;padding-top:0;gap:1rem;">
      <div class="ed-kpi">
        <span class="ed-kpi-lbl">Match RPS</span>
        <span class="ed-kpi-val {'ed-kpi-val--win' if rps < 0.222 else ''}" style="font-size:1.7rem;">{rps:.4f}</span>
        <span class="ed-kpi-sub">vs 0.222 uniform</span>
      </div>
      <div class="ed-kpi">
        <span class="ed-kpi-lbl">P(Actual)</span>
        <span class="ed-kpi-val" style="font-size:1.7rem;">{p_act:.1%}</span>
        <span class="ed-kpi-sub">{act_lbl}</span>
      </div>
      <div class="ed-kpi">
        <span class="ed-kpi-lbl">Log-Loss</span>
        <span class="ed-kpi-val" style="font-size:1.7rem;">{ll:.3f}</span>
        <span class="ed-kpi-sub">Brier {brier:.3f}</span>
      </div>
    </div>
    {ko_line}
  </div>
</div>"""


def render(theme=DARK) -> None:
    archive = load_archive()
    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    ordered = archive.sort_values(
        ["has_prematch_pred", "stage_order", "date", "kickoff_time"],
        ascending=[False, False, False, False],
    ).reset_index(drop=True)

    # Support deep-link ?m=<match_id> from Predictions / Bracket / Match Space / Model Report
    url_mid = st.query_params.get("m", "")
    default_idx = 0
    if url_mid:
        hits = ordered.index[ordered["match_id"].astype(str) == str(url_mid)].tolist()
        if hits:
            default_idx = hits[0]

    labels = [
        f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']} ({r['date']})"
        + (" · pre-launch" if not r["has_prematch_pred"] else "")
        for _, r in ordered.iterrows()
    ]

    top_l, top_r = st.columns([1.2, 2.4])
    with top_l:
        st.markdown(
            '<a href="?page=predictions" style="font-family:var(--ff-mono);font-size:0.72rem;'
            'color:var(--text-muted);text-decoration:none;display:inline-block;padding-top:0.55rem;">'
            '← Back to all results</a>',
            unsafe_allow_html=True,
        )
    with top_r:
        sel = st.selectbox(
            "Jump to any match",
            labels,
            index=default_idx,
            label_visibility="collapsed",
            key="md_match_sel_v2",
        )
    cur_idx = labels.index(sel)
    row = ordered.iloc[cur_idx]

    st.markdown(_scoreboard_html(row), unsafe_allow_html=True)

    if not bool(row["has_prematch_pred"]):
        st.markdown(
            '<div class="no-data" style="padding:2.2rem;">'
            '<h3>Played before Tempo launched (June 19, 2026)</h3>'
            '<p>Official score is archived above without a backfilled forecast so our '
            'track record stays strictly out-of-sample.</p></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(_split_analysis_html(row), unsafe_allow_html=True)

        factors = row.get("top_factors", [])
        st.markdown(
            '<div class="sec-heading">Why Tempo leaned that way — Pre-match XGBoost waterfall</div>',
            unsafe_allow_html=True,
        )
        if factors:
            st.plotly_chart(prediction_waterfall(row), width="stretch", key=f"wf_v2_{row['match_id']}")

        st.markdown(
            f'<p class="data-stamp">Model <code>{row.get("model_version", "—")}</code> · '
            f'Commit <code>git:{row.get("commit_sha", "—")}</code> · '
            f'Directional drivers scaled from 33.3% base rate to calibrated home-win probability</p>',
            unsafe_allow_html=True,
        )

    # ── Prev / Next match navigation (Peak-End & Fitts's Law) ────────────────
    prev_idx = (cur_idx - 1) % len(ordered)
    next_idx = (cur_idx + 1) % len(ordered)
    pr, nr = ordered.iloc[prev_idx], ordered.iloc[next_idx]
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;'
        f'margin-top:1.5rem;padding-top:1rem;border-top:1px solid var(--border);'
        f'font-family:var(--ff-mono);font-size:0.72rem;flex-wrap:wrap;">'
        f'<a href="?page=match-detail&m={pr["match_id"]}" style="color:var(--text-muted);text-decoration:none;">'
        f'← {pr["stage"]}: {pr["home_team"]} vs {pr["away_team"]}</a>'
        f'<a href="?page=match-detail&m={nr["match_id"]}" style="color:var(--gold);text-decoration:none;">'
        f'{nr["stage"]}: {nr["home_team"]} vs {nr["away_team"]} →</a></div>',
        unsafe_allow_html=True,
    )
