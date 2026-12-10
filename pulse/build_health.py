#!/usr/bin/env python3
"""Health Pulse: builds the dashboard HTML from cached data.

Same look as HRL Pulse. Python 3.9+, standard library only.
Inputs (all in this folder):
  data/feed.json   - Daily + Blood Pressure tabs, written by fetch_health.py
  labs.json        - lab results (edit by hand when new labs come in)
  config.json      - goals, current baby step, next-up list
Run directly to write health_pulse.html, or import build_html().
"""
import datetime as dt
import html
import json
import os
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
FEED = os.path.join(HERE, "data", "feed.json")
LABS = os.path.join(HERE, "labs.json")
CONFIG = os.path.join(HERE, "config.json")

KG_TO_LB = 2.20462

CSS = """
  :root {
    --bg: #0f1412; --panel: #161d1a; --panel-2: #1b241f; --ink: #e8ede9;
    --ink-dim: #8b9a91; --line: #26312b; --signal: #4ad6a0;
    --up: #4ad6a0; --down: #e8785a; --flat: #7c8a82; --amber: #e8c35a;
    --warn-bg: #241a15; --warn-line: #7a4a35;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink);
    font-family: "IBM Plex Sans", ui-sans-serif, system-ui, sans-serif;
    line-height: 1.4; padding: 32px 24px 64px; }
  .wrap { max-width: 1080px; margin: 0 auto; }
  header { display: flex; align-items: baseline; justify-content: space-between;
    border-bottom: 1px solid var(--line); padding-bottom: 16px; margin-bottom: 28px;
    flex-wrap: wrap; gap: 8px; }
  .title { font-family: "IBM Plex Mono", ui-monospace, monospace;
    font-size: 22px; letter-spacing: 0.08em; font-weight: 600; }
  .title span { color: var(--signal); }
  .meta { font-family: "IBM Plex Mono", monospace; font-size: 12px;
    color: var(--ink-dim); letter-spacing: 0.04em; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
    gap: 14px; margin-bottom: 32px; }
  .card { background: var(--panel); border: 1px solid var(--line);
    border-radius: 10px; padding: 16px 16px 14px; position: relative; overflow: hidden; }
  .card-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em;
    color: var(--ink-dim); margin-bottom: 8px; }
  .card-value { font-family: "IBM Plex Mono", monospace; font-size: 28px;
    font-weight: 600; line-height: 1; margin-bottom: 10px; }
  .card-trend { display: flex; gap: 14px; font-size: 12px; color: var(--ink-dim);
    font-family: "IBM Plex Mono", monospace; margin-bottom: 8px; flex-wrap: wrap; }
  .delta { font-weight: 600; }
  .delta.mid { color: var(--amber); }
  .delta.up { color: var(--up); } .delta.down { color: var(--down); } .delta.flat { color: var(--flat); }
  .spark { width: 100%; height: 32px; display: block; opacity: 0.85; }
  .section-title { font-family: "IBM Plex Mono", monospace; font-size: 13px;
    text-transform: uppercase; letter-spacing: 0.1em; color: var(--ink-dim); margin: 0 0 12px; }
  .flags { border-radius: 10px; padding: 20px 22px; margin-bottom: 32px;
    border: 1px solid var(--line); background: var(--panel); }
  .flags.has-flags { background: var(--warn-bg); border-color: var(--warn-line); }
  .flags h2 { margin: 0 0 10px; font-size: 15px; letter-spacing: 0.02em; }
  .flag-list { margin: 0; padding-left: 18px; }
  .flag-list li { margin: 6px 0; font-size: 14px; }
  .all-clear { margin: 0; color: var(--signal); font-size: 14px; }
  .panel { background: var(--panel); border: 1px solid var(--line);
    border-radius: 10px; padding: 20px 22px; }
  .top-table { width: 100%; border-collapse: collapse; font-size: 14px; }
  .top-table td { padding: 8px 6px; border-bottom: 1px solid var(--line); }
  .top-table tr:last-child td { border-bottom: none; }
  .top-table th { text-align: right; font-weight: 500; color: var(--ink-dim); font-size: 12px;
    padding: 4px 6px; border-bottom: 1px solid var(--line); }
  .top-table th:first-child { text-align: left; }
  .num { text-align: right; font-family: "IBM Plex Mono", monospace;
    color: var(--ink-dim); white-space: nowrap; }
  .num.strong { color: var(--ink); font-weight: 600; }
  .empty { color: var(--ink-dim); margin: 0; font-size: 14px; }
  .bar-track { height: 6px; background: var(--panel-2); border-radius: 3px; overflow: hidden; }
  .bar { height: 100%; background: var(--signal); border-radius: 3px; }
  .bar.warn { background: var(--amber); } .bar.bad { background: var(--down); }
  .band { font-family: "IBM Plex Mono", monospace; font-size: 15px; font-weight: 600;
    letter-spacing: 0.14em; text-transform: uppercase; color: var(--signal);
    margin: 40px 0 16px; padding-top: 14px; border-top: 1px solid var(--line); }
  section:first-of-type .band { margin-top: 0; border-top: none; padding-top: 0; }
  .two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 14px; margin-bottom: 18px; }
  .two-col .panel { margin: 0; }
  .feeds { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px 16px; }
  .feed { display: flex; justify-content: space-between; align-items: center; gap: 6px;
    font-size: 13px; padding: 3px 0; }
  .sub-title { font-family: "IBM Plex Mono", monospace; font-size: 12px;
    text-transform: uppercase; letter-spacing: 0.1em; color: var(--ink-dim); margin: 0 0 10px; }
  .kv { display: flex; justify-content: space-between; gap: 10px; padding: 6px 0;
    border-bottom: 1px solid var(--line); font-size: 14px; }
  .kv:last-child { border-bottom: none; }
  .kv .v { font-family: "IBM Plex Mono", monospace; font-weight: 600; white-space: nowrap; }
  .small { font-size: 11px; color: var(--ink-dim); font-family: "IBM Plex Mono", monospace; }
  .note { font-size: 11px; color: var(--ink-dim); margin-top: 6px; font-family: "IBM Plex Mono", monospace; }
  .chip { display: inline-block; font-family: "IBM Plex Mono", monospace; font-size: 11px;
    padding: 2px 7px; border-radius: 4px; background: var(--panel-2); color: var(--ink-dim);
    border: 1px solid var(--line); }
  .chip.ok { color: var(--up); }
  .chip.warn { color: var(--amber); background: var(--warn-bg); }
  .chip.stale, .chip.bad { color: var(--down); background: var(--warn-bg); border-color: var(--warn-line); }
  .step { font-size: 15px; margin: 4px 0 10px; }
  .bp-chart { width: 100%; height: 120px; display: block; margin: 6px 0 4px; }
  .legend { display: flex; gap: 14px; font-size: 11px; color: var(--ink-dim);
    font-family: "IBM Plex Mono", monospace; }
  .legend i { display: inline-block; width: 10px; height: 2px; vertical-align: middle; margin-right: 4px; }
  .hero { background: var(--panel); border: 1px solid var(--line); border-radius: 12px;
    padding: 22px 26px; margin-bottom: 16px; }
  .hero-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
  .hero-col { padding: 4px 22px; border-left: 1px solid var(--line); }
  .hero-col:first-child { padding-left: 0; border-left: none; }
  .hero-label { font-size: 15px; color: var(--ink-dim); margin-bottom: 6px; }
  .hero-value { font-family: "IBM Plex Mono", monospace; font-size: 44px; font-weight: 700;
    line-height: 1.1; margin-bottom: 8px; }
  .hero-sub { display: block; font-family: "IBM Plex Mono", monospace; font-size: 13px;
    color: var(--ink-dim); margin-top: 4px; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 14px; margin-bottom: 18px; }
  .kpi { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 18px 18px 14px; }
  .kpi-value { font-family: "IBM Plex Mono", monospace; font-size: 34px; font-weight: 700;
    line-height: 1.1; margin: 4px 0 10px; }
  .flags h2 { font-size: 17px; }
  .flag-list li, .all-clear { font-size: 15px; }
  footer { margin-top: 40px; font-size: 11px; color: var(--ink-dim);
    font-family: "IBM Plex Mono", monospace; letter-spacing: 0.04em; }
  @media (prefers-reduced-motion: no-preference) {
    .card { transition: border-color .15s; } .card:hover { border-color: var(--signal); }
  }
"""

# ---------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s), quote=True)


def num(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", "")
    if s in ("", "—", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(s):
    s = str(s or "").strip()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    return None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def fmt_hm(minutes):
    if minutes is None:
        return "–"
    m = int(round(minutes))
    return "%dh %02dm" % (m // 60, m % 60)


def fmt_num(v, dec=0):
    if v is None:
        return "–"
    return ("{:,.%df}" % dec).format(v)


def short_date(d):
    return d.strftime("%b ") + str(d.day)


def age_chip(d, today, warn_days, stale_days, label=None):
    if d is None:
        return '<span class="chip stale">none</span>'
    days = (today - d).days
    txt = label or ("today" if days <= 0 else "%dd ago" % days)
    cls = "ok" if days <= warn_days else ("warn" if days <= stale_days else "stale")
    return '<span class="chip %s" title="%s">%s</span>' % (cls, d.isoformat(), esc(txt))


def sparkline(values, good_up=True, w=120, h=32):
    pts = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(pts) < 2:
        return ""
    lo = min(v for _, v in pts)
    hi = max(v for _, v in pts)
    span = (hi - lo) or 1.0
    n = max(len(values) - 1, 1)
    coords = " ".join("%.1f,%.1f" % (i * w / n, h - (v - lo) / span * (h - 2) - 1) for i, v in pts)
    first, last = pts[0][1], pts[-1][1]
    better = (last >= first) if good_up else (last <= first)
    color = "var(--up)" if better or last == first else "var(--down)"
    return ('<svg class="spark" viewBox="0 0 %d %d" preserveAspectRatio="none">'
            '<polyline points="%s" fill="none" stroke="%s" stroke-width="2"/></svg>' % (w, h, coords, color))


def delta_html(label, cur, prev, good_up=True, pct=True, unit=""):
    if cur is None or prev is None or prev == 0:
        return '<span class="trend-item">%s <span class="delta flat">–</span></span>' % label
    change = (cur - prev) / abs(prev) * 100 if pct else cur - prev
    if abs(change) < (1.0 if pct else 0.05):
        return '<span class="trend-item">%s <span class="delta flat">→ %s</span></span>' % (
            label, ("%.1f%%" % abs(change)) if pct else "0")
    arrow = "▲" if change > 0 else "▼"
    good = (change > 0) == good_up
    cls = "up" if good else "down"
    txt = ("%.1f%%" % abs(change)) if pct else ("%.1f%s" % (abs(change), unit))
    return '<span class="trend-item">%s <span class="delta %s">%s %s</span></span>' % (label, cls, arrow, txt)


# ---------------------------------------------------------------- data

def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def parse_daily(rows):
    out = {}
    if not rows:
        return out
    head = [h.strip().lower() for h in rows[0]]

    def col(*names):
        for n in names:
            for i, h in enumerate(head):
                if h.startswith(n):
                    return i
        return None

    ix = {
        "steps": col("steps"), "asleep": col("sleep minutes asleep"), "awake": col("sleep minutes awake"),
        "deep": col("deep"), "light": col("light"), "rem": col("rem"), "rhr": col("resting hr"),
        "hrv": col("hrv"), "weight": col("weight"), "synced": col("synced"),
        "bodyfat": col("body fat"), "azm": col("active zone"), "active": col("active min"),
        "workout_min": col("workout min"), "workouts": col("workouts"), "spo2": col("spo2"),
        "resp": col("breathing"), "skintemp": col("skin temp"), "vo2": col("vo2"),
    }
    for r in rows[1:]:
        d = parse_date(r[0] if r else "")
        if not d:
            continue
        rec = {}
        for k, i in ix.items():
            v = r[i] if i is not None and i < len(r) else ""
            rec[k] = v if k in ("synced", "workouts") else num(v)
        if rec.get("weight") is not None:
            if rec["weight"] > 500:  # the API sometimes reports grams
                rec["weight"] = rec["weight"] / 1000.0
            rec["weight_lb"] = rec["weight"] * KG_TO_LB
        else:
            rec["weight_lb"] = None
        out[d] = rec
    return out


def parse_bp(rows):
    out = []
    for r in (rows or [])[1:]:
        d = parse_date(r[0] if r else "")
        sys_ = num(r[2]) if len(r) > 2 else None
        dia = num(r[3]) if len(r) > 3 else None
        if not d or sys_ is None or dia is None:
            continue
        out.append({"date": d, "time": r[1] if len(r) > 1 else "", "sys": sys_, "dia": dia,
                    "pulse": num(r[4]) if len(r) > 4 else None,
                    "note": r[7] if len(r) > 7 else ""})
    out.sort(key=lambda x: (x["date"], str(x["time"])))
    return out


# Overnight readings the sheet dates by wake-up day; moved to the night they belong to.
SLEEP_KEYS = ("asleep", "awake", "deep", "light", "rem", "spo2", "resp", "skintemp")


def shift_sleep(daily, today):
    """The sheet dates sleep by the morning you woke up. Re-key it to the night it
    started, so one row = that day's steps + the night after it. Today's row (partial
    steps) is dropped, but its sleep (last night) moves onto yesterday."""
    out = {}
    for d, rec in daily.items():
        base = {k: v for k, v in rec.items() if k not in SLEEP_KEYS}
        if d < today:
            out.setdefault(d, {}).update(base)
        night = d - dt.timedelta(days=1)
        slot = out.setdefault(night, {})
        for k in SLEEP_KEYS:
            slot[k] = rec.get(k)
    for d in list(out):
        if d >= today or all(v is None for k, v in out[d].items() if k not in ("synced",)):
            out.pop(d)
    return out


def add_stress(daily):
    """Estimated daily stress (0-100, 50 = your usual) from what the band already measures:
    HRV (lower = more stress), resting HR (higher), sleep the night before (shorter) and
    skin temp that night (higher). Each is compared with your own previous 28 days.
    Not a medical score; Google Health doesn't share Fitbit's own stress score."""
    import statistics as st
    parts = (("hrv", -1.0, 0), ("rhr", 1.0, 0), ("asleep", -0.6, 1), ("skintemp", 0.4, 1))
    for d in sorted(daily):
        zs, ws = [], 0.0
        for key, w, lag in parts:
            ok = (lambda x: x is not None and x >= 180) if key == "asleep" else (lambda x: x is not None)  # band off = no sleep data
            v = daily.get(d - dt.timedelta(days=lag), {}).get(key)
            v = v if ok(v) else None
            hist = [daily[x].get(key) for x in (d - dt.timedelta(days=lag + i) for i in range(1, 29)) if x in daily]
            hist = [h for h in hist if ok(h)]
            if v is None or len(hist) < 7:
                continue
            sd = st.pstdev(hist) or 1.0
            zs.append(w * (v - st.mean(hist)) / sd)
            ws += abs(w)
        if ws >= 1.5:  # needs at least HRV or RHR plus one more
            daily[d]["stress"] = max(0.0, min(100.0, 50 + 20 * sum(zs) / ws))


def stress_word(v):
    if v is None:
        return "–", "stale"
    if v >= 75:
        return "high", "bad"
    if v >= 60:
        return "elevated", "warn"
    if v <= 35:
        return "low", "ok"
    return "usual", "ok"


def bp_category(s, d):
    if s >= 180 or d >= 120:
        return "severe", "bad"
    if s >= 140 or d >= 90:
        return "stage 2", "bad"
    if s >= 130 or d >= 80:
        return "stage 1", "warn"
    if s >= 120:
        return "elevated", "warn"
    return "normal", "ok"


def window(daily, end, days, key):
    return [daily[end - dt.timedelta(days=i)].get(key) if (end - dt.timedelta(days=i)) in daily else None
            for i in range(days)]


# ---------------------------------------------------------------- sections

METRICS = [
    # key, label, good_up, fmt, unit-note
    ("stress", "Stress (estimated, 50 = usual)", False, lambda v: fmt_num(v), ""),
    ("asleep", "Sleep", True, lambda v: fmt_hm(v), ""),
    ("steps", "Steps (yesterday)", True, lambda v: fmt_num(v), ""),
    ("rhr", "Resting heart rate", False, lambda v: fmt_num(v), "bpm"),
    ("hrv", "HRV", True, lambda v: fmt_num(v, 1), "ms"),
    ("deep", "Deep sleep", True, lambda v: fmt_hm(v), ""),
    ("rem", "REM sleep", True, lambda v: fmt_hm(v), ""),
    ("awake", "Awake in bed", False, lambda v: fmt_hm(v), ""),
    ("bodyfat", "Body fat", False, lambda v: fmt_num(v, 1), "%"),
]

# Values that hover around zero: show the change itself, not a percentage.
ABS_DELTA = ("skintemp",)

FITNESS = [
    ("azm", "Active zone minutes", True, lambda v: fmt_num(v), "min"),
    ("active", "Brisk minutes", True, lambda v: fmt_num(v), "min"),
    ("vo2", "Cardio fitness (VO2 max)", True, lambda v: fmt_num(v, 1), ""),
]

VITALS = [
    ("spo2", "Blood oxygen (night avg)", True, lambda v: fmt_num(v, 1), "%"),
    ("resp", "Breathing rate (night)", False, lambda v: fmt_num(v, 1), "/min"),
    ("skintemp", "Skin temp vs your baseline", False, lambda v: "%+.1f" % v, "°C"),
]


# (date, lb) for every weigh-in, taken from the raw sheet rows (today's row included,
# because the dashboard drops today's partial row but a weigh-in is still a weigh-in).
WEIGHINS = []


def weight_card(today):
    """Weekly weigh-ins: latest reading, change since the previous weigh-in and since about
    four weeks ago. No 7-day average, since there is one reading a week."""
    if not WEIGHINS:
        return ('<div class="card"><div class="card-label">Weight</div>'
                '<div class="card-value">–</div><div class="note">no weigh-ins yet · '
                'step on the scale and it shows up here</div></div>')
    d, lb = WEIGHINS[-1]
    prev = WEIGHINS[-2] if len(WEIGHINS) > 1 else None
    month = None
    for pd_, plb in WEIGHINS[:-1]:
        gap = (d - pd_).days
        if 21 <= gap <= 45 and (month is None or abs(gap - 28) < abs((d - month[0]).days - 28)):
            month = (pd_, plb)
    age = (today - d).days
    when = "today" if age <= 0 else ("yesterday" if age == 1 else "%dd ago" % age)
    prev_txt = ("vs %s" % short_date(prev[0])) if prev else ""
    series = [x[1] for x in WEIGHINS[-12:]]
    return (
        '<div class="card"><div class="card-label">Weight</div>'
        '<div class="card-value">%s<span class="small"> lb</span></div>'
        '<div class="card-trend">%s %s</div>'
        '<div class="note">weigh-in %s · %s%s</div>%s</div>' % (
            esc(fmt_num(lb, 1)),
            delta_html("last", lb, prev[1] if prev else None, False, False, " lb"),
            delta_html("~4wk", lb, month[1] if month else None, False, False, " lb"),
            short_date(d), when, (" · " + prev_txt) if prev_txt else "", sparkline(series, False)))


def body_cards(daily, last, metrics=None, extra=None):
    cards = list(extra or [])
    for key, label, good_up, fmt, unit in (metrics or METRICS):
        latest_d = None
        for i in range(0, 14):
            d = last - dt.timedelta(days=i)
            if d in daily and daily[d].get(key) is not None:
                latest_d = d
                break
        if latest_d is None:
            if key == "weight_lb":
                cards.append('<div class="card"><div class="card-label">Weight</div>'
                             '<div class="card-value">–</div><div class="note">no weigh-ins yet · '
                             'step on the scale and it shows up here</div></div>')
            continue
        val = daily[latest_d][key]
        w7 = mean(window(daily, last, 7, key))
        p7 = mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(7, 14)])
        w28 = mean(window(daily, last, 28, key))
        p28 = mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(28, 56)])
        series = list(reversed(window(daily, last, 28, key)))
        avg_txt = fmt(w7) if w7 is not None else "–"
        note = "7-day avg %s%s · %s" % (avg_txt, (" " + unit) if unit else "", short_date(latest_d))
        cards.append(
            '<div class="card"><div class="card-label">%s</div>'
            '<div class="card-value">%s<span class="small"> %s</span></div>'
            '<div class="card-trend">%s %s</div>'
            '<div class="note">%s</div>%s</div>' % (
                esc(label), esc(fmt(val)), esc(unit),
                delta_html("7d", w7, p7, good_up, key not in ABS_DELTA, " " + unit), delta_html("28d", w28, p28, good_up, key not in ABS_DELTA, " " + unit),
                esc(note), sparkline(series, good_up)))
    return '<div class="grid">%s</div>' % "".join(cards)


def bp_chart(bp, start, goal):
    pts = [b for b in bp if b["date"] >= start]
    if len(pts) < 2:
        return ""
    w, h = 600, 120
    lo, hi = 60, 170
    t0 = pts[0]["date"].toordinal()
    t1 = max(pts[-1]["date"].toordinal(), t0 + 1)

    def xy(b, k):
        x = (b["date"].toordinal() - t0) / (t1 - t0) * (w - 8) + 4
        y = h - (min(max(b[k], lo), hi) - lo) / (hi - lo) * h
        return "%.1f,%.1f" % (x, y)

    def gy(v):
        return h - (v - lo) / (hi - lo) * h

    s_line = " ".join(xy(b, "sys") for b in pts)
    d_line = " ".join(xy(b, "dia") for b in pts)
    dots = "".join('<circle cx="%s" cy="%s" r="2.2" fill="%s"/>' % (
        xy(b, k).split(",")[0], xy(b, k).split(",")[1], c)
        for b in pts for k, c in (("sys", "var(--signal)"), ("dia", "var(--amber)")))
    return ('<svg class="bp-chart" viewBox="0 0 %d %d" preserveAspectRatio="none">'
            '<line x1="0" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--signal)" stroke-dasharray="4 4" opacity=".45"/>'
            '<line x1="0" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--amber)" stroke-dasharray="4 4" opacity=".45"/>'
            '<polyline points="%s" fill="none" stroke="var(--signal)" stroke-width="1.6"/>'
            '<polyline points="%s" fill="none" stroke="var(--amber)" stroke-width="1.6"/>%s</svg>'
            '<div class="legend"><span><i style="background:var(--signal)"></i>systolic (goal line %d)</span>'
            '<span><i style="background:var(--amber)"></i>diastolic (goal line %d)</span>'
            '<span>%s – %s</span></div>' % (
                w, h, w, gy(goal[0]), gy(goal[0]), w, gy(goal[1]), gy(goal[1]),
                s_line, d_line, dots, goal[0], goal[1], short_date(pts[0]["date"]), short_date(pts[-1]["date"])))


def bp_section(bp, today, cfg):
    goal = cfg.get("bp_goal", [130, 80])
    meds = parse_date(cfg.get("bp_meds_start", "")) or dt.date(2026, 7, 1)
    if not bp:
        return '<div class="panel"><p class="empty">No blood pressure readings yet.</p></div>'
    latest = bp[-1]
    cat, cls = bp_category(latest["sys"], latest["dia"])
    on = [b for b in bp if b["date"] >= meds]
    before = [b for b in bp if b["date"] < meds]
    last30 = [b for b in bp if (today - b["date"]).days < 30]
    at_goal = [b for b in on if b["sys"] < goal[0] and b["dia"] < goal[1]]

    def avg(rows):
        if not rows:
            return "–"
        return "%d/%d" % (round(mean([r["sys"] for r in rows])), round(mean([r["dia"] for r in rows])))

    pct_goal = (100.0 * len(at_goal) / len(on)) if on else 0
    bar_cls = "" if pct_goal >= 75 else ("warn" if pct_goal >= 40 else "bad")
    left = (
        '<div class="panel"><div class="sub-title">Blood pressure · goal under %d/%d</div>'
        '<div class="card-value">%d/%d<span class="small"> latest · %s</span></div>'
        '<div style="margin:-2px 0 10px"><span class="chip %s">%s</span></div>'
        '<div class="kv"><span>Last 30 days (%d readings)</span><span class="v">%s</span></div>'
        '<div class="kv"><span>On meds, since %s (%d)</span><span class="v">%s</span></div>'
        '<div class="kv"><span>Before meds (%d)</span><span class="v">%s</span></div>'
        '<div class="kv"><span>On-meds readings under goal</span><span class="v">%d of %d</span></div>'
        '<div class="bar-track"><div class="bar %s" style="width:%d%%"></div></div>'
        '<div class="note">Bottom number has been the one above goal: watch the amber line.</div>'
        '</div>' % (
            goal[0], goal[1], latest["sys"], latest["dia"], short_date(latest["date"]), cls, cat,
            len(last30), avg(last30), short_date(meds), len(on), avg(on), len(before), avg(before),
            len(at_goal), len(on), bar_cls, round(pct_goal)))
    rows = []
    for b in reversed(bp[-8:]):
        c, k = bp_category(b["sys"], b["dia"])
        rows.append('<tr><td>%s</td><td class="num strong">%d/%d</td><td class="num"><span class="chip %s">%s</span></td></tr>' % (
            esc(b["date"].strftime("%a %b ") + str(b["date"].day)), b["sys"], b["dia"], k, c))
    right = ('<div class="panel"><div class="sub-title">Since meds started</div>%s'
             '<div class="sub-title" style="margin-top:16px">Last 8 readings</div>'
             '<table class="top-table"><tbody>%s</tbody></table></div>' % (
                 bp_chart(bp, meds - dt.timedelta(days=14), goal), "".join(rows)))
    return '<div class="two-col">%s%s</div>' % (left, right)


def lab_status(t):
    val = t["history"][-1][1]
    lo, hi = t.get("target_min"), t.get("target_max")
    if t.get("display") == "<0.1":
        return "ok", "in range"
    if hi is not None and val > hi:
        far = val > hi * 1.25
        return ("bad" if far else "warn"), "above goal"
    if lo is not None and val < lo:
        return "warn", "below goal"
    return "ok", "in range"


def labs_section(labs):
    tests = labs.get("tests", [])
    if not tests:
        return '<div class="panel"><p class="empty">No labs in labs.json yet.</p></div>'
    groups = []
    for g in ["Heart", "Sugar & kidneys", "Other"]:
        rows = []
        for t in [x for x in tests if x.get("group") == g]:
            hist = t["history"]
            when, val = hist[-1]
            prev = hist[-2] if len(hist) > 1 else None
            cls, txt = lab_status(t)
            shown = t.get("display") or ("%g" % val)
            good_up = t.get("target_min") is not None and t.get("target_max") is None
            prev_txt = ""
            if prev and not t.get("display"):
                prev_txt = '%s <span class="small">%s</span>' % ("%g" % prev[1], esc(prev[0]))
            extra = ""
            if t.get("lifetime"):
                extra = ' <span class="small">· once is usually enough</span>'
            elif t.get("recheck"):
                extra = ' <span class="chip warn">recheck %s</span>' % esc(t["recheck"])
            spark = sparkline([h[1] for h in hist], good_up) if len(hist) > 2 and not t.get("display") else ""
            rows.append(
                '<tr><td>%s%s<span class="small" style="display:block">goal %s</span></td>'
                '<td class="num strong">%s <span class="small">%s</span><span class="small" style="display:block">%s</span></td>'
                '<td class="num">%s</td><td style="width:110px">%s</td>'
                '<td class="num"><span class="chip %s">%s</span></td></tr>' % (
                    esc(t["name"]), extra, esc(t.get("goal", "")), esc(shown), esc(t.get("unit", "")), esc(when),
                    prev_txt or '<span class="small">–</span>', spark, cls, txt))
        if rows:
            groups.append('<div class="panel" style="margin-bottom:14px"><div class="sub-title">%s</div>'
                          '<table class="top-table"><thead><tr><th>Test</th><th>Latest</th><th>Before</th>'
                          '<th>Trend</th><th></th></tr></thead><tbody>%s</tbody></table></div>' % (esc(g), "".join(rows)))
    return "".join(groups)


# key, label, goal text, check(v) -> ok?   (Food tab: one row per meal)
FOOD_COLS = [
    ("cal", "Cal", "", None),
    ("protein", "Protein", "~100 g", lambda v: v >= 90),
    ("fiber", "Fiber", "30 g+", lambda v: v >= 30),
    ("satfat", "Sat fat", "under 13 g", lambda v: v < 13),
    ("sugar", "Added sugar", "36 g or less", lambda v: v <= 36),
    ("sodium", "Sodium mg", "under 1,500 (max 2,300)", None),
]


def tier(key, v, check):
    """('up'|'mid'|'down', chip class, chip text) for a food value."""
    if key == "sodium":
        if v <= 1500:
            return "up", "ok", "on goal"
        if v <= 2300:
            return "mid", "warn", "over ideal"
        return "down", "bad", "over limit"
    ok = check(v)
    return ("up", "ok", "on goal") if ok else ("down", "warn", "off goal")


def parse_food(rows):
    out = []
    if not rows:
        return out
    head = [h.strip().lower() for h in rows[0]]

    def col(n):
        return next((i for i, h in enumerate(head) if h.startswith(n)), None)

    ix = {"meal": col("meal"), "what": col("what"), "cal": col("calories"), "protein": col("protein"),
          "fiber": col("fiber"), "satfat": col("sat fat"), "sugar": col("added sugar"), "sodium": col("sodium"), "how": col("how logged")}
    for k, r in enumerate(rows[1:]):
        d = parse_date(r[0] if r else "")
        if not d:
            continue
        g = lambda key: r[ix[key]] if ix[key] is not None and ix[key] < len(r) else ""
        rec = {"date": d, "order": k, "meal": g("meal"), "what": g("what"), "how": g("how").strip().lower()}
        for key in ("cal", "protein", "fiber", "satfat", "sugar", "sodium"):
            rec[key] = num(g(key)) or 0
        out.append(rec)
    return out


def food_section(food, today):
    if not food:
        return ('<div class="panel"><p class="empty">No meals logged yet. Send a photo or a line about what you ate '
                'and it shows up here.</p></div>')
    days = [today - dt.timedelta(days=i) for i in range(7)]
    by_day = {d: [f for f in food if f["date"] == d] for d in days}

    def cell(key, v, check):
        if (check is None and key != "sodium") or not color:
            return '<td class="num">%s</td>' % fmt_num(v)
        return '<td class="num"><span class="delta %s">%s</span></td>' % (tier(key, v, check)[0], fmt_num(v))

    rows, full_days = [], []
    for d in days:
        meals = by_day[d]
        label = "Today" if d == today else short_date(d)
        if not meals:
            rows.append('<tr><td>%s</td><td class="num" colspan="6"><span class="note">nothing logged</span></td><td></td></tr>' % label)
            continue
        tot = {k: sum(m[k] for m in meals) for k, _, _, _ in FOOD_COLS}
        partial = all(m["how"] == "auto default" for m in meals)
        color = d != today and not partial  # judge only finished, fully logged days
        if d != today and not partial:
            full_days.append(tot)
        mark = '<span class="chip warn">breakfast only</span>' if partial else ""
        rows.append('<tr><td>%s</td>%s<td class="num">%s</td></tr>' % (
            label, "".join(cell(k, tot[k], c) for k, _, _, c in FOOD_COLS), mark))
    head = "".join('<th>%s</th>' % esc(lbl) for _, lbl, _, _ in FOOD_COLS)
    table = ('<table class="top-table"><thead><tr><th></th>%s<th></th></tr></thead><tbody>%s</tbody></table>' % (
        head, "".join(rows)))
    if full_days:
        avg = []
        for key, lbl, goal, check in FOOD_COLS:
            v = mean([t[key] for t in full_days])
            chip = "" if (check is None and key != "sodium") else ' <span class="chip %s">%s</span>' % tier(key, v, check)[1:]
            avg.append('<div class="kv"><span>%s%s</span><span class="v">%s%s</span></div>' % (
                esc(lbl), (" · goal " + esc(goal)) if goal else "", fmt_num(v), chip))
        avg_html = ('<div class="sub-title">Average of %d fully logged day%s</div>%s' % (
            len(full_days), "" if len(full_days) == 1 else "s", "".join(avg)))
    else:
        avg_html = '<div class="sub-title">Averages</div><p class="empty">Not enough fully logged days yet (days with only the automatic breakfast don\'t count).</p>'
    recent = sorted(food, key=lambda f: (f["date"], f["order"]), reverse=True)[:5]
    meals_html = "".join(
        '<div class="kv"><span>%s · %s</span><span class="v">%s · %s cal</span></div>' % (
            short_date(m["date"]), esc(m["meal"]),
            esc(m["what"] if len(m["what"]) <= 30 else m["what"][:29].rstrip() + "…"), fmt_num(m["cal"])) for m in recent)
    return ('<div class="two-col"><div class="panel"><div class="sub-title">Last 7 days (daily totals, g)</div>%s</div>'
            '<div class="panel">%s<div class="sub-title" style="margin-top:18px">Last 5 meals</div>%s</div></div>' % (
                table, avg_html, meals_html))


# date -> steps, from the raw sheet rows (today's partial count included)
STEPS_RAW = {}


def steps_html(today, cfg):
    goal = cfg.get("steps_goal", 5000)
    days = [today - dt.timedelta(days=i) for i in range(14)]
    vals = [STEPS_RAW.get(d) for d in days]
    top = max([v for v in vals if v] + [goal]) or 1
    rows = []
    for d, v in zip(days, vals):
        label = ("Today (so far)" if d == today else short_date(d))
        if v is None:
            rows.append('<tr><td>%s</td><td class="num" colspan="2"><span class="note">not synced yet</span></td></tr>' % label)
            continue
        cls = "" if v >= goal else " warn"
        rows.append('<tr><td>%s</td><td class="num strong">%s</td><td style="width:55%%"><div class="bar-track">'
                    '<div class="bar%s" style="width:%.0f%%"></div></div></td></tr>' % (
                        label, fmt_num(v), cls, min(v / top * 100, 100)))
    done = [v for d, v in zip(days, vals) if v is not None and d != today]
    avg = ("%s steps/day average over the last %d finished days · goal %s" % (fmt_num(mean(done)), len(done), fmt_num(goal))) if done else ""
    return ('<div class="panel"><div class="sub-title">Daily steps (last 14 days)</div>'
            '<table class="top-table"><tbody>%s</tbody></table><div class="note" style="margin-top:8px">%s</div></div>' % (
                "".join(rows), esc(avg)))


def week_panel(daily, last, cfg, bp, today):
    def avg_range(key, a, b):
        return mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(a, b)])

    rows = []
    spec = [("asleep", "Sleep / night", fmt_hm, True), ("steps", "Steps / day", fmt_num, True),
            ("rhr", "Resting HR", fmt_num, False), ("hrv", "HRV", lambda v: fmt_num(v, 1), True)]
    for key, label, f, good_up in spec:
        cur = avg_range(key, 0, 7)
        base = avg_range(key, 7, 35)
        d = delta_html("", cur, base, good_up).replace('<span class="trend-item"> ', '<span class="trend-item">')
        rows.append('<tr><td>%s</td><td class="num strong">%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
            label, f(cur) if cur is not None else "–", f(base) if base is not None else "–", d))
    nights = [daily.get(last - dt.timedelta(days=i), {}).get("asleep") for i in range(7)]
    short = sum(1 for n in nights if n is not None and n < cfg.get("sleep_goal_min", 420))
    logged = sum(1 for n in nights if n is not None)
    steps = [daily.get(last - dt.timedelta(days=i), {}).get("steps") for i in range(7)]
    goal_days = sum(1 for s in steps if s is not None and s >= cfg.get("steps_goal", 5000))
    bp_week = [b for b in bp if (today - b["date"]).days < 7]
    azm_week = sum(v for v in window(daily, last, 7, "azm") if v is not None)
    wk = [daily.get(last - dt.timedelta(days=i), {}) for i in range(7)]
    n_workouts = sum(len([x for x in (r.get("workouts") or "").split(",") if x.strip()]) for r in wk)
    wk_min = sum(r.get("workout_min") or 0 for r in wk)
    left = ('<div class="panel"><div class="sub-title">Last 7 days vs the 4 weeks before</div>'
            '<table class="top-table"><thead><tr><th></th><th>7d</th><th>before</th><th></th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<div class="kv" style="margin-top:8px"><span>Nights under 7 h</span><span class="v">%d of %d</span></div>'
            '<div class="kv"><span>Days at %s+ steps</span><span class="v">%d of 7</span></div>'
            '<div class="kv"><span>Active zone minutes (goal 150/wk)</span><span class="v">%s</span></div>'
            '<div class="kv"><span>BP readings this week</span><span class="v">%d</span></div></div>' % (
                "".join(rows), short, logged, fmt_num(cfg.get("steps_goal", 5000)), goal_days,
                fmt_num(azm_week), len(bp_week)))
    nxt = "".join('<div class="kv"><span>%s</span></div>' % esc(x) for x in cfg.get("next_up", []))
    right = ('<div class="panel"><div class="sub-title">This week\'s baby step</div>'
             '<div class="step">%s</div><div class="note">One small change at a time. '
             'Update current_step in config.json (the Monday briefing names the next one).</div>'
             '<div class="sub-title" style="margin-top:18px">Coming up</div>%s</div>' % (
                 esc(cfg.get("current_step", "")), nxt))
    return '<div class="two-col">%s%s</div>' % (left, right)


def flags_html(daily, last, bp, today, cfg, feed_age_days):
    flags = []
    goal = cfg.get("bp_goal", [130, 80])
    for b in bp:
        if (today - b["date"]).days <= 14 and (b["sys"] >= 180 or b["dia"] >= 120):
            flags.append("<b>BP %d/%d on %s: recheck, and call your doctor if it stays this high.</b>" % (
                b["sys"], b["dia"], short_date(b["date"])))
    if feed_age_days is None or feed_age_days > 2:
        flags.append("Fitbit data hasn't synced for %s. If it stays stuck, run authorize() in the Fitbit sync script." % (
            "a while" if feed_age_days is None else "%d days" % feed_age_days))
    if bp:
        gap = (today - bp[-1]["date"]).days
        if gap > 10:
            flags.append("No blood pressure reading in %d days. A couple a week keeps the trend honest." % gap)
        recent = [b for b in bp if (today - b["date"]).days < 30]
        over = [b for b in recent if b["sys"] >= goal[0] or b["dia"] >= goal[1]]
        if len(recent) >= 3 and len(over) * 2 > len(recent):
            flags.append("%d of %d readings in the last 30 days were at or over %d/%d." % (
                len(over), len(recent), goal[0], goal[1]))
    nights = [daily.get(last - dt.timedelta(days=i), {}).get("asleep") for i in range(7)]
    short = sum(1 for n in nights if n is not None and n < 360)
    if short >= 3:
        flags.append("%d of the last 7 nights were under 6 hours of sleep." % short)

    def avg(key, a, b):
        return mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(a, b)])

    r7, r28 = avg("rhr", 0, 7), avg("rhr", 7, 35)
    if r7 is not None and r28 is not None and r7 - r28 >= 3:
        flags.append("Resting heart rate is up %.0f bpm vs your usual (%.0f vs %.0f). Often stress, alcohol, a cold or poor sleep." % (
            r7 - r28, r7, r28))
    h7, h28 = avg("hrv", 0, 7), avg("hrv", 7, 35)
    if h7 is not None and h28 and (h28 - h7) / h28 >= 0.15:
        flags.append("HRV is %.0f%% below your usual (%.1f vs %.1f). A sign to go easy and sleep." % (
            (h28 - h7) / h28 * 100, h7, h28))
    st4 = [v for v in window(daily, last, 4, "stress") if v is not None]
    if len([v for v in st4 if v >= 60]) >= 3:
        flags.append("Stress has been above your usual on %d of the last 4 days (lower HRV, higher resting HR or short sleep). "
                     "Easy day: a walk outside, an early night, less caffeine and alcohol." % len([v for v in st4 if v >= 60]))
    lows = [v for v in window(daily, last, 3, "spo2") if v is not None and v < 92]
    if len(lows) >= 2:
        flags.append("Night-time blood oxygen averaged under 92%% on %d of the last 3 nights. Worth mentioning to your doctor (sleep apnea check)." % len(lows))
    b3, b28 = _avg(daily, last, "resp", 0, 3), _avg(daily, last, "resp", 3, 31)
    t1 = window(daily, last, 1, "skintemp")[0]
    if (b3 is not None and b28 is not None and b3 - b28 >= 2) or (t1 is not None and t1 >= 1.0):
        flags.append("Breathing rate or skin temperature is up overnight. That's often an early sign of a cold or infection: rest up.")
    if not flags:
        return ('<div class="flags clear"><h2>All clear</h2>'
                '<p class="all-clear">Nothing outside your usual range. Pulse is steady.</p></div>')
    return ('<div class="flags has-flags"><h2>Worth a look</h2><ul class="flag-list">%s</ul></div>' %
            "".join("<li>%s</li>" % f for f in flags))


def status_section(daily, last, bp, labs, today, feed, cfg):
    def g(key):
        return daily.get(last, {}).get(key)

    def base(key):
        return mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(1, 29)])

    def vs(key, good_up, f):
        v, b = g(key), base(key)
        if v is None:
            return '<span class="v">–</span>'
        if b is None:
            return '<span class="v">%s</span>' % f(v)
        diff = v - b
        good = (diff >= 0) == good_up
        small = abs(diff) < max(abs(b) * 0.05, 0.5)
        chip = "ok" if small or good else "warn"
        word = "usual" if small else ("better" if good else "below usual" if good_up else "above usual")
        return '<span class="v"><span class="chip %s">%s</span> %s</span>' % (chip, word, f(v))

    left = ('<div class="panel"><div class="sub-title">Yesterday & last night · %s</div>'
            '<div class="kv"><span>Sleep</span>%s</div>'
            '<div class="kv"><span>Steps</span>%s</div>'
            '<div class="kv"><span>Resting heart rate</span>%s</div>'
            '<div class="kv"><span>HRV</span>%s</div>'
            '<div class="kv"><span>Latest BP</span><span class="v">%s</span></div>'
            '<div class="note">"Usual" = your average over the 28 days before.</div></div>' % (
                short_date(last), vs("asleep", True, fmt_hm), vs("steps", True, fmt_num),
                vs("rhr", False, lambda v: "%d bpm" % v), vs("hrv", True, lambda v: "%.1f ms" % v),
                ("%d/%d · %s" % (bp[-1]["sys"], bp[-1]["dia"], short_date(bp[-1]["date"]))) if bp else "–"))

    fitbit_last = max(daily) if daily else None
    weights = [d for d, _ in WEIGHINS]
    sleep_days = [d for d, r in daily.items() if r.get("asleep") is not None]
    hrv_days = [d for d, r in daily.items() if r.get("hrv") is not None]
    lab_d = parse_date(labs.get("last_draw", ""))
    fetched = None
    try:
        fetched = dt.datetime.fromisoformat(feed.get("_fetched_at", "")).date()
    except ValueError:
        pass
    feeds = [
        ("Fitbit sync", age_chip(fitbit_last, today, 2, 4)),
        ("Sleep", age_chip(max(sleep_days) if sleep_days else None, today, 2, 4)),
        ("HRV", age_chip(max(hrv_days) if hrv_days else None, today, 2, 4)),
        ("Blood pressure", age_chip(bp[-1]["date"] if bp else None, today, 7, 14)),
        ("Weight", age_chip(max(weights) if weights else None, today, 7, 30)),
        ("Labs", age_chip(lab_d, today, 400, 500, short_date(lab_d) + " " + str(lab_d.year) if lab_d else None)),
        ("Sheet read", age_chip(fetched, today, 0, 1)),
    ]
    ok = sum(1 for _, c in feeds if 'chip ok' in c)
    right = ('<div class="panel"><div class="sub-title">Feed health · %d of %d current</div><div class="feeds">%s</div>'
             '<div class="note" style="margin-top:12px">Fitbit syncs about 7 AM. BP comes from the phone form. '
             'Labs are typed into labs.json.</div></div>' % (
                 ok, len(feeds), "".join('<div class="feed"><span>%s</span>%s</div>' % (n, c) for n, c in feeds)))
    return right


# ---------------------------------------------------------------- above the fold

def _recent(daily, last, key, days=14):
    for i in range(days):
        d = last - dt.timedelta(days=i)
        if d in daily and daily[d].get(key) is not None:
            return d, daily[d][key]
    return None, None


def _avg(daily, last, key, a, b):
    return mean([daily.get(last - dt.timedelta(days=i), {}).get(key) for i in range(a, b)])


def _vs_usual(v, usual, good_up, f):
    if v is None or usual is None:
        return '<span class="hero-sub">no baseline yet</span>'
    diff = v - usual
    small = abs(diff) < max(abs(usual) * 0.05, 0.5)
    if small:
        return '<span class="hero-sub">about usual (%s)</span>' % f(usual)
    good = (diff > 0) == good_up
    return '<span class="hero-sub"><span class="delta %s">%s</span> vs usual %s</span>' % (
        "up" if good else "down", "▲" if diff > 0 else "▼", f(usual))


def hero_html(daily, last, bp, today, cfg):
    goal = cfg.get("bp_goal", [130, 80])
    sd, sleep = _recent(daily, last, "asleep", 3)
    s_usual = _avg(daily, last, "asleep", 1, 29)
    deep = daily.get(sd, {}).get("deep") if sd else None
    rem = daily.get(sd, {}).get("rem") if sd else None
    sleep_extra = ("deep %s · REM %s" % (fmt_hm(deep), fmt_hm(rem))) if sd else ""
    stale = sd is not None and sd != last  # last night's sleep hasn't reached the sheet yet
    if stale:
        sleep_label = "Sleep · night of %s" % short_date(sd)
        sleep_extra = '<span class="chip warn">last night not synced yet</span> ' + sleep_extra
    else:
        sleep_label = "Sleep last night"
    col1 = ('<div class="hero-col"><div class="hero-label">%s</div>'
            '<div class="hero-value">%s</div>%s<div class="hero-sub">%s</div></div>' % (
                sleep_label, fmt_hm(sleep) if sleep is not None else "–", _vs_usual(sleep, s_usual, True, fmt_hm), sleep_extra))
    if bp:
        b = bp[-1]
        cat, cls = bp_category(b["sys"], b["dia"])
        age = (today - b["date"]).days
        age_cls = "ok" if age <= 7 else ("warn" if age <= 14 else "stale")
        col2 = ('<div class="hero-col"><div class="hero-label">Blood pressure</div>'
                '<div class="hero-value">%d/%d</div>'
                '<div class="hero-sub"><span class="chip %s">%s</span> goal under %d/%d</div>'
                '<div class="hero-sub"><span class="chip %s">%s</span></div></div>' % (
                    b["sys"], b["dia"], cls, cat, goal[0], goal[1], age_cls,
                    "today" if age == 0 else "%s · %dd ago" % (short_date(b["date"]), age)))
    else:
        col2 = '<div class="hero-col"><div class="hero-label">Blood pressure</div><div class="hero-value">–</div></div>'
    std, steps = _recent(daily, last, "steps", 3)
    st_goal = cfg.get("steps_goal", 5000)
    col3 = ('<div class="hero-col"><div class="hero-label">Steps yesterday</div>'
            '<div class="hero-value">%s</div>%s<div class="hero-sub">%s</div></div>' % (
                fmt_num(steps), _vs_usual(steps, _avg(daily, last, "steps", 1, 29), True, fmt_num),
                ("goal %s · %s" % (fmt_num(st_goal), "met" if steps and steps >= st_goal else "not yet")) if steps is not None else ""))
    title = "Last night & yesterday · %s" % short_date(last) if daily else "Waiting for data"
    return '<div class="hero"><div class="sub-title">%s</div><div class="hero-row">%s%s%s</div></div>' % (
        esc(title), col1, col2, col3)


def kpi_html(daily, last, labs):
    tiles = []

    def tile(label, value, trend):
        tiles.append('<div class="kpi"><div class="card-label">%s</div><div class="kpi-value">%s</div>'
                     '<div class="card-trend">%s</div></div>' % (esc(label), value, trend))

    for key, label, good_up, f in (("rhr", "Resting HR", False, lambda v: "%d" % round(v)),
                                   ("hrv", "HRV", True, lambda v: "%.1f" % v)):
        v = _avg(daily, last, key, 0, 7)
        tile(label + " (7d avg)", f(v) if v is not None else "–",
             delta_html("vs usual", v, _avg(daily, last, key, 7, 35), good_up))
    v = _avg(daily, last, "asleep", 0, 7)
    tile("Sleep (7d avg)", fmt_hm(v) if v is not None else "–",
         delta_html("vs usual", v, _avg(daily, last, "asleep", 7, 35), True))
    v = _avg(daily, last, "steps", 0, 7)
    tile("Steps (7d avg)", fmt_num(v), delta_html("vs usual", v, _avg(daily, last, "steps", 7, 35), True))
    sd, sv = _recent(daily, last, "stress", 3)
    word, cls = stress_word(sv)
    tile("Stress (est.)", fmt_num(sv) if sv is not None else "–",
         '<span class="trend-item"><span class="chip %s">%s</span> 7d avg %s</span>' % (
             cls, word, fmt_num(_avg(daily, last, "stress", 0, 7)) if _avg(daily, last, "stress", 0, 7) is not None else "–"))
    apob = next((t for t in labs.get("tests", []) if t.get("key") == "apob"), None)
    if apob:
        when, val = apob["history"][-1]
        cls, txt = lab_status(apob)
        tile("Apo B (lab)", "%g" % val, '<span class="trend-item">%s · goal &lt;%g <span class="delta %s">%s</span></span>' % (
            esc(when), apob.get("target_max", 0), "down" if cls != "ok" else "up",
            "high" if cls != "ok" else "ok"))
    return '<div class="kpis">%s</div>' % "".join(tiles)


# ---------------------------------------------------------------- page

def build_html(now=None):
    now = now or dt.datetime.now()
    today = now.date()
    feed = load_json(FEED, {})
    labs = load_json(LABS, {})
    cfg = load_json(CONFIG, {})
    # In the cloud build, labs and config come from the sheet (feed) so no personal data sits in the repo.
    for key, target in (("labs", labs), ("config", cfg)):
        try:
            v = json.loads(feed.get(key) or "")
            if isinstance(v, dict) and v:
                target.clear()
                target.update(v)
        except (TypeError, ValueError):
            pass
    raw = parse_daily(feed.get("daily"))
    WEIGHINS[:] = sorted((d, r["weight_lb"]) for d, r in raw.items() if r.get("weight_lb") is not None)
    STEPS_RAW.clear()
    STEPS_RAW.update({d: r["steps"] for d, r in raw.items() if r.get("steps") is not None})
    daily = shift_sleep(raw, today)
    add_stress(daily)
    bp = parse_bp(feed.get("bp"))
    last = max(daily) if daily else today - dt.timedelta(days=1)
    feed_age = (today - last).days if daily else None
    err = ""
    if feed.get("_error"):
        err = '<div class="flags has-flags"><h2>Couldn\'t read the sheet</h2><p class="empty">%s · showing the last good copy.</p></div>' % esc(feed["_error"])
    if not feed.get("daily"):
        err += ('<div class="flags has-flags"><h2>No data yet</h2><p class="empty">Run setup_secret.py, '
                'then reload. See README.md.</p></div>')

    body = """
<div class="wrap">
  <header>
    <div class="title">HEALTH <span>//</span> PULSE</div>
    <div class="meta">DATA THROUGH %s &nbsp;·&nbsp; BUILT %s</div>
  </header>
  %s
  %s
  %s
  %s
  <section id="week"><h1 class="band">This week</h1>%s</section>
  <section id="body"><h1 class="band">Body</h1>
    <h2 class="section-title">Sleep, heart & movement</h2>%s</section>
  <section id="fitness"><h1 class="band">Fitness</h1>%s
    <div class="two-col" style="margin-top:14px">%s<div class="panel"><div class="sub-title">Overnight vitals</div>%s</div></div></section>
  <section id="food"><h1 class="band">Food</h1>%s</section>
  <section id="heart"><h1 class="band">Blood pressure</h1>%s</section>
  <section id="labs"><h1 class="band">Labs</h1>%s
    <div class="note">Last draw %s. Goals for Apo B and LDL are the tighter ones many cardiology groups use with a high Lp(a).</div></section>
  <section id="feeds"><h1 class="band">Data feeds</h1>%s</section>
  <footer>Sources: Fitbit Daily sheet (Daily, Blood Pressure and Food tabs; Inspire 3, Omron, Renpho), labs.json. General information, not medical advice.
  Your doctor's advice comes first.</footer>
</div>""" % (
        last.isoformat(), now.strftime("%Y-%m-%d %H:%M"), err,
        hero_html(daily, last, bp, today, cfg),
        kpi_html(daily, last, labs),
        flags_html(daily, last, bp, today, cfg, feed_age),
        week_panel(daily, last, cfg, bp, today),
        body_cards(daily, last, extra=[weight_card(today)]),
        body_cards(daily, last, FITNESS),
        steps_html(today, cfg),
        body_cards(daily, last, VITALS),
        food_section(parse_food(feed.get("food")), today),
        bp_section(bp, today, cfg),
        labs_section(labs),
        esc(labs.get("last_draw", "?")),
        status_section(daily, last, bp, labs, today, feed, cfg))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Health Pulse — %s</title><style>%s</style></head><body>%s</body></html>' % (
                today.isoformat(), CSS, body))


if __name__ == "__main__":
    out = os.path.join(HERE, "health_pulse.html")
    with open(out, "w") as f:
        f.write(build_html())
    print("wrote", out)
