"""
Build data/archive_wc2026.parquet — the verified post-tournament archive
combining all 104 official FIFA World Cup 2026 match results with their
strictly pre-match, git-committed predictions (where available).

Integrity rules:
  - Only snapshots from commits dated <= match_date qualify as pre-match.
  - Each match uses its LATEST strictly pre-match snapshot (closest to kickoff).
  - The 28 matches played before Tempo's first commit (2026-06-11 to 2026-06-18)
    are recorded with actual scores and has_prematch_pred=False — never backfilled.
  - All RPS, log-loss, and Brier scores are computed on the 90-minute outcome;
    KO advancing accuracy uses official winners (incl. ET/penalties via manual_results.csv).

Usage:
    python scripts/build_wc2026_archive.py
"""

from __future__ import annotations

import io
import json
import math
import sqlite3
import subprocess
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "data" / "tempo.db"
MANUAL_CSV = REPO_ROOT / "data" / "manual_results.csv"
OUT_PATH = REPO_ROOT / "data" / "archive_wc2026.parquet"

_STAGE_ORDER = {
    "Group": 0, "R32": 1, "R16": 2, "QF": 3, "SF": 4, "3P": 5, "Final": 6,
}


def _rps(p_h: float, p_d: float, outcome: str) -> float:
    y0 = 1.0 if outcome == "H" else 0.0
    y1 = 1.0 if outcome in ("H", "D") else 0.0
    return 0.5 * ((p_h - y0) ** 2 + (p_h + p_d - y1) ** 2)


def _brier(p_h: float, p_d: float, p_a: float, outcome: str) -> float:
    yh = 1.0 if outcome == "H" else 0.0
    yd = 1.0 if outcome == "D" else 0.0
    ya = 1.0 if outcome == "A" else 0.0
    return ((p_h - yh) ** 2 + (p_d - yd) ** 2 + (p_a - ya) ** 2) / 3.0


def _log_loss(p_actual: float) -> float:
    return -math.log(max(min(p_actual, 1.0), 1e-12))


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    fixtures = pd.read_sql(
        "SELECT match_id, date, kickoff_time, home_team, away_team, "
        "       group_label, venue, home_score, away_score "
        "FROM wc2026_fixtures "
        "ORDER BY date ASC, kickoff_time ASC, group_label ASC",
        conn,
    )
    conn.close()

    assert len(fixtures) == 104, f"Expected 104 canonical WC2026 fixtures, got {len(fixtures)}"

    manual_winners: dict[str, str] = {}
    manual_notes: dict[str, str] = {}
    if MANUAL_CSV.exists():
        mdf = pd.read_csv(MANUAL_CSV)
        for _, r in mdf.iterrows():
            mid = str(r["match_id"]).strip()
            if pd.notna(r.get("knockout_winner")):
                manual_winners[mid] = str(r["knockout_winner"]).strip()
            if pd.notna(r.get("notes")):
                manual_notes[mid] = str(r["notes"]).strip()

    # Load all git commits touching predictions.parquet up through 2026-07-20
    log = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "log", "--format=%H|%aI|%s", "--reverse", "--", "predictions.parquet"],
        text=True,
    ).splitlines()
    commits = [
        line.split("|", 2)
        for line in log
        if line.strip() and line.split("|", 2)[1][:10] <= "2026-07-20"
    ]

    by_id = {r["match_id"]: r for _, r in fixtures.iterrows()}
    by_pair = {(r["date"], r["home_team"], r["away_team"]): r for _, r in fixtures.iterrows()}
    by_unordered = {
        (r["date"], tuple(sorted([r["home_team"], r["away_team"]]))): r
        for _, r in fixtures.iterrows()
    }

    archived_preds: dict[str, dict] = {}
    for sha, ts, _msg in commits:
        c_date = ts[:10]
        try:
            blob = subprocess.check_output(
                ["git", "-C", str(REPO_ROOT), "show", f"{sha}:predictions.parquet"]
            )
            df = pd.read_parquet(io.BytesIO(blob))
        except Exception:
            continue

        concrete = df[df["p_home"].notna()]
        for _, r in concrete.iterrows():
            dt, ht, at, mid = str(r["date"]), str(r["home_team"]), str(r["away_team"]), str(r["match_id"])
            canon = by_id.get(mid)
            if canon is None:
                canon = by_pair.get((dt, ht, at))
            if canon is None:
                canon = by_unordered.get((dt, tuple(sorted([ht, at]))))
            if canon is None or c_date > str(canon["date"]):
                continue

            cmid = str(canon["match_id"])
            flipped = (ht == str(canon["away_team"]) and at == str(canon["home_team"]))

            p_home = float(r["p_away"] if flipped else r["p_home"])
            p_draw = float(r["p_draw"])
            p_away = float(r["p_home"] if flipped else r["p_away"])
            # Normalize tiny rounding drift
            total = p_home + p_draw + p_away
            if total > 0:
                p_home, p_draw, p_away = p_home / total, p_draw / total, p_away / total

            tf_raw = r.get("top_factors", "[]")
            if isinstance(tf_raw, str):
                try:
                    tf_list = json.loads(tf_raw)
                except Exception:
                    tf_list = []
            elif isinstance(tf_raw, list):
                tf_list = tf_raw
            else:
                tf_list = []
            # If feed had reversed home/away, flip factor directions so they align to canonical home team
            if flipped:
                tf_list = [
                    {
                        **f,
                        "direction": ("-" if f.get("direction", "+") == "+" else "+"),
                    }
                    for f in tf_list
                ]

            archived_preds[cmid] = {
                "p_home": round(p_home, 4),
                "p_draw": round(p_draw, 4),
                "p_away": round(p_away, 4),
                "top_factors": json.dumps(tf_list),
                "model_version": str(r.get("model_version", "")),
                "pred_created_at": str(r.get("created_at", ts)),
                "commit_sha": sha[:7],
                "commit_date": ts[:19],
            }

    rows = []
    for _, fx in fixtures.iterrows():
        mid = str(fx["match_id"])
        grp = str(fx["group_label"])
        is_ko = len(grp) > 1
        stage = "Group" if not is_ko else grp
        hs, as_ = int(fx["home_score"]), int(fx["away_score"])
        outcome = "H" if hs > as_ else ("D" if hs == as_ else "A")
        adv_team = (
            str(fx["home_team"]) if hs > as_
            else (str(fx["away_team"]) if as_ > hs else manual_winners.get(mid, ""))
        )
        note = manual_notes.get(mid, "")

        rec = archived_preds.get(mid)
        if rec is not None:
            ph, pd_, pa = rec["p_home"], rec["p_draw"], rec["p_away"]
            probs = {"H": ph, "D": pd_, "A": pa}
            pred_call = max(probs, key=probs.get)
            pred_conf = probs[pred_call]
            p_actual = probs[outcome]
            is_correct = (pred_call == outcome)
            ko_fav = str(fx["home_team"]) if ph >= pa else str(fx["away_team"])
            is_ko_correct = (ko_fav == adv_team) if (is_ko and adv_team) else None
            rps_val = _rps(ph, pd_, outcome)
            ll_val = _log_loss(p_actual)
            brier_val = _brier(ph, pd_, pa, outcome)
            rows.append({
                "match_id": mid,
                "date": str(fx["date"]),
                "kickoff_time": str(fx["kickoff_time"]),
                "home_team": str(fx["home_team"]),
                "away_team": str(fx["away_team"]),
                "group_label": grp,
                "stage": stage,
                "stage_order": _STAGE_ORDER.get(stage, 0),
                "is_knockout": is_ko,
                "venue": str(fx["venue"] or ""),
                "home_score": hs,
                "away_score": as_,
                "score_str": f"{hs}–{as_}",
                "outcome_90m": outcome,
                "advancing_team": adv_team,
                "result_note": note,
                "has_prematch_pred": True,
                "p_home": ph,
                "p_draw": pd_,
                "p_away": pa,
                "pred_call": pred_call,
                "pred_conf": round(pred_conf, 4),
                "p_actual": round(p_actual, 4),
                "is_correct_90m": bool(is_correct),
                "ko_fav_team": ko_fav if is_ko else "",
                "is_ko_adv_correct": is_ko_correct,
                "rps": round(rps_val, 5),
                "log_loss": round(ll_val, 5),
                "brier": round(brier_val, 5),
                "top_factors": rec["top_factors"],
                "model_version": rec["model_version"],
                "pred_created_at": rec["pred_created_at"],
                "commit_sha": rec["commit_sha"],
                "commit_date": rec["commit_date"],
            })
        else:
            rows.append({
                "match_id": mid,
                "date": str(fx["date"]),
                "kickoff_time": str(fx["kickoff_time"]),
                "home_team": str(fx["home_team"]),
                "away_team": str(fx["away_team"]),
                "group_label": grp,
                "stage": stage,
                "stage_order": _STAGE_ORDER.get(stage, 0),
                "is_knockout": is_ko,
                "venue": str(fx["venue"] or ""),
                "home_score": hs,
                "away_score": as_,
                "score_str": f"{hs}–{as_}",
                "outcome_90m": outcome,
                "advancing_team": adv_team,
                "result_note": note,
                "has_prematch_pred": False,
                "p_home": float("nan"),
                "p_draw": float("nan"),
                "p_away": float("nan"),
                "pred_call": "",
                "pred_conf": float("nan"),
                "p_actual": float("nan"),
                "is_correct_90m": None,
                "ko_fav_team": "",
                "is_ko_adv_correct": None,
                "rps": float("nan"),
                "log_loss": float("nan"),
                "brier": float("nan"),
                "top_factors": "[]",
                "model_version": "",
                "pred_created_at": "",
                "commit_sha": "",
                "commit_date": "",
            })

    out = pd.DataFrame(rows)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT_PATH, index=False)

    arch = out[out["has_prematch_pred"]]
    ko_arch = arch[arch["is_knockout"]]
    print(f"Wrote {len(out)} matches -> {OUT_PATH}")
    print(f"  Pre-match archived: {len(arch)}/104 | Pre-launch: {len(out) - len(arch)}")
    print(f"  1X2 Accuracy (90m): {arch['is_correct_90m'].sum()}/{len(arch)} ({arch['is_correct_90m'].mean():.1%})")
    print(f"  Mean RPS: {arch['rps'].mean():.4f} | Log-Loss: {arch['log_loss'].mean():.4f} | Brier: {arch['brier'].mean():.4f}")
    print(f"  KO Advancing: {ko_arch['is_ko_adv_correct'].sum()}/{len(ko_arch)} ({ko_arch['is_ko_adv_correct'].mean():.1%})")


if __name__ == "__main__":
    main()
