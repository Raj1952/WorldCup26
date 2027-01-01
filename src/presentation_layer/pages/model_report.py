"""
Model Report — Dual Audit: Live WC2026 Pre-Match Record vs. Historical Holdout.

Proves generalization: compares Tempo's 76 strictly pre-match WC2026 forecasts
directly against its 5,935-match chronological holdout benchmark, plus stage
breakdown, cumulative tournament RPS trajectory, live reliability overlay,
biggest hits & upsets, and the full model registry.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.intelligence_layer.registry import list_registry
from src.presentation_layer.archive import (
    compute_live_calibration,
    compute_tournament_summary,
    format_score_display,
    load_archive,
    stage_breakdown,
)
from src.presentation_layer.theme import DARK

_REPORTS = Path("artifacts/reports")

_WIN = "#4CA882"
_DRAW = "#6B8ABF"
_LOSS = "#C9645C"
_GOLD = "#E8B84B"
_TEXT = "#F4F1EA"
_MUTED = "#A7A39B"
_SURF = "#141417"
_BORDER = "#2A2A31"
_MONO = "JetBrains Mono, monospace"
_BODY = "Inter, sans-serif"


def _load_holdout_summary() -> dict:
    p = _REPORTS / "holdout_summary.parquet"
    if not p.exists():
        return {}
    try:
        return pd.read_parquet(p).iloc[0].to_dict()
    except Exception:
        return {}


def _load_holdout_calibration() -> tuple[pd.DataFrame, pd.DataFrame]:
    cal_p = _REPORTS / "holdout_calibration.parquet"
    conf_p = _REPORTS / "holdout_confidence.parquet"
    cal = pd.read_parquet(cal_p) if cal_p.exists() else pd.DataFrame()
    conf = pd.read_parquet(conf_p) if conf_p.exists() else pd.DataFrame()
    return cal, conf


def _dual_audit_html(live: dict, holdout: dict) -> str:
    h_rps = holdout.get("rps_test")
    h_ll = holdout.get("log_loss_test")
    h_brier = holdout.get("brier_test")
    h_acc = holdout.get("accuracy_test")
    h_n = holdout.get("n_test")
    h_rps_s = f"{h_rps:.4f}" if h_rps is not None else "—"
    beat_holdout = (h_rps is not None) and (live["mean_rps"] < h_rps)
    delta_txt = (
        f"✓ beat holdout by {h_rps - live['mean_rps']:.4f}"
        if beat_holdout
        else f"within {live['mean_rps'] - (h_rps or 0):.4f} of holdout"
    )
    return f"""
<div class="ed-split" style="margin-top:0.25rem;">
  <div class="ed-split-col">
    <div class="side-panel-label" style="color:var(--gold);">Live 2026 World Cup · Strictly Pre-Match (n = {live['archived_n']})</div>
    <div style="display:flex;align-items:baseline;gap:0.9rem;flex-wrap:wrap;margin-bottom:0.55rem;">
      <span style="font-family:var(--ff-mono);font-size:clamp(2.2rem,4vw,3rem);font-weight:700;color:var(--gold);line-height:1;font-variant-numeric:tabular-nums;">
        {live['mean_rps']:.4f}
      </span>
      <span class="verdict-badge verdict-hit">{delta_txt}</span>
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.74rem;color:var(--text-muted);line-height:1.75;">
      1X2 Acc (90m): <strong style="color:var(--text);">{live['acc_90m']:.1%}</strong> ({live['correct_90m']}/{live['archived_n']}) ·
      KO: <strong style="color:var(--text);">{live['ko_acc']:.1%}</strong> ({live['ko_correct']}/{live['ko_n']})<br>
      Log-Loss: <strong style="color:var(--text);">{live['mean_log_loss']:.4f}</strong> ·
      Brier: <strong style="color:var(--text);">{live['mean_brier']:.4f}</strong> ·
      vs Uniform <strong style="color:var(--win);">{live['rps_uniform']:.3f}</strong>
    </div>
  </div>
  <div class="ed-split-col">
    <div class="side-panel-label">Historical Holdout · Untouched Test Split (n = {int(h_n):,})</div>
    <div style="display:flex;align-items:baseline;gap:0.9rem;flex-wrap:wrap;margin-bottom:0.55rem;">
      <span style="font-family:var(--ff-mono);font-size:clamp(2.2rem,4vw,3rem);font-weight:700;color:var(--text);line-height:1;font-variant-numeric:tabular-nums;">
        {h_rps_s}
      </span>
      <span class="verdict-badge verdict-neutral">Pre-tournament baseline</span>
    </div>
    <div style="font-family:var(--ff-mono);font-size:0.74rem;color:var(--text-muted);line-height:1.75;">
      1X2 Acc (secondary): <strong style="color:var(--text);">{f'{h_acc:.1%}' if h_acc is not None else '—'}</strong><br>
      Log-Loss: <strong style="color:var(--text);">{f'{h_ll:.4f}' if h_ll is not None else '—'}</strong> ·
      Brier: <strong style="color:var(--text);">{f'{h_brier:.4f}' if h_brier is not None else '—'}</strong> ·
      <code style="font-size:0.66rem;">{str(holdout.get('model_version','—'))}</code>
    </div>
  </div>
</div>"""


def _stage_rps_chart(sdf: pd.DataFrame, rps_uniform: float) -> go.Figure:
    colors = [_WIN if v < rps_uniform else _LOSS for v in sdf["mean_rps"]]
    text = [
        f"{r['mean_rps']:.3f} ({int(r['correct_90m'])}/{int(r['n'])})"
        for _, r in sdf.iterrows()
    ]
    fig = go.Figure(
        go.Bar(
            x=sdf["mean_rps"],
            y=sdf["stage"],
            orientation="h",
            marker=dict(color=colors, opacity=0.88, line=dict(width=0)),
            text=text,
            textposition="inside",
            insidetextanchor="end",
            textfont=dict(family=_MONO, size=10, color="#0B0F0D"),
            hovertemplate="<b>%{y}</b><br>Mean RPS: %{x:.4f}<extra></extra>",
        )
    )
    fig.add_shape(
        type="line",
        xref="x", yref="paper",
        x0=rps_uniform, x1=rps_uniform, y0=0, y1=1,
        line=dict(color=_GOLD, width=1.6, dash="dot"),
        layer="below",
    )
    fig.add_annotation(
        x=rps_uniform, y=1.03, xref="x", yref="paper",
        text=f"Uniform {rps_uniform:.3f}", showarrow=False,
        font=dict(family=_MONO, size=10, color=_GOLD),
    )
    fig.update_layout(
        template="tempo",
        height=300,
        margin=dict(l=12, r=24, t=34, b=16),
        xaxis=dict(title="Mean RPS (lower = better)", range=[0, max(0.32, float(sdf["mean_rps"].max()) + 0.04)], gridcolor=_BORDER),
        yaxis=dict(autorange="reversed", showgrid=False),
    )
    return fig


def _cumulative_rps_chart(arch: pd.DataFrame, rps_uniform: float) -> go.Figure:
    ordered = arch.sort_values(["date", "kickoff_time"]).reset_index(drop=True)
    ordered["cum_rps"] = ordered["rps"].expanding().mean()
    ordered["idx"] = ordered.index + 1

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ordered["idx"],
            y=ordered["rps"],
            mode="markers",
            name="Single match RPS",
            marker=dict(
                size=6,
                color=[_WIN if ok else _LOSS for ok in ordered["is_correct_90m"]],
                opacity=0.65,
            ),
            text=[
                f"{r['stage']} · {r['home_team']} {int(r['home_score'])}–{int(r['away_score'])} {r['away_team']}<br>RPS: {r['rps']:.3f}"
                for _, r in ordered.iterrows()
            ],
            hovertemplate="%{text}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["idx"],
            y=ordered["cum_rps"],
            mode="lines",
            name="Cumulative mean RPS",
            line=dict(color=_GOLD, width=2.8),
            hovertemplate="Match #%{x}<br>Running RPS: <b>%{y:.4f}</b><extra></extra>",
        )
    )
    fig.add_hline(
        y=rps_uniform,
        line_dash="dot",
        line_color=_MUTED,
        line_width=1.4,
        annotation_text=f"Uniform {rps_uniform:.3f}",
        annotation_position="top right",
        annotation_font=dict(family=_MONO, size=10, color=_MUTED),
    )
    fig.update_layout(
        template="tempo",
        height=300,
        margin=dict(l=12, r=16, t=24, b=18),
        legend=dict(orientation="h", y=1.12, x=0, bgcolor="rgba(0,0,0,0)", font=dict(color=_MUTED, size=11)),
        xaxis=dict(title="Chronological pre-match forecast # (Jun 19 → Jul 19)", gridcolor=_BORDER),
        yaxis=dict(title="RPS (lower = better)", range=[0, 0.62], gridcolor=_BORDER),
    )
    return fig


def _reliability_diagram(cal_hist: pd.DataFrame, live_cal: pd.DataFrame, conf_df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(
        rows=2, cols=1, row_heights=[0.68, 0.32], vertical_spacing=0.11,
        subplot_titles=["Reliability Diagram — Holdout (lines) + Live WC2026 (diamonds)", "Holdout Confidence Distribution"],
    )
    for outcome, label, color in [("home", "Home Win", _WIN), ("draw", "Draw", _DRAW), ("away", "Away Win", _LOSS)]:
        sub = cal_hist[cal_hist["outcome"] == outcome].dropna(subset=["mean_pred", "obs_freq"])
        if not sub.empty:
            fig.add_trace(
                go.Scatter(
                    x=sub["mean_pred"], y=sub["obs_freq"], mode="lines+markers",
                    name=f"{label} (holdout)", line=dict(color=color, width=2),
                    marker=dict(size=6, color=color, opacity=0.75),
                    hovertemplate=f"<b>{label} Holdout</b><br>Pred: %{{x:.0%}} · Obs: %{{y:.0%}}<extra></extra>",
                ),
                row=1, col=1,
            )
        if not live_cal.empty:
            lsub = live_cal[live_cal["outcome"] == outcome]
            if not lsub.empty:
                fig.add_trace(
                    go.Scatter(
                        x=lsub["mean_pred"], y=lsub["obs_freq"], mode="markers",
                        name=f"{label} (WC26)",
                        marker=dict(size=10, color=color, symbol="diamond", line=dict(color=_TEXT, width=1.1)),
                        customdata=lsub[["bin_count"]].values,
                        hovertemplate=f"<b>{label} WC26</b><br>Pred: %{{x:.0%}} · Obs: %{{y:.0%}} · n=%{{customdata[0]}}<extra></extra>",
                    ),
                    row=1, col=1,
                )

    fig.add_trace(
        go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect calibration",
                   line=dict(color=_GOLD, width=1.5, dash="dot"), hoverinfo="skip"),
        row=1, col=1,
    )
    if not conf_df.empty:
        fig.add_trace(
            go.Histogram(x=conf_df["confidence"], nbinsx=24, marker_color=_DRAW, opacity=0.78, showlegend=False),
            row=2, col=1,
        )

    ax = dict(gridcolor=_BORDER, color=_MUTED, tickfont=dict(family=_MONO, size=10, color=_MUTED), linecolor=_BORDER)
    fig.update_layout(
        template="tempo", height=560, margin=dict(l=12, r=12, t=92, b=12),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.08, xanchor="center", x=0.5,
            bgcolor="rgba(0,0,0,0)", font=dict(color=_MUTED, size=10),
        ),
    )
    fig.update_xaxes(**ax)
    fig.update_yaxes(**ax)
    fig.update_xaxes(range=[-0.02, 1.04], tickformat=".0%", row=1, col=1)
    fig.update_yaxes(range=[-0.04, 1.08], tickformat=".0%", row=1, col=1)
    fig.update_xaxes(tickformat=".0%", title_text="Max predicted probability", row=2, col=1)
    fig.update_yaxes(title_text="Matches", row=2, col=1)
    for ann in fig["layout"]["annotations"]:
        ann["font"] = dict(size=12, color=_MUTED, family=_BODY)
    return fig


def _mini_board_html(df: pd.DataFrame, title: str, accent: str) -> str:
    rows_html = ""
    for _, r in df.iterrows():
        score = format_score_display(r)
        rows_html += (
            f'<a class="lb-row" href="?page=match-detail&m={r["match_id"]}">'
            f'<span style="color:var(--text);"><strong>{r["home_team"]}</strong> {score} '
            f'<strong>{r["away_team"]}</strong> '
            f'<span style="color:var(--text-muted);font-family:var(--ff-mono);font-size:0.64rem;">{r["stage"]}</span></span>'
            f'<span style="font-family:var(--ff-mono);font-size:0.68rem;color:{accent};white-space:nowrap;">'
            f'P {float(r["p_actual"]):.0%} · RPS {float(r["rps"]):.3f}</span></a>'
        )
    return (
        f'<div style="padding-top:0.2rem;">'
        f'<div class="side-panel-label" style="color:{accent};margin-bottom:0.35rem;">{title}</div>'
        f'<div style="border-top:1px solid var(--border);">{rows_html}</div>'
        f'</div>'
    )


def render(theme=DARK) -> None:
    st.markdown(
        '<div class="page-header">'
        '<h1>Model Report — Live Audit</h1>'
        '<p class="subtitle">'
        'Comparing pre-tournament holdout metrics against 76 real, git-verified World Cup 2026 forecasts'
        '</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    archive = load_archive()
    holdout = _load_holdout_summary()
    cal_df, conf_df = _load_holdout_calibration()
    registry = list_registry()

    if archive.empty:
        st.info("Archive not available yet. Run `python scripts/build_wc2026_archive.py`.")
        return

    arch = archive[archive["has_prematch_pred"]].copy()
    live = compute_tournament_summary(archive)
    st.markdown(_dual_audit_html(live, holdout), unsafe_allow_html=True)

    # ── Stage breakdown + cumulative RPS ──────────────────────────────────────
    c_stage, c_cum = st.columns([1, 1.2])
    with c_stage:
        st.markdown('<div class="sec-heading">Performance by Stage (RPS vs Uniform)</div>', unsafe_allow_html=True)
        sdf = stage_breakdown(archive)
        st.plotly_chart(_stage_rps_chart(sdf, live["rps_uniform"]), width="stretch", key="mr_stage_rps")
    with c_cum:
        st.markdown('<div class="sec-heading">Cumulative Tournament RPS Trajectory</div>', unsafe_allow_html=True)
        st.plotly_chart(_cumulative_rps_chart(arch, live["rps_uniform"]), width="stretch", key="mr_cum_rps")

    # ── Reliability Diagram ───────────────────────────────────────────────────
    st.markdown('<div class="sec-heading">Calibration — Holdout &amp; Live WC2026 Overlay</div>', unsafe_allow_html=True)
    if not cal_df.empty:
        live_cal = compute_live_calibration(archive, n_bins=5)
        st.plotly_chart(_reliability_diagram(cal_df, live_cal, conf_df), width="stretch", key="mr_rel")

    # ── Biggest Hits & Biggest Upsets ─────────────────────────────────────────
    st.markdown('<div class="sec-heading">Honest Track Record — Best Calls &amp; Biggest Upsets</div>', unsafe_allow_html=True)
    best_hits = arch[arch["is_correct_90m"]].sort_values("rps", ascending=True).head(5)
    upsets = arch.sort_values("p_actual", ascending=True).head(5)
    ch, cu = st.columns(2)
    with ch:
        st.markdown(_mini_board_html(best_hits, "Top 5 Most Accurate Calls", "var(--win)"), unsafe_allow_html=True)
    with cu:
        st.markdown(_mini_board_html(upsets, "Top 5 Biggest Upsets Missed", "var(--loss)"), unsafe_allow_html=True)

    # ── Registry table (Progressive Disclosure) ───────────────────────────────
    if registry:
        with st.expander(f"Inspect full Model Registry ({len(registry)} verified artifacts)"):
            reg_rows = [
                {
                    "Version": r.get("version", ""),
                    "Type": r.get("model_type", ""),
                    "Log-Loss": f"{r.get('log_loss_test', 0):.4f}",
                    "Brier": f"{r.get('brier_test', 0):.4f}",
                    "Accuracy": f"{r.get('accuracy_test', 0):.1%}",
                    "Train N": f"{r.get('n_train', 0):,}",
                    "Created": str(r.get("created_at", ""))[:19],
                }
                for r in reversed(registry)
            ]
            st.dataframe(pd.DataFrame(reg_rows), width="stretch", hide_index=True)

    st.markdown(
        '<p class="data-stamp" style="margin-top:1.25rem;">'
        '2026 Final Archive · Live WC2026 RPS computed on 76 git-verified pre-match forecasts '
        '(Jun 19–Jul 19, 2026)</p>',
        unsafe_allow_html=True,
    )
