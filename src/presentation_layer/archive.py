"""
Shared loader & metrics helpers for the verified 2026 World Cup archive.

Single source of truth for post-tournament views across all 6 pages.
Layer boundary: pure read/aggregation over data/archive_wc2026.parquet.
No scikit-learn, xgboost, or training imports.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ARCHIVE_PATH = Path("data/archive_wc2026.parquet")

STAGE_ORDER = ["Group", "R32", "R16", "QF", "SF", "3P", "Final"]
OUTCOME_LABELS = {"H": "Home win", "D": "Draw", "A": "Away win"}


@st.cache_data(ttl=300)
def load_archive() -> pd.DataFrame:
    """Load the 104-match WC2026 archive parquet with parsed top_factors."""
    if not ARCHIVE_PATH.exists():
        return pd.DataFrame()
    df = pd.read_parquet(ARCHIVE_PATH)
    if "top_factors" in df.columns:
        df["top_factors"] = df["top_factors"].apply(
            lambda x: json.loads(x) if isinstance(x, str) else (x if isinstance(x, list) else [])
        )
    return df


def compute_tournament_summary(df: pd.DataFrame) -> dict:
    """Compute honest headline KPIs over the strictly pre-match archived matches."""
    if df.empty:
        return {}
    arch = df[df["has_prematch_pred"]].copy()
    if arch.empty:
        return {}
    ko = arch[arch["is_knockout"]].copy()
    ko_valid = ko[ko["is_ko_adv_correct"].notna()]

    # Theoretical baselines from observed WC2026 class distribution
    freqs = arch["outcome_90m"].value_counts(normalize=True).to_dict()
    fh, fd, fa = freqs.get("H", 1 / 3), freqs.get("D", 1 / 3), freqs.get("A", 1 / 3)
    rps_uniform = fh * (5 / 18) + fd * (1 / 9) + fa * (5 / 18)
    rps_always_home = fd * 0.5 + fa * 1.0

    final_rows = arch[arch["stage"] == "Final"]
    champion = ""
    champ_called = False
    if not final_rows.empty:
        fr = final_rows.iloc[0]
        champion = str(fr["advancing_team"])
        champ_called = bool(fr["is_ko_adv_correct"])

    return {
        "total_matches": int(len(df)),
        "archived_n": int(len(arch)),
        "prelaunch_n": int(len(df) - len(arch)),
        "correct_90m": int(arch["is_correct_90m"].sum()),
        "acc_90m": float(arch["is_correct_90m"].mean()),
        "ko_n": int(len(ko_valid)),
        "ko_correct": int(ko_valid["is_ko_adv_correct"].sum()),
        "ko_acc": float(ko_valid["is_ko_adv_correct"].mean()) if len(ko_valid) else 0.0,
        "mean_rps": float(arch["rps"].mean()),
        "mean_log_loss": float(arch["log_loss"].mean()),
        "mean_brier": float(arch["brier"].mean()),
        "rps_uniform": float(rps_uniform),
        "rps_always_home": float(rps_always_home),
        "champion": champion,
        "champion_called": champ_called,
        "first_pred_date": str(arch["date"].min()),
        "last_pred_date": str(arch["date"].max()),
        "beats_uniform": float(arch["rps"].mean()) < rps_uniform,
        "beats_always_home": float(arch["rps"].mean()) < rps_always_home,
    }


def stage_breakdown(df: pd.DataFrame) -> pd.DataFrame:
    """Return stage-by-stage accuracy, KO advancing rate, and mean RPS."""
    arch = df[df["has_prematch_pred"]].copy()
    if arch.empty:
        return pd.DataFrame()
    rows = []
    for stg in STAGE_ORDER:
        sub = arch[arch["stage"] == stg]
        if sub.empty:
            continue
        ko_sub = sub[sub["is_ko_adv_correct"].notna()]
        rows.append({
            "stage": stg,
            "n": int(len(sub)),
            "correct_90m": int(sub["is_correct_90m"].sum()),
            "acc_90m": float(sub["is_correct_90m"].mean()),
            "ko_correct": int(ko_sub["is_ko_adv_correct"].sum()) if len(ko_sub) else None,
            "ko_n": int(len(ko_sub)) if len(ko_sub) else None,
            "ko_acc": float(ko_sub["is_ko_adv_correct"].mean()) if len(ko_sub) else None,
            "mean_rps": float(sub["rps"].mean()),
            "mean_brier": float(sub["brier"].mean()),
        })
    return pd.DataFrame(rows)


def compute_live_calibration(df: pd.DataFrame, n_bins: int = 5) -> pd.DataFrame:
    """Bin pre-match forecasts across H/D/A to overlay live WC2026 reliability."""
    arch = df[df["has_prematch_pred"]].copy()
    if arch.empty:
        return pd.DataFrame()
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    out = []
    for col, outcome_code, name in [
        ("p_home", "H", "home"),
        ("p_draw", "D", "draw"),
        ("p_away", "A", "away"),
    ]:
        preds = arch[col].astype(float)
        obs = (arch["outcome_90m"] == outcome_code).astype(float)
        cut = pd.cut(preds, bins=bins, include_lowest=True)
        grp = pd.DataFrame({"p": preds, "y": obs, "b": cut}).groupby("b", observed=True)
        for _, g in grp:
            if len(g) == 0:
                continue
            out.append({
                "outcome": name,
                "mean_pred": float(g["p"].mean()),
                "obs_freq": float(g["y"].mean()),
                "bin_count": int(len(g)),
            })
    return pd.DataFrame(out)


def format_result_badge(row: pd.Series) -> tuple[str, str]:
    """Return (label, css_class) for a match card's verdict badge."""
    if not bool(row.get("has_prematch_pred", False)):
        return "PRE-LAUNCH · NO CALL", "verdict-neutral"
    is_hit = bool(row.get("is_correct_90m", False))
    is_ko = bool(row.get("is_knockout", False))
    ko_ok = row.get("is_ko_adv_correct")
    if is_hit:
        return "✓ HIT · 90m", "verdict-hit"
    if is_ko and pd.notna(ko_ok) and bool(ko_ok):
        return "✓ QUALIFIER · 90m D", "verdict-ko"
    return "✗ MISS", "verdict-miss"


def format_score_display(row: pd.Series) -> str:
    """Format score with crisp en-dash and concise ET/pens suffix if applicable."""
    hs = int(row["home_score"])
    as_ = int(row["away_score"])
    base = f"{hs}–{as_}"
    note = str(row.get("result_note", "") or "").lower()
    adv = str(row.get("advancing_team", "") or "")
    if "extra time" in note:
        return f"{base} ({adv} AET)"
    if "penalt" in note:
        return f"{base} ({adv} pens)"
    return base


def short_outcome_label(code: str, home: str, away: str) -> str:
    if code == "H":
        return home
    if code == "A":
        return away
    if code == "D":
        return "Draw"
    return "—"
