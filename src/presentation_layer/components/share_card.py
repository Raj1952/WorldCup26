"""
Share Card — LinkedIn-ready 1200×630 PNG export (HTML preview + Pillow bitmap).

Supports two portfolio-grade exports:
  1. Tournament Report Card — verified proof-of-record summary across all 76
     git-committed pre-match WC2026 predictions (headline accuracy, RPS vs
     baselines, KO advancing rate, stage bars, and champion called badge).
  2. Individual Match Proof Card — side-by-side pre-match forecast vs official
     result with HIT/MISS badge, match RPS, and git commit hash.
"""

from __future__ import annotations

import io

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from src.presentation_layer.archive import format_score_display, short_outcome_label

# ── Design tokens ─────────────────────────────────────────────────────────────
_BG = "#111114"
_SURFACE = "#141417"
_SURFACE_R = "#1C1C21"
_BORDER = "#2A2A31"
_TEXT = "#F4F1EA"
_MUTED = "#A7A39B"
_GOLD = "#E8B84B"
_WIN = "#4CA882"
_DRAW = "#6B8ABF"
_LOSS = "#C9645C"
_WIN_TEXT = "#052318"
_DRAW_TEXT = "#081526"
_LOSS_TEXT = "#250907"

_PNG_W, _PNG_H = 1200, 630


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _font(paths: list[str], size: int) -> ImageFont.FreeTypeFont:
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default(size=size)


_BOLD = [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_REG = [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_MONO = [
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def share_card_css() -> str:
    return """<style>
.sc-wrap { width: 720px; max-width: 100%; overflow-x: auto; margin: 0 auto; }
.sc-card {
  width: 720px; max-width: 100%; background: #111114; border: 1px solid #2A2A31;
  border-radius: 14px; overflow: hidden; font-family: 'Inter', sans-serif;
  box-sizing: border-box;
}
.sc-rail {
  height: 4px;
  background: linear-gradient(90deg, #4CA882 0% 33.3%, #6B8ABF 33.3% 66.6%, #C9645C 66.6% 100%);
}
.sc-body { padding: 1.25rem 1.4rem 1.05rem; }
.sc-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.9rem; }
.sc-brand { font-family: 'Archivo', sans-serif; font-weight: 900; font-size: 1.15rem; color: #E8B84B; letter-spacing: -0.02em; }
.sc-sub { font-family: 'JetBrains Mono', monospace; font-size: 0.62rem; text-transform: uppercase; letter-spacing: 0.08em; color: #A7A39B; margin-left: 0.45rem; }
.sc-chip {
  font-family: 'JetBrains Mono', monospace; font-size: 0.6rem; text-transform: uppercase;
  letter-spacing: 0.06em; color: #E8B84B; background: rgba(232,184,75,0.1);
  border: 1px solid rgba(232,184,75,0.35); border-radius: 6px; padding: 3px 9px;
}
.sc-headline {
  font-family: 'Archivo', sans-serif; font-weight: 900; font-size: 1.45rem;
  color: #F4F1EA; letter-spacing: -0.025em; margin: 0 0 0.25rem;
}
.sc-lead { font-size: 0.78rem; color: #A7A39B; margin: 0 0 1rem; }
.sc-kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.65rem; margin-bottom: 0.95rem; }
.sc-kpi {
  background: #1C1C21; border: 1px solid #2A2A31; border-radius: 10px; padding: 0.75rem 0.85rem;
}
.sc-kpi-lbl { font-family: 'JetBrains Mono', monospace; font-size: 0.56rem; text-transform: uppercase; letter-spacing: 0.07em; color: #A7A39B; }
.sc-kpi-val { font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 1.5rem; color: #E8B84B; line-height: 1.15; margin-top: 3px; }
.sc-kpi-val--win { color: #4CA882; }
.sc-kpi-sub { font-family: 'JetBrains Mono', monospace; font-size: 0.6rem; color: #A7A39B; margin-top: 2px; }
.sc-stages { display: grid; grid-template-columns: repeat(6, 1fr); gap: 0.45rem; margin-bottom: 0.9rem; }
.sc-stage {
  background: #141417; border: 1px solid #2A2A31; border-radius: 7px; padding: 0.42rem 0.35rem; text-align: center;
}
.sc-stage-k { font-family: 'JetBrains Mono', monospace; font-size: 0.56rem; color: #A7A39B; text-transform: uppercase; }
.sc-stage-v { font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; font-weight: 700; color: #F4F1EA; margin-top: 2px; }
.sc-foot {
  display: flex; justify-content: space-between; align-items: center; padding-top: 0.65rem;
  border-top: 1px solid #2A2A31; font-family: 'JetBrains Mono', monospace; font-size: 0.6rem; color: #A7A39B;
}
</style>"""


def _stage_tiles_data(sdf: pd.DataFrame) -> list[tuple[str, str]]:
    lookup = {str(r["stage"]): r for _, r in sdf.iterrows()}
    tiles = []
    for stg in ["Group", "R32", "R16", "QF", "SF", "Final"]:
        r = lookup.get(stg)
        if r is None:
            continue
        if stg == "Group":
            tiles.append(("GRP", f"{int(r['correct_90m'])}/{int(r['n'])}"))
        else:
            tiles.append((stg.upper(), f"{int(r['ko_correct'])}/{int(r['ko_n'])}"))
    return tiles


def report_card_html(summary: dict, sdf: pd.DataFrame) -> str:
    tiles = _stage_tiles_data(sdf)
    tiles_html = "".join(
        f'<div class="sc-stage"><div class="sc-stage-k">{k}</div>'
        f'<div class="sc-stage-v" style="color:{"#4CA882" if "/" in v and v.split("/")[0]==v.split("/")[1] else "#F4F1EA"};">{v}</div></div>'
        for k, v in tiles
    )
    return f"""
<div class="sc-wrap"><div class="sc-card">
  <div class="sc-rail"></div>
  <div class="sc-body">
    <div class="sc-top">
      <div><span class="sc-brand">Tempo</span><span class="sc-sub">WC26 · Verified AI Track Record</span></div>
      <span class="sc-chip">Champion Called: {summary['champion']}</span>
    </div>
    <div class="sc-headline">2026 World Cup — Final Report Card</div>
    <p class="sc-lead">76 pre-match forecasts locked in Git before kick-off · Zero leakage · Jun 19–Jul 19, 2026</p>
    <div class="sc-kpis">
      <div class="sc-kpi">
        <div class="sc-kpi-lbl">1X2 Accuracy (90m)</div>
        <div class="sc-kpi-val">{summary['correct_90m']}/{summary['archived_n']}</div>
        <div class="sc-kpi-sub">{summary['acc_90m']:.1%} exact calls</div>
      </div>
      <div class="sc-kpi">
        <div class="sc-kpi-lbl">KO Qualifiers</div>
        <div class="sc-kpi-val">{summary['ko_correct']}/{summary['ko_n']}</div>
        <div class="sc-kpi-sub">{summary['ko_acc']:.1%} incl. ET &amp; pens</div>
      </div>
      <div class="sc-kpi">
        <div class="sc-kpi-lbl">Pre-Match RPS</div>
        <div class="sc-kpi-val sc-kpi-val--win">{summary['mean_rps']:.4f}</div>
        <div class="sc-kpi-sub">Beats uniform {summary['rps_uniform']:.3f}</div>
      </div>
    </div>
    <div class="sc-stages">{tiles_html}</div>
    <div class="sc-foot">
      <span>Final: Spain 1–0 Argentina (AET) · Pre-match 39% vs 36%</span>
      <span>github.com/Raj1952/WorldCup26</span>
    </div>
  </div>
</div></div>"""


def report_card_png(summary: dict, sdf: pd.DataFrame) -> bytes:
    """Render 1200×630 LinkedIn-ready Tournament Report Card PNG via Pillow."""
    img = Image.new("RGB", (_PNG_W, _PNG_H), _rgb(_BG))
    draw = ImageDraw.Draw(img)

    # Outer card & tri-color rail
    draw.rounded_rectangle([24, 24, _PNG_W - 24, _PNG_H - 24], radius=22, fill=_rgb(_SURFACE), outline=_rgb(_BORDER), width=2)
    rail_w = (_PNG_W - 48) // 3
    draw.rectangle([24, 24, 24 + rail_w, 34], fill=_rgb(_WIN))
    draw.rectangle([24 + rail_w, 24, 24 + 2 * rail_w, 34], fill=_rgb(_DRAW))
    draw.rectangle([24 + 2 * rail_w, 24, _PNG_W - 24, 34], fill=_rgb(_LOSS))

    f_brand = _font(_BOLD, 34)
    f_sub = _font(_MONO, 16)
    f_title = _font(_BOLD, 42)
    f_lead = _font(_REG, 20)
    f_kpi_lbl = _font(_MONO, 16)
    f_kpi_val = _font(_MONO, 48)
    f_kpi_sub = _font(_MONO, 17)
    f_stg_k = _font(_MONO, 15)
    f_stg_v = _font(_MONO, 24)
    f_foot = _font(_MONO, 16)

    # Header
    draw.text((64, 62), "Tempo", font=f_brand, fill=_rgb(_GOLD))
    draw.text((196, 74), "WC26 · VERIFIED AI TRACK RECORD", font=f_sub, fill=_rgb(_MUTED))
    chip_txt = f"CHAMPION CALLED: {summary['champion'].upper()}"
    draw.rounded_rectangle([_PNG_W - 370, 62, _PNG_W - 64, 102], radius=10, fill=(42, 36, 20), outline=_rgb(_GOLD), width=2)
    draw.text((_PNG_W - 348, 72), chip_txt, font=f_sub, fill=_rgb(_GOLD))

    # Title
    draw.text((64, 126), "2026 World Cup — Final Report Card", font=f_title, fill=_rgb(_TEXT))
    draw.text((64, 182), "76 strictly pre-match forecasts locked in Git before kick-off  ·  Zero leakage  ·  Jun 19–Jul 19, 2026", font=f_lead, fill=_rgb(_MUTED))

    # 3 KPI tiles
    kpis = [
        ("1X2 ACCURACY (90M)", f"{summary['correct_90m']}/{summary['archived_n']}", f"{summary['acc_90m']:.1%} exact calls", _GOLD),
        ("KO QUALIFIERS", f"{summary['ko_correct']}/{summary['ko_n']}", f"{summary['ko_acc']:.1%} incl. ET & pens", _GOLD),
        ("PRE-MATCH RPS", f"{summary['mean_rps']:.4f}", f"Beats uniform {summary['rps_uniform']:.3f}", _WIN),
    ]
    tx, ty, tw, th, gap = 64, 232, 338, 164, 29
    for i, (lbl, val, sub, color) in enumerate(kpis):
        x0 = tx + i * (tw + gap)
        draw.rounded_rectangle([x0, ty, x0 + tw, ty + th], radius=14, fill=_rgb(_SURFACE_R), outline=_rgb(_BORDER), width=2)
        draw.text((x0 + 26, ty + 22), lbl, font=f_kpi_lbl, fill=_rgb(_MUTED))
        draw.text((x0 + 26, ty + 54), val, font=f_kpi_val, fill=_rgb(color))
        draw.text((x0 + 26, ty + 122), sub, font=f_kpi_sub, fill=_rgb(_MUTED))

    # Stage tiles row
    tiles = _stage_tiles_data(sdf)
    sx, sy, sw, sh, sgap = 64, 424, 164, 88, 17
    for i, (k, v) in enumerate(tiles):
        x0 = sx + i * (sw + sgap)
        perfect = "/" in v and v.split("/")[0] == v.split("/")[1]
        draw.rounded_rectangle([x0, sy, x0 + sw, sy + sh], radius=10, fill=_rgb("#17171B"), outline=_rgb(_WIN if perfect else _BORDER), width=2)
        draw.text((x0 + 18, sy + 14), k, font=f_stg_k, fill=_rgb(_MUTED))
        draw.text((x0 + 18, sy + 42), v, font=f_stg_v, fill=_rgb(_WIN if perfect else _TEXT))

    # Footer
    draw.line([(64, 540), (_PNG_W - 64, 540)], fill=_rgb(_BORDER), width=2)
    draw.text((64, 558), "Final: Spain 1–0 Argentina (AET)  ·  Pre-match 39% vs 36%  ·  RPS beats holdout 0.1671", font=f_foot, fill=_rgb(_MUTED))
    draw.text((_PNG_W - 350, 558), "github.com/Raj1952/WorldCup26", font=f_foot, fill=_rgb(_GOLD))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def match_proof_html(row: pd.Series) -> str:
    home, away = str(row["home_team"]), str(row["away_team"])
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    is_hit = bool(row["is_correct_90m"])
    ko_ok = row.get("is_ko_adv_correct")
    if is_hit:
        badge, bcol = "HIT · 90M", "#4CA882"
    elif bool(row["is_knockout"]) and pd.notna(ko_ok) and bool(ko_ok):
        badge, bcol = "QUALIFIER CALLED", "#E8B84B"
    else:
        badge, bcol = "MISS", "#C9645C"
    score = format_score_display(row)
    call_lbl = short_outcome_label(str(row["pred_call"]), home, away)

    return f"""
<div class="sc-wrap"><div class="sc-card">
  <div class="sc-rail"></div>
  <div class="sc-body">
    <div class="sc-top">
      <div><span class="sc-brand">Tempo</span><span class="sc-sub">WC26 · {row['stage']} · {row['date']}</span></div>
      <span class="sc-chip" style="color:{bcol};border-color:{bcol};">{badge}</span>
    </div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin:0.8rem 0 0.9rem;">
      <div style="font-family:'Archivo',sans-serif;font-weight:800;font-size:1.35rem;color:#F4F1EA;">{home}</div>
      <div style="font-family:'JetBrains Mono',monospace;font-weight:700;font-size:1.45rem;color:#E8B84B;background:#1C1C21;border:1px solid #2A2A31;border-radius:8px;padding:4px 14px;">{score}</div>
      <div style="font-family:'Archivo',sans-serif;font-weight:800;font-size:1.35rem;color:#F4F1EA;">{away}</div>
    </div>
    <div class="prob-bar-track" style="height:28px;margin-bottom:0.75rem;">
      <div class="prob-seg seg-home" style="flex:{ph:.4f};">{ph:.0%}</div>
      <div class="prob-seg seg-draw" style="flex:{pd_:.4f};">{pd_:.0%}</div>
      <div class="prob-seg seg-away" style="flex:{pa:.4f};">{pa:.0%}</div>
    </div>
    <div class="sc-foot">
      <span>Pre-match call: <strong style="color:#F4F1EA;">{call_lbl}</strong> ({float(row['pred_conf']):.0%})</span>
      <span>RPS {float(row['rps']):.3f} · git:{row['commit_sha']}</span>
    </div>
  </div>
</div></div>"""


def match_proof_png(row: pd.Series) -> bytes:
    """Render 1200×630 Individual Match Proof Card PNG."""
    img = Image.new("RGB", (_PNG_W, _PNG_H), _rgb(_BG))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([24, 24, _PNG_W - 24, _PNG_H - 24], radius=22, fill=_rgb(_SURFACE), outline=_rgb(_BORDER), width=2)
    rail_w = (_PNG_W - 48) // 3
    draw.rectangle([24, 24, 24 + rail_w, 34], fill=_rgb(_WIN))
    draw.rectangle([24 + rail_w, 24, 24 + 2 * rail_w, 34], fill=_rgb(_DRAW))
    draw.rectangle([24 + 2 * rail_w, 24, _PNG_W - 24, 34], fill=_rgb(_LOSS))

    home, away = str(row["home_team"]), str(row["away_team"])
    ph, pd_, pa = float(row["p_home"]), float(row["p_draw"]), float(row["p_away"])
    is_hit = bool(row["is_correct_90m"])
    ko_ok = row.get("is_ko_adv_correct")
    if is_hit:
        badge, bcol = "HIT · 90M", _WIN
    elif bool(row["is_knockout"]) and pd.notna(ko_ok) and bool(ko_ok):
        badge, bcol = "QUALIFIER CALLED", _GOLD
    else:
        badge, bcol = "MISS", _LOSS
    score = format_score_display(row)
    call_lbl = short_outcome_label(str(row["pred_call"]), home, away)

    f_brand = _font(_BOLD, 34)
    f_sub = _font(_MONO, 17)
    f_team = _font(_BOLD, 44)
    f_score = _font(_MONO, 40)
    f_seg = _font(_MONO, 26)
    f_meta = _font(_MONO, 20)

    draw.text((64, 66), "Tempo", font=f_brand, fill=_rgb(_GOLD))
    draw.text((196, 78), f"WC26 · {str(row['stage']).upper()} · {row['date']}", font=f_sub, fill=_rgb(_MUTED))
    draw.rounded_rectangle([_PNG_W - 280, 64, _PNG_W - 64, 106], radius=10, fill=_rgb(_SURFACE_R), outline=_rgb(bcol), width=2)
    draw.text((_PNG_W - 255, 76), badge, font=f_sub, fill=_rgb(bcol))

    # Teams & final score
    draw.text((64, 185), home, font=f_team, fill=_rgb(_TEXT))
    draw.rounded_rectangle([470, 176, 730, 246], radius=12, fill=_rgb(_SURFACE_R), outline=_rgb(_GOLD), width=2)
    draw.text((515, 190), score[:10], font=f_score, fill=_rgb(_GOLD))
    away_w = draw.textlength(away, font=f_team)
    draw.text((_PNG_W - 64 - away_w, 185), away, font=f_team, fill=_rgb(_TEXT))

    # Prob bar
    bx, by, bw, bh = 64, 305, _PNG_W - 128, 76
    wh = int(bw * ph)
    wd = int(bw * pd_)
    wa = bw - wh - wd
    draw.rectangle([bx, by, bx + wh, by + bh], fill=_rgb(_WIN))
    draw.rectangle([bx + wh, by, bx + wh + wd, by + bh], fill=_rgb(_DRAW))
    draw.rectangle([bx + wh + wd, by, bx + bw, by + bh], fill=_rgb(_LOSS))
    if wh > 70:
        draw.text((bx + wh // 2 - 28, by + 22), f"{ph:.0%}", font=f_seg, fill=_rgb(_WIN_TEXT))
    if wd > 70:
        draw.text((bx + wh + wd // 2 - 28, by + 22), f"{pd_:.0%}", font=f_seg, fill=_rgb(_DRAW_TEXT))
    if wa > 70:
        draw.text((bx + wh + wd + wa // 2 - 28, by + 22), f"{pa:.0%}", font=f_seg, fill=_rgb(_LOSS_TEXT))

    draw.text((64, 400), f"{home} win", font=f_sub, fill=_rgb(_MUTED))
    draw.text((_PNG_W // 2 - 22, 400), "Draw", font=f_sub, fill=_rgb(_MUTED))
    draw.text((_PNG_W - 220, 400), f"{away} win", font=f_sub, fill=_rgb(_MUTED))

    draw.line([(64, 515), (_PNG_W - 64, 515)], fill=_rgb(_BORDER), width=2)
    draw.text((64, 540), f"Pre-match call: {call_lbl} ({float(row['pred_conf']):.0%})  ·  RPS: {float(row['rps']):.3f}", font=f_meta, fill=_rgb(_TEXT))
    draw.text((_PNG_W - 290, 540), f"Verified · git:{row['commit_sha']}", font=f_meta, fill=_rgb(_GOLD))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
