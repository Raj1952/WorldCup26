"""
Match Space — Side-by-Side Predicted vs. Actual Outcome Space.

Left ternary:  Every archived match placed at its pre-match (p_home, p_draw, p_away),
               colored by PREDICTED favorite (green=Home, blue=Draw, red=Away).
Right ternary: The EXACT same points placed at their pre-match coordinates,
               colored by what ACTUALLY happened (90-min result).
Below:         Interactive match inspector + 3×3 Confusion Matrix heatmap.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data_layer.team_aliases import get_flag_code
from src.presentation_layer.archive import (
    OUTCOME_LABELS,
    format_result_badge,
    format_score_display,
    load_archive,
    short_outcome_label,
)
from src.presentation_layer.flags import flag_img
from src.presentation_layer.theme import DARK

_BG = "rgba(0,0,0,0)"
_SURFACE = "#141417"
_BORDER = "#2A2A31"
_TEXT = "#F4F1EA"
_MUTED = "#A7A39B"
_GOLD = "#E8B84B"
_WIN = "#4CA882"
_DRAW = "#6B8ABF"
_LOSS = "#C9645C"
_MONO = "JetBrains Mono, monospace"
_BODY = "Inter, sans-serif"

_COLOR_MAP = {"H": _WIN, "D": _DRAW, "A": _LOSS}
_SK = "ms_archive_selected"


def _build_ternary(df: pd.DataFrame, color_col: str, selected_idx: int | None = None, show_hit_ring: bool = False) -> go.Figure:
    colors = [_COLOR_MAP.get(str(r[color_col]), _MUTED) for _, r in df.iterrows()]
    conf = df[["p_home", "p_draw", "p_away"]].max(axis=1)
    sizes = (9 + 15 * (conf - 0.33) / 0.67).clip(lower=9, upper=24).tolist()

    line_colors = []
    line_widths = []
    for i, (_, r) in enumerate(df.iterrows()):
        if selected_idx is not None and i == selected_idx:
            line_colors.append(_GOLD)
            line_widths.append(3.2)
        elif show_hit_ring:
            line_colors.append("#F4F1EA" if bool(r["is_correct_90m"]) else "#111114")
            line_widths.append(1.6 if bool(r["is_correct_90m"]) else 1.0)
        else:
            line_colors.append("#111114")
            line_widths.append(1.0)

    hover = []
    for _, r in df.iterrows():
        pred_lbl = short_outcome_label(str(r["pred_call"]), str(r["home_team"]), str(r["away_team"]))
        act_lbl = OUTCOME_LABELS.get(str(r["outcome_90m"]), "—")
        verdict = "✓ HIT" if bool(r["is_correct_90m"]) else "✗ MISS"
        hover.append(
            f"<b>{r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']}</b><br>"
            f"{r['stage']} · {r['date']}<br>"
            f"Pred: {float(r['p_home']):.0%} / {float(r['p_draw']):.0%} / {float(r['p_away']):.0%} ({pred_lbl})<br>"
            f"Actual: {act_lbl} · <b>{verdict}</b><br>"
            f"RPS: {float(r['rps']):.3f}"
        )

    fig = go.Figure(
        go.Scatterternary(
            a=df["p_home"].tolist(),
            b=df["p_draw"].tolist(),
            c=df["p_away"].tolist(),
            mode="markers",
            marker=dict(
                size=sizes,
                color=colors,
                opacity=0.88,
                line=dict(color=line_colors, width=line_widths),
            ),
            text=hover,
            customdata=list(range(len(df))),
            hovertemplate="%{text}<extra></extra>",
        )
    )
    ax_cfg = dict(
        tickfont=dict(family=_MONO, size=9, color=_MUTED),
        gridcolor=_BORDER,
        linecolor=_BORDER,
        tickvals=[0.25, 0.5, 0.75],
        ticktext=["25%", "50%", "75%"],
    )
    fig.update_layout(
        template="tempo",
        height=400,
        margin=dict(l=28, r=28, t=34, b=28),
        paper_bgcolor=_BG,
        ternary=dict(
            bgcolor="rgba(20,20,23,0.7)",
            sum=1,
            aaxis=dict(title=dict(text="Home Win", font=dict(color=_WIN, size=11, family=_BODY)), **ax_cfg),
            baxis=dict(title=dict(text="Draw", font=dict(color=_DRAW, size=11, family=_BODY)), **ax_cfg),
            caxis=dict(title=dict(text="Away Win", font=dict(color=_LOSS, size=11, family=_BODY)), **ax_cfg),
        ),
        showlegend=False,
    )
    return fig


def _confusion_matrix_fig(df: pd.DataFrame) -> go.Figure:
    order = ["H", "D", "A"]
    labels = ["Home Win", "Draw", "Away Win"]
    mat = np.zeros((3, 3), dtype=int)
    for _, r in df.iterrows():
        pi = order.index(str(r["pred_call"]))
        ai = order.index(str(r["outcome_90m"]))
        mat[pi, ai] += 1

    text = [[f"{mat[r, c]}" for c in range(3)] for r in range(3)]
    fig = go.Figure(
        go.Heatmap(
            z=mat[::-1],
            x=labels,
            y=labels[::-1],
            text=text[::-1],
            texttemplate="%{text}",
            textfont=dict(family=_MONO, size=15, color=_TEXT),
            colorscale=[
                [0.0, "#141417"],
                [0.25, "#1E332B"],
                [0.65, "#326F57"],
                [1.0, _WIN],
            ],
            showscale=False,
            hovertemplate="Predicted: %{y}<br>Actual: %{x}<br>Matches: <b>%{z}</b><extra></extra>",
            xgap=3,
            ygap=3,
        )
    )
    fig.update_layout(
        template="tempo",
        height=265,
        margin=dict(l=12, r=12, t=22, b=16),
        xaxis=dict(title="Actual 90-min Outcome", side="top", tickfont=dict(color=_TEXT, size=11), showgrid=False),
        yaxis=dict(title="Predicted Call", tickfont=dict(color=_TEXT, size=11), showgrid=False),
    )
    return fig


def _selected_comparison_html(row: pd.Series) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    hf = flag_img(get_flag_code(home), width=22, team_name=home)
    af = flag_img(get_flag_code(away), width=22, team_name=away)
    badge_lbl, badge_cls = format_result_badge(row)
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    act_code = str(row["outcome_90m"])
    pred_lbl = short_outcome_label(str(row["pred_call"]), home, away)
    act_lbl = short_outcome_label(act_code, home, away)
    score_txt = format_score_display(row)
    mid = str(row["match_id"])
    return f"""
<div class="ed-split">
  <div class="ed-split-col">
    <div class="side-panel-label">Pre-Match Space · git:{row['commit_sha']}</div>
    <div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;margin-bottom:0.6rem;">
      <span style="font-family:var(--ff-display);font-weight:800;font-size:1.05rem;color:var(--text);">
        {hf} {home} vs {away} {af}
      </span>
      <span class="verdict-badge {badge_cls}">{badge_lbl}</span>
    </div>
    <div class="prob-bar-track" style="height:26px;margin-bottom:0.5rem;">
      <div class="prob-seg seg-home" style="flex:{ph:.4f};">{ph:.0%}</div>
      <div class="prob-seg seg-draw" style="flex:{pd_:.4f};">{pd_:.0%}</div>
      <div class="prob-seg seg-away" style="flex:{pa:.4f};">{pa:.0%}</div>
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.72rem;color:var(--text-muted);">
      Favored: <strong style="color:var(--text);">{pred_lbl}</strong> ({float(row['pred_conf']):.1%}) · {row['stage']} · {row['date']}
    </div>
  </div>
  <div class="ed-split-col">
    <div class="side-panel-label">Actual Outcome on Pitch</div>
    <div style="display:flex;align-items:baseline;justify-content:space-between;gap:0.5rem;margin-bottom:0.45rem;">
      <span style="font-family:var(--ff-mono);font-weight:700;font-size:1.65rem;color:var(--gold);">{score_txt}</span>
      <span style="font-family:var(--ff-mono);font-size:0.8rem;color:var(--text);">{act_lbl}</span>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:0.9rem;font-family:var(--ff-mono);font-size:0.72rem;color:var(--text-muted);margin-bottom:0.65rem;">
      <span>P(actual): <strong style="color:var(--text);">{float(row['p_actual']):.1%}</strong></span>
      <span>RPS: <strong style="color:var(--text);">{float(row['rps']):.4f}</strong></span>
      <span>Log-Loss: <strong style="color:var(--text);">{float(row['log_loss']):.3f}</strong></span>
    </div>
    <a href="?page=match-detail&m={mid}" style="font-family:var(--ff-mono);font-size:0.7rem;color:var(--gold);text-decoration:none;">
      Open full Match Detail &amp; waterfall →
    </a>
  </div>
</div>"""


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        '<h1>Match Space — Predicted vs. Actual</h1>'
        '<p class="subtitle">'
        'Every dot sits at its pre-match probability coordinates. Left shows who Tempo favored; '
        'right reveals what actually happened on the pitch.'
        '</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    archive = load_archive()
    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    arch = archive[archive["has_prematch_pred"]].sort_values(["date", "kickoff_time"]).reset_index(drop=True)
    hits_n = int(arch["is_correct_90m"].sum())
    miss_n = len(arch) - hits_n

    # ── Stage filter ──────────────────────────────────────────────────────────
    f_col, l_col = st.columns([2, 3])
    with f_col:
        stage_sel = st.radio(
            "Stage filter",
            ["All (76)", "Group (44)", "Knockout (32)"],
            horizontal=True,
            label_visibility="collapsed",
            key="ms_stage_filter",
        )
    if stage_sel.startswith("Group"):
        view = arch[~arch["is_knockout"]].reset_index(drop=True)
    elif stage_sel.startswith("Knockout"):
        view = arch[arch["is_knockout"]].reset_index(drop=True)
    else:
        view = arch

    with l_col:
        st.markdown(
            f'<div style="display:flex;justify-content:flex-end;gap:0.9rem;align-items:center;'
            f'padding-top:0.35rem;font-family:var(--ff-mono);font-size:0.7rem;color:var(--text-muted);">'
            f'<span><span style="color:var(--win);">●</span> Home</span>'
            f'<span><span style="color:var(--draw);">●</span> Draw</span>'
            f'<span><span style="color:var(--loss);">●</span> Away</span>'
            f'<span>· {hits_n} hits / {miss_n} misses</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    selected = st.session_state.get(_SK)
    if selected is not None and selected >= len(view):
        selected = None

    # ── Side-by-side Dual Ternary ─────────────────────────────────────────────
    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown(
            '<div class="sec-heading">Predicted Space · colored by model pick</div>',
            unsafe_allow_html=True,
        )
        fig_pred = _build_ternary(view, "pred_call", selected_idx=selected, show_hit_ring=False)
        st.plotly_chart(fig_pred, width="stretch", key="ms_tern_pred")

    with col_right:
        st.markdown(
            '<div class="sec-heading">Actual Outcome Space · colored by real result</div>',
            unsafe_allow_html=True,
        )
        fig_act = _build_ternary(view, "outcome_90m", selected_idx=selected, show_hit_ring=True)
        st.plotly_chart(fig_act, width="stretch", key="ms_tern_act")

    # ── Match selector + side-by-side inspector ───────────────────────────────
    labels = [
        f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']} ({r['date']})"
        for _, r in view.iterrows()
    ]
    default_idx = selected if selected is not None else len(labels) - 1
    chosen = st.selectbox(
        "Inspect match",
        labels,
        index=max(0, min(default_idx, len(labels) - 1)),
        key="ms_inspect_select",
    )
    sel_pos = labels.index(chosen)
    st.session_state[_SK] = sel_pos
    st.markdown(_selected_comparison_html(view.iloc[sel_pos]), unsafe_allow_html=True)

    # ── Confusion Matrix + Distribution insights ──────────────────────────────
    c_cm, c_note = st.columns([1.2, 1])
    with c_cm:
        st.markdown(
            '<div class="sec-heading">Confusion Matrix (90-min Predicted vs. Actual)</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(_confusion_matrix_fig(view), width="stretch", key="ms_cm")
    with c_note:
        st.markdown(
            '<div class="sec-heading">Why draws sit near the center</div>',
            unsafe_allow_html=True,
        )
        is_hit = view["is_correct_90m"].fillna(False).astype(bool)
        n_draws_actual = int((view["outcome_90m"] == "D").sum())
        n_draws_pred = int((view["pred_call"] == "D").sum())
        avg_p_hit = float(view.loc[is_hit, "p_actual"].mean()) if is_hit.any() else 0.0
        avg_p_miss = float(view.loc[~is_hit, "p_actual"].mean()) if (~is_hit).any() else 0.0
        draw_word = "time" if n_draws_pred == 1 else "times"
        st.markdown(
            f'<div class="side-panel" style="margin-top:0.35rem;border:none;padding-left:0;background:transparent;">'
            f'<p style="font-size:0.88rem;color:var(--text-muted);line-height:1.6;margin:0 0 1rem;">'
            f'Under proper scoring rules (RPS / log-loss), a calibrated model rarely picks Draw as the '
            f'single likeliest outcome. In this slice, <strong style="color:var(--text);">{n_draws_actual}</strong> '
            f'matches finished level while Draw was the top pick <strong style="color:var(--text);">{n_draws_pred}</strong> {draw_word}.</p>'
            f'<div class="ed-kpis" style="grid-template-columns:1fr 1fr;">'
            f'<div class="ed-kpi"><span class="ed-kpi-lbl">Avg P(actual) on hits</span>'
            f'<span class="ed-kpi-val ed-kpi-val--win">{avg_p_hit:.1%}</span></div>'
            f'<div class="ed-kpi"><span class="ed-kpi-lbl">Avg P(actual) on misses</span>'
            f'<span class="ed-kpi-val" style="color:var(--loss);">{avg_p_miss:.1%}</span></div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.5rem;">'
        '76 git-verified pre-match forecasts (Jun 19–Jul 19, 2026) · '
        'White border on right ternary marks exact 90-min hits</p>',
        unsafe_allow_html=True,
    )
