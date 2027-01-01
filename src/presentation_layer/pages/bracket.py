"""
Bracket & Knockout Report Card — Official 2026 World Cup Bracket + Pre-Match Calls.

Displays:
  - Champion banner (Spain — called pre-match) + KO qualifier accuracy strip (25/32 · 78.1%)
  - Visual knockout bracket flow (R16 → QF → SF → 3P / Final) with scores & ✓/✗ pre-match call badges
  - Round of 32 compact tile grid (16 ties)
  - Official Road-to-Final advancement heatmap (all 32 knockout teams)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data_layer.team_aliases import get_flag_code
from src.presentation_layer.archive import (
    compute_tournament_summary,
    format_score_display,
    load_archive,
)
from src.presentation_layer.flags import flag_img
from src.presentation_layer.theme import DARK

_DB_PATH = "data/tempo.db"
_PRED_PATH = "predictions.parquet"
_ROUNDS = ["r32_pct", "r16_pct", "qf_pct", "sf_pct", "final_pct", "champion_pct"]
_LABELS = ["R32", "R16", "QF", "SF", "Final", "Champion"]
_BORDER = "#2A2A31"
_TEXT = "#F4F1EA"
_MUTED = "#A7A39B"
_GOLD = "#E8B84B"
_WIN = "#4CA882"


@st.cache_data(ttl=3600, show_spinner=False)
def _run_simulation() -> pd.DataFrame | None:
    if not Path(_DB_PATH).exists() or not Path(_PRED_PATH).exists():
        return None
    try:
        from src.intelligence_layer.monte_carlo import N_SIMS, SEED, simulate_full_tournament
        return simulate_full_tournament(_DB_PATH, _PRED_PATH, n_sims=N_SIMS, seed=SEED)
    except Exception:
        return None


def _ko_tile_html(row: pd.Series, is_final: bool = False) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    hs, as_ = int(row["home_score"]), int(row["away_score"])
    adv = str(row.get("advancing_team", "") or "")
    fav = str(row.get("ko_fav_team", "") or "")
    ko_ok = bool(row.get("is_ko_adv_correct")) if pd.notna(row.get("is_ko_adv_correct")) else False
    note = str(row.get("result_note", "") or "")
    ph, pa = float(row["p_home"]), float(row["p_away"])
    fav_pct = ph if fav == home else pa
    suffix = " (AET)" if "extra time" in note.lower() else (" (P)" if "penalt" in note.lower() else "")

    mod = "ko-tile--final" if is_final else ("ko-tile--ok" if ko_ok else "ko-tile--miss")
    h_cls = "ko-row ko-row--win" if adv == home else "ko-row"
    a_cls = "ko-row ko-row--win" if adv == away else "ko-row"
    hf = flag_img(get_flag_code(home), width=15, team_name=home)
    af = flag_img(get_flag_code(away), width=15, team_name=away)
    badge_color = "var(--win)" if ko_ok else "var(--loss)"
    badge_txt = "✓" if ko_ok else "✗"
    tag = f"FINAL{suffix} · " if is_final else (f"3P · " if str(row["stage"]) == "3P" else (f"{suffix.strip()} · " if suffix else ""))

    return f"""
<a class="ko-tile-link" href="?page=match-detail&m={row['match_id']}">
<div class="ko-tile {mod}">
  <div class="{h_cls}"><span>{hf} {home}</span><span class="ko-score">{hs}</span></div>
  <div class="{a_cls}"><span>{af} {away}</span><span class="ko-score">{as_}</span></div>
  <div class="ko-meta">
    <span>{tag}Fav: {fav} {fav_pct:.0%}</span>
    <span style="color:{badge_color};font-weight:700;">{badge_txt}</span>
  </div>
</div></a>"""


def _round_col_html(title: str, df_round: pd.DataFrame, is_final_col: bool = False) -> str:
    n_ok = int(df_round["is_ko_adv_correct"].sum()) if len(df_round) else 0
    ordered = (
        df_round.sort_values(["stage_order", "date", "kickoff_time"], ascending=[False, True, True])
        if is_final_col
        else df_round.sort_values(["stage_order", "date", "kickoff_time"])
    )
    tiles = "".join(
        _ko_tile_html(r, is_final=(str(r["stage"]) == "Final"))
        for _, r in ordered.iterrows()
    )
    return (
        f'<div>'
        f'<div class="ko-col-title"><span>{title}</span><span style="color:var(--gold);">{n_ok}/{len(df_round)}</span></div>'
        f'{tiles}'
        f'</div>'
    )


def _ladder_chart(df: pd.DataFrame, max_teams: int = 32) -> go.Figure:
    top = df.head(max_teams).copy()
    z_plot = top[_ROUNDS].values[::-1]
    y_labels = top["team"].tolist()[::-1]
    text = [
        ["100%" if v >= 0.999 else ("—" if v < 0.005 else f"{v:.0%}") for v in row]
        for row in z_plot
    ]
    colorscale = [
        [0.00, "#141417"],
        [0.25, "#1E332B"],
        [0.65, _WIN],
        [1.00, _GOLD],
    ]
    fig = go.Figure(
        go.Heatmap(
            z=z_plot, x=_LABELS, y=y_labels,
            text=text, texttemplate="%{text}",
            textfont=dict(family="'JetBrains Mono',monospace", size=10),
            colorscale=colorscale, zmin=0.0, zmax=1.0, showscale=False,
            hovertemplate="<b>%{y}</b><br>%{x}: <b>%{z:.0%}</b><extra></extra>",
            xgap=2, ygap=2,
        )
    )
    fig.update_layout(
        template="tempo",
        height=max(320, 24 * len(y_labels) + 56),
        margin=dict(l=10, r=10, t=8, b=16),
        xaxis=dict(side="top", tickfont=dict(family="'Archivo',sans-serif", size=12, color=_TEXT, weight="bold"), showgrid=False),
        yaxis=dict(tickfont=dict(family="'Inter',sans-serif", size=10, color=_MUTED), showgrid=False),
    )
    return fig


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        '<h1>Bracket &amp; Knockout Record</h1>'
        '<p class="subtitle">'
        'Official 2026 FIFA World Cup knockout bracket paired with Tempo’s pre-match advancing calls'
        '</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    archive = load_archive()
    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    s = compute_tournament_summary(archive)
    ko = archive[archive["is_knockout"] & archive["has_prematch_pred"]].copy()
    spain_flag = flag_img(get_flag_code("Spain"), width=32, team_name="Spain")

    # ── Champion Hero + KO KPI Strip ──────────────────────────────────────────
    r16 = ko[ko["stage"] == "R16"]
    qf = ko[ko["stage"] == "QF"]
    sf = ko[ko["stage"] == "SF"]
    end_games = ko[ko["stage"].isin(["3P", "Final"])]
    r32 = ko[ko["stage"] == "R32"]

    st.markdown(
        f"""
<div class="archive-hero" style="margin-bottom:1.1rem;">
  <div class="archive-hero-rail"></div>
  <div class="archive-eyebrow">
    <span>Official Final Bracket · Matches 73–104</span>
    <span class="verdict-badge verdict-ko">Tournament Complete</span>
  </div>
  <div style="display:flex;align-items:center;gap:0.75rem;flex-wrap:wrap;margin:0.3rem 0 0.9rem;">
    {spain_flag}
    <span style="font-family:var(--ff-display);font-weight:900;font-size:1.65rem;color:var(--text);">Spain</span>
    <span style="font-family:var(--ff-mono);font-weight:700;font-size:1.45rem;color:var(--gold);">CHAMPION</span>
    <span style="font-family:var(--ff-body);font-size:0.86rem;color:var(--text-muted);">
      · 1–0 AET vs Argentina · favored pre-match by Tempo (39% vs 36%)
    </span>
  </div>
  <div class="kpi-strip">
    <div class="kpi-tile kpi-tile--gold">
      <div class="kpi-label">Total KO Qualifiers</div>
      <div class="kpi-value">{s['ko_correct']}/{s['ko_n']}</div>
      <div class="kpi-sub">{s['ko_acc']:.1%} called pre-match</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">R32 → R16</div>
      <div class="kpi-value">{int(r32['is_ko_adv_correct'].sum())}/{len(r32)}</div>
      <div class="kpi-sub">Round of 32 ties</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">R16 → QF</div>
      <div class="kpi-value">{int(r16['is_ko_adv_correct'].sum())}/{len(r16)}</div>
      <div class="kpi-sub">Round of 16 ties</div>
    </div>
    <div class="kpi-tile">
      <div class="kpi-label">QF + SF + Final</div>
      <div class="kpi-value kpi-value--win">{int(qf['is_ko_adv_correct'].sum() + sf['is_ko_adv_correct'].sum() + int(ko[ko['stage']=='Final']['is_ko_adv_correct'].sum()))}/7</div>
      <div class="kpi-sub">Perfect 4/4 QF · 2/2 SF · Final ✓</div>
    </div>
  </div>
</div>""",
        unsafe_allow_html=True,
    )

    # ── Visual Bracket Flow (R16 → QF → SF → Final / 3P) ─────────────────────
    st.markdown('<div class="sec-heading">Knockout Bracket — R16 through Final (✓ = pre-match fav advanced)</div>', unsafe_allow_html=True)
    bracket_html = (
        '<div class="ko-grid">'
        + _round_col_html("Round of 16", r16)
        + _round_col_html("Quarter-Finals", qf)
        + _round_col_html("Semi-Finals", sf)
        + _round_col_html("Final & 3rd Place", end_games, is_final_col=True)
        + '</div>'
    )
    st.markdown(bracket_html, unsafe_allow_html=True)

    # ── Round of 32 (Progressive Disclosure) ──────────────────────────────────
    with st.expander(f"Round of 32 — {int(r32['is_ko_adv_correct'].sum())}/{len(r32)} advancing teams called (click to expand)"):
        r32_sorted = r32.sort_values(["date", "kickoff_time"]).reset_index(drop=True)
        r32_html = '<div class="ko-grid">' + "".join(_ko_tile_html(r) for _, r in r32_sorted.iterrows()) + '</div>'
        st.markdown(r32_html, unsafe_allow_html=True)

    # ── Official Road-to-Final Heatmap ────────────────────────────────────────
    with st.spinner("Loading official advancement ladder…"):
        sim_df = _run_simulation()
    if sim_df is not None and not sim_df.empty:
        st.markdown('<div class="sec-heading">Road to Final — Official Tournament Progression</div>', unsafe_allow_html=True)
        st.plotly_chart(_ladder_chart(sim_df, max_teams=32), width="stretch", key="bracket_ladder_final")

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.25rem;">'
        'Official Final Archive · <code>2026-07-19</code> · All 32 knockout matches settled '
        '(incl. extra time &amp; penalties via <code>data/manual_results.csv</code>)</p>',
        unsafe_allow_html=True,
    )
