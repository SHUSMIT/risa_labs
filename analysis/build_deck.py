"""Build the three-slide strategy deck (Attendee_Growth_Strategy.pptx).

Every number comes from the same plan model as the dashboard's Plan & bets page
(data.json + the base / stretch allocations). Run from the project root:
    python analysis/build_deck.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from pptx.oxml.ns import qn
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Attendee_Growth_Strategy.pptx"
D = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))

# ----------------------------------------------------------------- model (mirrors app.js planModel)
C = {c["id"]: c for c in D["campaigns"]}
WALK = D["unattributed"]["attended"]
BETA = 0.6
PLANS = {
    "actual": dict(alloc={k: c["spend"] for k, c in C.items()}, lift=0.0, reminder=0, budget=274000),
    "base": dict(alloc={"C01": 60000, "C02": 50000, "C03": 20000, "C04": 60000, "C05": 40000, "C06": 20000, "C07": 25000}, lift=0.02, reminder=10000, budget=300000),
    "stretch": dict(alloc={"C01": 90000, "C02": 70000, "C03": 20000, "C04": 100000, "C05": 70000, "C06": 30000, "C07": 40000}, lift=0.04, reminder=15000, budget=450000),
}


def run(p, beta=BETA):
    rows, tot = {}, dict(reach=0, identified=WALK, registrations=0, confirmed=0, attended=WALK, lift=0, spend=p["reminder"])
    for cid, s in p["alloc"].items():
        c = C[cid]
        m = (s / c["spend"]) ** beta if s else 0
        conf = c["confirmed"] * m
        show = c["confirmedAttended"] / c["confirmed"]
        ch = conf * show
        lift = conf * (min(1, show + p["lift"]) - show)
        rows[cid] = dict(spend=s, ch=ch, lift=lift, inc=ch - c["attended"], extra=s - c["spend"])
        tot["reach"] += c["reach"] * m
        tot["identified"] += c["identified"] * m
        tot["registrations"] += c["registrations"] * m
        tot["confirmed"] += conf
        tot["attended"] += ch + lift
        tot["lift"] += lift
        tot["spend"] += s
    return tot, rows


R = {k: run(v) for k, v in PLANS.items()}
A, B, S = R["actual"][0], R["base"][0], R["stretch"][0]
assert round(A["attended"]) == D["metrics"]["attended"], "model must reproduce 2025"
SENS = {b: (round(run(PLANS["base"], b)[0]["attended"]), round(run(PLANS["stretch"], b)[0]["attended"])) for b in (0.4, 0.8)}
DAY1 = max(D["checkin"]["firstEntryByDay"].values()) / D["metrics"]["attended"]
CAP = 2500


def bet(plan, ids=None, lift=False):
    rows = R[plan][1]
    if lift:
        return R[plan][0]["lift"], PLANS[plan]["reminder"], PLANS[plan]["reminder"]
    return sum(rows[i]["inc"] for i in ids), sum(rows[i]["extra"] for i in ids), sum(rows[i]["spend"] for i in ids)


BETS = [  # name, ids, confidence
    ("College club partnerships", ["C04"], 0.8),
    ("Give-get student referrals", ["C05"], 0.7),
    ("Organic search + community groups", ["C06", "C07"], 0.6),
    ("Ambassadors in dense clusters", ["C01"], 0.7),
    ("24-hour show-up program", None, 0.5),
]
BET_ROWS = []
for name, ids, conf in BETS:
    bi, be, bs = bet("base", ids, ids is None)
    si, se, ss = bet("stretch", ids, ids is None)
    BET_ROWS.append(dict(name=name, base=bi, extra=be, spend=bs, stretch=si, sspend=ss, conf=conf, score=bi / (be / 1000) * conf))
CUTS = [(n, bet("base", ids), bet("stretch", ids)) for n, ids in (("Paid social prospecting", ["C02"]), ("Creator partners", ["C03"]))]

# MDE for the show-up test: 1:1 split of base confirmations, 80% power, two-sided 5%
p0 = D["metrics"]["confirmedAttended"] / D["metrics"]["confirmed"]
n_arm = B["confirmed"] / 2
MDE = (1.96 + 0.8416) * math.sqrt(2 * p0 * (1 - p0) / n_arm)
wk = {w["date"]: w["registrations"] for w in D["weekly"]}
PACE4, PACE2 = wk["2025-03-16"] / D["metrics"]["registrations"], wk["2025-03-30"] / D["metrics"]["registrations"]

# ----------------------------------------------------------------- style
INK, INK2, MUTED, LINE, SOFT = "16201C", "46524D", "7B8781", "DCE3DF", "F3F6F4"
GREEN, GREEN_D, GREEN_P = "1F8C69", "156B50", "E6F3EC"
RED, RED_P, AMBER, AMBER_P, BLUE = "B9463C", "FBECEA", "A86A14", "FDF4E3", "4F72B8"
FONT, FONT_B = "Segoe UI", "Segoe UI Semibold"
nf = lambda n: f"{round(n):,}" if abs(n) < 1e5 else ind(round(n))


def ind(n: int) -> str:
    s = str(abs(n)); head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    if head:
        parts.insert(0, head)
    return ("-" if n < 0 else "") + ",".join(parts + [tail]) if parts else ("-" if n < 0 else "") + tail


def rs(n):
    return "₹" + ind(round(n))


def lk(n):
    return f"₹{n / 1e5:.2f}L".replace(".00L", ".0L") if abs(n) >= 1e5 else f"₹{round(n / 1000)}k"


def sgn(n, f=nf):
    return ("+" if n >= 0 else "−") + f(abs(n))


def rgb(h):
    return RGBColor.from_string(h)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def box(sl, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, lw=0.75):
    s = sl.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line); s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    return s


def txt(sl, x, y, w, h, runs, size=10, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0, font=None):
    """runs: str | list of paragraphs; a paragraph is str or list of (text, {opts})."""
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.line_spacing = spacing
        for t, o in (para if isinstance(para, list) else [(para, {})]):
            r = p.add_run(); r.text = t
            f = r.font; f.size = Pt(o.get("size", size)); f.color.rgb = rgb(o.get("color", color))
            f.bold = o.get("bold", bold); f.name = font or (FONT_B if o.get("bold", bold) else FONT)
            if o.get("bold", bold):
                f.bold = False; f.name = FONT_B
            if o.get("sup"):
                r._r.get_or_add_rPr().set("baseline", "30000")
    return tb


def table(sl, x, y, w, col_w, rows, row_h=0.3, size=9, header_fill=INK, zebra=True, styles=None):
    """rows[0] is the header. styles: {(r,c): {fill,color,bold,align,size}}; also {(r,None)} for whole row."""
    styles = styles or {}
    shp = sl.shapes.add_table(len(rows), len(col_w), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    tbl = shp.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "0"); tblPr.set("bandRow", "0")
    style_id = tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
    if style_id is not None:
        style_id.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # "No Style, Table Grid" -> we paint cells ourselves
    for i, cw in enumerate(col_w):
        tbl.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            st = {**styles.get((r, None), {}), **styles.get((r, c), {})}
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill = st.get("fill") or (header_fill if r == 0 else ("FFFFFF" if (not zebra or r % 2) else "F8FAF9"))
            cell.fill.solid(); cell.fill.fore_color.rgb = rgb(fill)
            tf = cell.text_frame; tf.word_wrap = True
            parts = val if isinstance(val, list) else [(str(val), {})]
            p = tf.paragraphs[0]
            p.alignment = st.get("align", PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT)
            for t, o in parts:
                if t == "\n":
                    p = tf.add_paragraph(); p.alignment = st.get("align", PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT); continue
                run = p.add_run(); run.text = t
                f = run.font
                f.size = Pt(o.get("size", st.get("size", size - (0.5 if r == 0 else 0))))
                b = o.get("bold", st.get("bold", r == 0))
                f.name = FONT_B if b else FONT
                f.color.rgb = rgb(o.get("color", st.get("color", "FFFFFF" if r == 0 else INK)))
            # hairline bottom border only; border elements must precede the fill in tcPr
            tcPr = cell._tc.get_or_add_tcPr()
            for child in list(tcPr):
                if child.tag in {qn("a:lnL"), qn("a:lnR"), qn("a:lnT"), qn("a:lnB")}:
                    tcPr.remove(child)
            for i, tag in enumerate(("a:lnL", "a:lnR", "a:lnT", "a:lnB")):
                ln = etree.Element(qn(tag)); ln.set("w", "6350" if tag == "a:lnB" else "0")
                if tag == "a:lnB":
                    sf = etree.SubElement(ln, qn("a:solidFill")); etree.SubElement(sf, qn("a:srgbClr")).set("val", LINE)
                else:
                    etree.SubElement(ln, qn("a:noFill"))
                tcPr.insert(i, ln)
    return shp


def frame(sl, n, kicker, title, sub):
    box(sl, 0, 0, 13.333, 7.5, fill="FFFFFF")
    box(sl, 0.5, 0.36, 0.06, 0.2, fill=GREEN)
    txt(sl, 0.64, 0.33, 7, 0.26, kicker.upper(), size=9, color=GREEN_D, bold=True)
    txt(sl, 9.3, 0.33, 3.53, 0.26, "CampusFest Bengaluru · Attendee growth", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    txt(sl, 0.5, 0.66, 12.33, 0.55, title, size=22, color=INK, bold=True)
    txt(sl, 0.5, 1.2, 12.33, 0.3, sub, size=11, color=INK2)
    # bottom ledger: 01 AIM / 02 BETS / 03 PROVE
    labels = [("01", "AIM", "How high can we aim?"), ("02", "BETS", "Where we place our bets"), ("03", "PROVE", "How we know it's working")]
    seg_w = 12.333 / 3
    for i, (num, lab, desc) in enumerate(labels):
        on = i == n - 1
        x = 0.5 + i * seg_w
        box(sl, x, 7.02, seg_w - 0.06, 0.04, fill=GREEN if on else LINE)
        txt(sl, x, 7.1, seg_w - 0.1, 0.24, [[(f"{num}  {lab}", {"bold": True, "color": GREEN_D if on else MUTED}), (f"   {desc}", {"color": INK2 if on else MUTED})]], size=8.5)


def section(sl, x, y, w, label, note=None):
    txt(sl, x, y, w, 0.22, label.upper(), size=8.5, color=MUTED, bold=True)
    if note:
        txt(sl, x, y, w, 0.22, note, size=8, color=MUTED, align=PP_ALIGN.RIGHT)
    box(sl, x, y + 0.25, w, 0.012, fill=LINE)


# ================================================================== SLIDE 1 — AIM
s1 = prs.slides.add_slide(BLANK)
frame(s1, 1, "01 · How high can we aim",
      f"Bengaluru: commit to {nf(B['attended'])} verified attendees, stretch to {nf(S['attended'])}",
      f"Prepared by Shusmit Sarkar  ·  Challenge A, Attendee Growth  ·  2025 edition: {nf(A['attended'])} verified attendees on {lk(A['spend'])}; revised goal was {nf(D['goals']['attended'])}")

# --- left: funnel model table
section(s1, 0.5, 1.68, 7.55, "Funnel model · 2025 actual → 2026 plan", "same model as dashboard › Plan & bets")
lead = lambda t: t["identified"] - WALK
rows = [
    ["Stage", "2025 actual", "Base", "Stretch", "Conversion (2025 → base → stretch)"],
    ["Reach (summed daily, not unique)", nf(A["reach"]), nf(B["reach"]), nf(S["reach"]), "Paid social cut lowers reach, not attendees"],
    ["Identified people", nf(A["identified"]), nf(B["identified"]), nf(S["identified"]), f"incl. {WALK} walk-ins each year"],
    ["Registered", nf(A["registrations"]), nf(B["registrations"]), nf(S["registrations"]),
     f"{A['registrations'] / lead(A):.1%} → {B['registrations'] / lead(B):.1%} → {S['registrations'] / lead(S):.1%} of leads"],
    ["Confirmed", nf(A["confirmed"]), nf(B["confirmed"]), nf(S["confirmed"]),
     f"{A['confirmed'] / A['registrations']:.1%} → {B['confirmed'] / B['registrations']:.1%} → {S['confirmed'] / S['registrations']:.1%} of registered"],
    ["Verified attendees", nf(A["attended"]), nf(B["attended"]), nf(S["attended"]),
     f"show-up {(A['attended'] - WALK) / A['confirmed']:.1%} → {(B['attended'] - WALK) / B['confirmed']:.1%} → {(S['attended'] - WALK) / S['confirmed']:.1%}"],
    ["Marketing budget", lk(A["spend"]), lk(PLANS["base"]["budget"]), lk(PLANS["stretch"]["budget"]), "base & stretch include ₹15k test reserve"],
    ["Cost per verified attendee", rs(A["spend"] / A["attended"]), rs(PLANS["base"]["budget"] / B["attended"]), rs(PLANS["stretch"]["budget"] / S["attended"]), "full budget ÷ attendees"],
]
st = {(5, None): {"fill": GREEN_P, "bold": True}, (5, 4): {"bold": False}}
for r in range(1, len(rows)):
    st[(r, 4)] = {**st.get((r, 4), {}), "color": INK2, "size": 8.5}
    st[(r, 2)] = {**st.get((r, 2), {}), "color": GREEN_D, "bold": True}
table(s1, 0.5, 2.02, 7.55, [2.25, 1.0, 0.95, 0.95, 2.4], rows, row_h=0.33, size=9.5, styles=st)

# --- left bottom: why believe the number
section(s1, 0.5, 4.8, 7.55, "Why the number holds")
proofs = [
    ("Calibrated", f"Run with 2025 spend, the model returns exactly {nf(A['attended'])}; the base case only moves money and adds one program."),
    ("Evidence-led mix", "Show-up differs by channel far beyond chance (χ²(6) = 253.8, p < 0.001); budget moves from 59–60% show-up channels to 81–92% ones."),
]
for i, (h, b) in enumerate(proofs):
    y = 5.13 + i * 0.72
    txt(s1, 0.5, y, 3.3, 0.22, h, size=10, color=GREEN_D, bold=True)
    txt(s1, 0.5, y + 0.24, 3.3, 0.5, b, size=8.6, color=INK2, spacing=1.0)

# tornado: base case under one-at-a-time swings
def base_with(beta=BETA, lift=None, walk=None, eff=1.0):
    p_ = dict(PLANS["base"]); p_["lift"] = PLANS["base"]["lift"] if lift is None else lift
    t_, _ = run(p_, beta)
    ch_ = t_["attended"] - WALK
    return ch_ * eff + (WALK if walk is None else walk)
TOR = sorted([
    ("2025 conversion rates ±10%", base_with(eff=0.9), base_with(eff=1.1)),
    (f"Scale efficiency β 0.4–0.8", base_with(beta=0.4), base_with(beta=0.8)),
    ("Show-up lift 0 to +4 pts", base_with(lift=0.0), base_with(lift=0.04)),
    ("Walk-ins ±50%", base_with(walk=WALK * 0.5), base_with(walk=WALK * 1.5)),
], key=lambda r: -(r[2] - r[1]))
TX, TW = 4.05, 4.0
txt(s1, TX, 5.1, TW, 0.2, f"Base {nf(B['attended'])} under one-at-a-time swings", size=8.5, color=INK, bold=True)
tx0, tx1, v0, v1 = TX + 1.55, TX + TW - 0.05, 2000, 2800
tpx = lambda v: tx0 + (tx1 - tx0) * (v - v0) / (v1 - v0)
for i, (lab, lo_, hi_) in enumerate(TOR):
    y = 5.33 + i * 0.22
    txt(s1, TX, y + 0.02, 1.5, 0.2, lab, size=7.6, color=INK2)
    box(s1, tpx(lo_), y + 0.03, tpx(B["attended"]) - tpx(lo_), 0.17, fill="E8B4AE" if lo_ < D["goals"]["attended"] else "C9E3D6")
    box(s1, tpx(B["attended"]), y + 0.03, tpx(hi_) - tpx(B["attended"]), 0.17, fill="B8DCC9")
    lt = txt(s1, tpx(lo_) - 0.36, y + 0.03, 0.33, 0.16, nf(lo_), size=7, color=INK2, align=PP_ALIGN.RIGHT); lt.fill.solid(); lt.fill.fore_color.rgb = rgb("FFFFFF")
    txt(s1, tpx(hi_) + 0.03, y + 0.03, 0.5, 0.17, nf(hi_), size=7, color=INK2)
ty1 = 5.33 + len(TOR) * 0.22
box(s1, tpx(B["attended"]), 5.3, 0.012, ty1 - 5.28, fill=GREEN_D)
box(s1, tpx(D["goals"]["attended"]), 5.3, 0.012, ty1 - 5.28, fill=AMBER)
txt(s1, tpx(D["goals"]["attended"]) - 0.5, ty1 + 0.01, 1.0, 0.16, f"goal {nf(D['goals']['attended'])}", size=7, color=AMBER, align=PP_ALIGN.CENTER)
txt(s1, tpx(B["attended"]) - 0.5, ty1 + 0.01, 1.0, 0.16, f"base {nf(B['attended'])}", size=7, color=GREEN_D, align=PP_ALIGN.CENTER)
worst = min(r[1] for r in TOR)
txt(s1, TX, ty1 + 0.19, TW, 0.3, f"Every swing stays above the goal (lowest {nf(worst)}). Conversion is the biggest risk, so it is gated weekly (slide 3).", size=7.6, color=INK2, spacing=1.0)

# --- right: market sizing
X2, W2 = 8.45, 4.38
section(s1, X2, 1.68, W2, "Market · why Bengaluru")
txt(s1, X2, 2.0, W2, 0.55, [[("1,148 colleges", {"bold": True}), (" in Bengaluru Urban, the most of any Indian district; Karnataka has 69 colleges per lakh people aged 18–23 vs 32 nationally (AISHE 2023-24).", {})]], size=9, color=INK2, spacing=1.05)
mkt = [
    ("Higher-education students, Bengaluru Urban", "8.0 lakh", 1.0, "E0EEE7"),
    ("Private-college students in 5 dense clusters", "3.47 lakh", 0.72, "B8DCC9"),
    ("base identified people", f"{nf(B['identified'])} = {B['identified'] / 347400:.1%}", 0.6, GREEN),
]
for i, (lab, val, wf, col) in enumerate(mkt):
    y = 2.6 + i * 0.4
    bw = W2 * wf
    box(s1, X2, y, bw, 0.32, fill=col)
    txt(s1, X2 + 0.1, y + 0.05, W2 - 0.2, 0.24, [[(val + "  ", {"bold": True, "color": "FFFFFF" if col == GREEN else INK}), (lab, {"color": "FFFFFF" if col == GREEN else INK2})]], size=8.8)
txt(s1, X2, 3.82, W2, 0.24, f"Stretch: {nf(S['identified'])} identified = {S['identified'] / 347400:.1%} of the cluster pool; bars not to scale.", size=8, color=MUTED)

# --- right: target audiences
section(s1, X2, 4.2, W2, "Target audiences, in priority order")
aud = [
    ["Audience (2025 channel)", "Show-up", "₹ / att."],
    ["Club-organised groups (college partners)", "91.7%", "₹81"],
    ["Friends of registrants (referrals)", "85.9%", "₹69"],
    ["Search & community joiners", "86.7–89.2%", "₹72–97"],
    ["Cluster students via ambassadors", "81.3%", "₹108"],
    [[("Cold paid-social & creator audiences", {"color": RED})], [("58.6–60.3%", {"color": RED})], [("₹274–337", {"color": RED})]],
]
table(s1, X2, 4.52, W2, [2.55, 0.95, 0.88], aud, row_h=0.27, size=8.8)
txt(s1, X2, 6.2, W2, 0.5,
    f"Capacity: {DAY1:.0%} of attendees come on the peak day, so stretch needs {nf(S['attended'] * DAY1)} entries/day vs an assumed {CAP:,}/day venue ({S['attended'] * DAY1 / CAP:.0%}).",
    size=8.5, color=INK2, spacing=1.05)

txt(s1, 0.5, 6.72, 12.33, 0.25,
    "Sources: Attendee Dataset (fictional 2025 edition; unique external people, latest status, admitted + verified check-ins). AISHE 2023-24 (Ministry of Education); cluster pool = 6.0 lakh private-HEI enrolment × 57.9% (AISHE-derived district profile). Show-up lift: +2 pts base, +4 pts stretch (reminder RCT: +4.0 pts, 95% CI 0.5–7.6).",
    size=7.2, color=MUTED, spacing=1.0)

# ================================================================== SLIDE 2 — BETS
s2 = prs.slides.add_slide(BLANK)
frame(s2, 2, "02 · Where we place our bets",
      "Double down on groups and referrals; fund show-up as a test; cut cold paid reach",
      f"Base case: the same ₹3.0L budget re-allocated adds {sgn(B['attended'] - A['attended'])} verified attendees. Ranked by extra attendees per ₹1,000 of new spend × confidence.")

# --- waterfall (left)
section(s2, 0.5, 1.68, 7.4, f"Bridge · 2025 actual {nf(A['attended'])} → base {nf(B['attended'])} attendees", "axis from 1,800")
short = ["College\nclubs", "Referrals", "Organic +\ncommunity", "Ambassadors", "Show-up\nprogram"]
steps = [("2025\nactual", A["attended"], "total")] + [(short[i], b["base"], "up") for i, b in enumerate(BET_ROWS)] + \
        [("Paid social\ncut", CUTS[0][1][0], "down"), ("Creators\ncut", CUTS[1][1][0], "down"), ("2026\nbase", B["attended"], "total")]
lo, hi = 1800, 2620
cy0, ch = 2.2, 0.98
ycoord = lambda v: cy0 + ch * (1 - (v - lo) / (hi - lo))
bw, gap = 0.56, 0.18
run_v = 0
for i, (lab, v, kind) in enumerate(steps):
    x = 0.58 + i * (bw + gap)
    if kind == "total":
        top, bot, col = v, lo, INK if i == 0 else GREEN_D
        run_v = v
    else:
        top, bot = (run_v + v, run_v) if v >= 0 else (run_v, run_v + v)
        col = GREEN if kind == "up" else RED
        run_v += v
    box(s2, x, ycoord(top), bw, max(0.02, ycoord(bot) - ycoord(top)), fill=col)
    if kind == "total":
        txt(s2, x - 0.05, ycoord(top) + 0.05, bw + 0.1, 0.2, nf(v), size=9, bold=True, color="FFFFFF", align=PP_ALIGN.CENTER)
    else:
        txt(s2, x - 0.15, ycoord(top) - 0.21, bw + 0.3, 0.2, sgn(v), size=9, bold=True, color=INK if kind != "down" else RED, align=PP_ALIGN.CENTER)
    txt(s2, x - 0.12, cy0 + ch + 0.04, bw + 0.24, 0.3, lab.split("\n"), size=7.5, color=INK2, align=PP_ALIGN.CENTER, spacing=0.9)
    if i < len(steps) - 1:
        box(s2, x + bw, ycoord(run_v), gap, 0.008, fill="9AA5A0")
gy = ycoord(D["goals"]["attended"])
box(s2, 0.52, gy, 7.38, 0.008, fill=AMBER)
txt(s2, 0.52, gy - 0.19, 0.7, 0.18, f"goal {nf(D['goals']['attended'])}", size=7.5, color=AMBER, align=PP_ALIGN.LEFT)

# --- evidence forest plot (right): show-up by channel with Wilson 95% CI
import csv
def wilson(k, n, z=1.96):
    p_ = k / n; d = 1 + z * z / n; c = (p_ + z * z / (2 * n)) / d; h = z * math.sqrt(p_ * (1 - p_) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
FX, FW = 8.3, 4.53
section(s2, FX, 1.68, FW, "Evidence · show-up by channel, 95% CI")
chans = sorted(D["campaigns"], key=lambda c: -c["confirmedAttended"] / c["confirmed"])
weak = {"C02", "C03"}
px0, px1, a0, a1 = FX + 1.45, FX + FW - 0.5, 0.50, 1.00
px = lambda v: px0 + (px1 - px0) * (v - a0) / (a1 - a0)
ry0, rh = 2.03, 0.16
overall = D["metrics"]["confirmedAttended"] / D["metrics"]["confirmed"]
box(s2, px(overall), ry0 - 0.02, 0.01, rh * len(chans) + 0.02, fill="9AA5A0")
txt(s2, px(overall) - 0.4, ry0 + rh * len(chans) + 0.0, 0.8, 0.15, f"avg {overall:.0%}", size=6.5, color=MUTED, align=PP_ALIGN.CENTER)
for v in (0.5, 0.75, 1.0):
    txt(s2, px(v) - 0.25, ry0 + rh * len(chans) + 0.0, 0.5, 0.15, f"{v:.0%}", size=6.5, color=MUTED, align=PP_ALIGN.CENTER) if v != 0.75 else None
for i, c in enumerate(chans):
    k, n = c["confirmedAttended"], c["confirmed"]; lo_, hi_ = wilson(k, n); col = RED if c["id"] in weak else GREEN
    y = ry0 + i * rh + rh / 2
    txt(s2, FX, y - 0.08, 1.4, 0.16, c["name"], size=7.5, color=RED if c["id"] in weak else INK2)
    box(s2, px(lo_), y - 0.006, px(hi_) - px(lo_), 0.012, fill=col)
    box(s2, px(k / n) - 0.045, y - 0.045, 0.09, 0.09, fill=col, shape=MSO_SHAPE.OVAL)
    txt(s2, px1 + 0.05, y - 0.08, 0.45, 0.16, f"{math.floor(k / n * 1000 + 0.5) / 10:.1f}%", size=7.5, bold=True, color=col, align=PP_ALIGN.RIGHT)
rows_csv = list(csv.DictReader(open(ROOT / "analysis" / "campaign_pairwise_tests.csv", encoding="utf-8")))
weak_names = {C[i]["name"] for i in weak}
max_p = max(float(r["holm_adjusted_p"]) for r in rows_csv if (r["campaign_a"] in weak_names) != (r["campaign_b"] in weak_names))
n_pairs = sum(1 for r in rows_csv if (r["campaign_a"] in weak_names) != (r["campaign_b"] in weak_names))
p_exp = math.floor(math.log10(max_p)); p_man = max_p / 10 ** p_exp
cy_ = ry0 + rh * len(chans) + 0.17
chips = [
    (1.62, [("Overall  ", {"color": MUTED}), ("χ", {"bold": True}), ("2", {"bold": True, "sup": True}), ("(6) = 253.8,  p < 0.001", {"bold": True})]),
    (2.83, [(f"Fisher + Holm  ", {"color": MUTED}), (f"{n_pairs}/{n_pairs} green-vs-red pairs,  p ≤ {p_man:.0f}×10", {"bold": True}), (f"{p_exp}".replace("-", "−"), {"bold": True, "sup": True})]),
]
cx_ = FX
for w_, runs_ in chips:
    box(s2, cx_, cy_, w_, 0.24, fill=GREEN_P, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    txt(s2, cx_, cy_ + 0.035, w_, 0.18, [runs_], size=7.6, color=GREEN_D, align=PP_ALIGN.CENTER)
    cx_ += w_ + 0.08

# --- ranked table
section(s2, 0.5, 3.62, 7.4, "Five ranked bets and two cuts · attendees vs 2025 channel result")
concept = [
    "Club leads register members as a group; one entry slot per club. 2025: 91.7% show-up at ₹81.",
    "Each registrant unlocks priority entry when a friend checks in. 2025: 85.9% show-up at ₹69.",
    "Event SEO pages + weekly posts in student communities; both channels under ₹100 per attendee.",
    "Two ambassadors per dense cluster instead of per campus. 2025: 81.3% show-up at ₹108.",
    "Venue, entry QR and calendar link 24h before doors; 1:1 randomized on Day 1, rolled out on Day 2.",
]
timing = ["Sign clubs T−12 → T−8 wks", "Live T−8 wks, after first 500", "Pages T−12 wks, posts weekly", "Recruit T−10 wks", "Send T−24h, Day-2 rollout"]
kpi = ["Registrations per club", "Registered friends per referrer", "Sessions → registration starts", "Cost per registration", "Show-up, treatment vs control"]
hdr = ["#", "Bet", "Why it works", "Base", "Stretch", "Base budget", "Timing", "Lead KPI", "Score"]
trows = [hdr]
for i, b in enumerate(BET_ROWS):
    trows.append([str(i + 1), b["name"], concept[i], sgn(b["base"]), sgn(b["stretch"]),
                  [(lk(b["spend"]), {"bold": True}), (f"  {sgn(b['extra'], lk)}", {"color": MUTED, "size": 8})], timing[i], kpi[i], f"{b['score']:.1f}"])
why_cut = ["34% of 2025 spend for 17% of attendees; keep retargeting only", "Highest cost per attendee (₹337); hold at a ₹20k floor"]
for j, (n, bb, ss) in enumerate(CUTS):
    trows.append(["✕", n, why_cut[j], sgn(bb[0]), sgn(ss[0]), [(lk(bb[2]), {"bold": True}), (f"  {sgn(bb[1], lk)}", {"color": MUTED, "size": 8})], "From T−12 wks", "Cost per attendee ≤ ₹200", "—"])
st2 = {}
for r in range(1, len(trows)):
    st2[(r, 0)] = {"align": PP_ALIGN.CENTER, "bold": True, "color": GREEN_D if r <= 5 else RED}
    st2[(r, 1)] = {"align": PP_ALIGN.LEFT, "bold": True}
    st2[(r, 2)] = {"align": PP_ALIGN.LEFT, "color": INK2, "size": 8.2}
    st2[(r, 6)] = {"align": PP_ALIGN.LEFT, "color": INK2, "size": 8.2}
    st2[(r, 7)] = {"align": PP_ALIGN.LEFT, "color": INK2, "size": 8.2}
    st2[(r, 3)] = {"bold": True, "color": GREEN_D if r <= 5 else RED}
    st2[(r, 4)] = {"color": GREEN_D if r <= 5 else RED}
    if r > 5:
        st2[(r, None)] = {"fill": RED_P}
for c in (2, 6, 7):
    st2[(0, c)] = {"align": PP_ALIGN.LEFT}
st2[(0, 0)] = {"align": PP_ALIGN.CENTER}
st2[(0, 1)] = {"align": PP_ALIGN.LEFT}
table(s2, 0.5, 3.94, 12.33, [0.3, 2.1, 3.85, 0.62, 0.68, 1.2, 1.55, 1.48, 0.55], trows, row_h=0.3, size=8.6, styles=st2)
txt(s2, 0.5, 6.64, 12.33, 0.34,
    [[("Score", {"bold": True, "color": INK2}), (f" = base extra attendees ÷ extra ₹1,000 × confidence (0.5–0.8, from 2025 sample size, significance and execution risk). Base allocates ₹2.85L + ₹15k reserve released to the best-signalling bet; stretch spends ₹4.35L + reserve. Overlap: referrals and clubs can reach the same students, so both count unique person IDs and first touch.", {})]],
    size=7.8, color=MUTED, spacing=1.0)

# ================================================================== SLIDE 3 — PROVE
s3 = prs.slides.add_slide(BLANK)
frame(s3, 3, "03 · How we know it's working",
      "Weekly gates decide scale, change or stop before the event, not after it",
      f"Each bet has one critical variable, an early signal and pre-set thresholds. Registration pace is the master gate: 2025 had {PACE4:.0%} of final registrations by T−4 weeks and {PACE2:.0%} by T−2.")

section(s3, 0.5, 1.68, 12.33, "Decision rules per bet")
g = ["Bet", "Critical variable · biggest risk", "Early signal (when)", "Scale ▲", "Change ◆", "Stop ■"]
rules = [
    ["College clubs", "Registrations per club · admin approvals slow sign-ups", "≥ 12 clubs signed by T−8 wks", "≥ 25 regs/club and ≤ ₹110 per attendee: add clubs", "10–25 regs/club: add a group-entry perk", "< 10 regs/club at T−6 wks: move spend to referrals"],
    ["Referrals", "Registered friends per referrer · duplicate or fake invites", "Ratio after 2 weeks live", "≥ 0.3 friends and ≥ 80% show-up: raise cap", "0.15–0.3: switch reward to fast-lane entry", "< 0.15 at T−4 wks or > 5% duplicate IDs"],
    ["Organic + community", "Sessions → registration starts · SEO takes weeks", "Weekly conversion vs 2025's 22.5%", "≥ 22.5% and ≤ ₹100 per attendee", "15–22.5%: rewrite landing page", "> ₹150 per attendee for 2 weeks"],
    ["Ambassadors", "Cost per registration · uneven ambassador effort", "Weekly per ambassador", "≤ ₹90 per registration and ≥ 80% show-up", "₹90–130: replace bottom quartile", "> ₹130 at T−4 wks"],
    ["Show-up program", f"Show-up lift · opt-outs (test detects ≥ {MDE * 100:.1f} pts)", "Delivery ≥ 95% and opt-outs < 2% within 2h", "Lift > 0 with 95% CI above 0: send to all on Day 2", "Positive but CI spans 0: keep, re-time to T−3h", "Opt-outs ≥ 2% or lift ≤ 0"],
    [[("Paid social", {"color": RED})], "Cost per attendee · retargeting pool too small", "Weekly cost per registration", "—", "Hold ≤ ₹50k on retargeting only", "> ₹200 per attendee: stop"],
]
st3 = {}
for r in range(0, len(rules) + 1):
    for c in range(6):
        st3[(r, c)] = {"align": PP_ALIGN.LEFT, **({"size": 8.4, "color": INK2} if r and c else {})}
    if r:
        st3[(r, 0)] = {"align": PP_ALIGN.LEFT, "bold": True}
        st3[(r, 3)] = {**st3[(r, 3)], "fill": "F1F8F4"}
        st3[(r, 4)] = {**st3[(r, 4)], "fill": "FEF9EE"}
        st3[(r, 5)] = {**st3[(r, 5)], "fill": "FCF1EF"}
table(s3, 0.5, 2.02, 12.33, [1.45, 2.55, 2.05, 2.15, 2.0, 2.13], [g] + rules, row_h=0.42, size=9, styles=st3, zebra=False)

# --- bottom left: pacing gate
section(s3, 0.5, 5.12, 5.9, "Master gate · registration pace (base, from the 2025 curve)")
b_reg = B["registrations"]
pts = [(-(len(D["weekly"]) - 2 - i), w["registrations"] / D["metrics"]["registrations"] * b_reg) for i, w in enumerate(D["weekly"][:-1])]
px0_, px1_, py0_, py1_ = 0.95, 3.55, 5.55, 6.4
gx = lambda wk_: px0_ + (px1_ - px0_) * (wk_ - pts[0][0]) / (0 - pts[0][0])
gy_ = lambda v: py1_ - (py1_ - py0_) * v / b_reg
for v in (0, 0.5, 1.0):
    box(s3, px0_, gy_(v * b_reg), px1_ - px0_, 0.006, fill=LINE)
    txt(s3, 0.45, gy_(v * b_reg) - 0.08, 0.45, 0.16, f"{v:.0%}", size=7, color=MUTED, align=PP_ALIGN.RIGHT)
# shaded area + curve
fa = s3.shapes.build_freeform(Inches(gx(pts[0][0])), Inches(gy_(0)))
fa.add_line_segments([(Inches(gx(x_)), Inches(gy_(y_))) for x_, y_ in pts] + [(Inches(gx(0)), Inches(gy_(0)))], close=True)
area = fa.convert_to_shape(); area.fill.solid(); area.fill.fore_color.rgb = rgb(GREEN_P); area.line.fill.background()
ff = s3.shapes.build_freeform(Inches(gx(pts[0][0])), Inches(gy_(pts[0][1])))
ff.add_line_segments([(Inches(gx(x_)), Inches(gy_(y_))) for x_, y_ in pts[1:]], close=False)
line_shp = ff.convert_to_shape(); line_shp.fill.background(); line_shp.line.color.rgb = rgb(GREEN); line_shp.line.width = Pt(2.2)
for wk_ in (-12, -8, -4, -2, 0):
    txt(s3, gx(wk_) - 0.3, py1_ + 0.04, 0.6, 0.15, "event" if wk_ == 0 else f"T{wk_}w".replace("-", "−"), size=7, color=INK2 if wk_ in (-4, -2) else MUTED, align=PP_ALIGN.CENTER, bold=wk_ in (-4, -2))
gates = [(-4, b_reg * PACE4, PACE4, "release the ₹15k reserve to the best-signalling bet"), (-2, b_reg * PACE2, PACE2, "move remaining paid spend to clubs + referrals")]
for wk_, v, sh_, act in gates:
    box(s3, gx(wk_) - 0.004, gy_(v), 0.008, py1_ - gy_(v), fill=AMBER)
    box(s3, gx(wk_) - 0.055, gy_(v) - 0.055, 0.11, 0.11, fill=AMBER, line="FFFFFF", shape=MSO_SHAPE.OVAL, lw=1.25)
    lt = txt(s3, gx(wk_) - 0.62, gy_(v) - 0.1, 0.52, 0.18, nf(v), size=8, bold=True, color=AMBER, align=PP_ALIGN.RIGHT)
for j, (wk_, v, sh_, act) in enumerate(gates):
    y = 5.48 + j * 0.47
    box(s3, 3.85, y, 0.04, 0.4, fill=AMBER)
    txt(s3, 3.97, y, 2.45, 0.42, [[(f"T−{abs(wk_)} wks · ≥ {nf(v)} ", {"bold": True, "color": INK}), (f"({sh_:.0%})", {"color": MUTED})], [(f"If below: {act}.", {})]], size=7.8, color=INK2, spacing=1.0)
txt(s3, 3.97, 6.43, 2.45, 0.18, [[("Event week · ", {"bold": True, "color": INK}), (f"{nf(b_reg)} registrations", {})]], size=7.8, color=INK2)

# --- bottom right: dashboard + analyst
X3 = 6.75
section(s3, X3, 5.12, 6.08, "How the growth center runs these decisions")
items = [
    ("Campaigns", "tags every channel Scale, Change or Stop as data or thresholds change."),
    ("Plan & bets", "re-projects attendees, budget and peak-day load on every edit."),
    ("Growth Analyst", "answers from live data with its arithmetic, flags missing data, drafts tasks."),
    ("Work queue", "owner, due date and status per action; drafted tasks enter on confirmation."),
]
for i, (h, b) in enumerate(items):
    y = 5.45 + i * 0.3
    box(s3, X3, y + 0.07, 0.08, 0.08, fill=GREEN, shape=MSO_SHAPE.OVAL)
    txt(s3, X3 + 0.2, y, 5.85, 0.3, [[(h + "  ", {"bold": True}), (b, {"color": INK2})]], size=8.8)

txt(s3, 0.5, 6.72, 12.33, 0.25,
    f"Test design: 1:1 person-level randomization of ~{nf(B['confirmed'])} confirmed registrants, stratified by first-touch channel; intention-to-treat show-up difference with a Newcombe-Wilson 95% CI; {nf(n_arm)} per arm detects ≥ {MDE * 100:.1f} pts at 80% power from a {p0:.1%} baseline. Thresholds are starting values, editable in the dashboard.",
    size=7.2, color=MUTED)

prs.save(OUT)
print(f"saved {OUT.name}: base {B['attended']:.0f}, stretch {S['attended']:.0f}, MDE {MDE * 100:.2f} pts, sens {SENS}")
for b in BET_ROWS:
    print(f"  {b['name']}: base {b['base']:+.0f} ({b['extra']:+,.0f}) stretch {b['stretch']:+.0f} score {b['score']:.2f}")
