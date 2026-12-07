"""Build the growth center's dataset from the attendee workbook.

Outputs
  data.json   compact, auditable aggregates the browser app renders
  dataset.db  read-only SQLite copy of every sheet plus cleaned views, used by
              the analyst's SQL tool for questions the aggregates do not cover

Columns are matched by header name, so re-ordered or re-exported workbooks load
correctly. Standard library only.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEFAULT_SOURCE = BASE / "Attendee Dataset.xlsx"
NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
REQUIRED = {
    "Targets": ["effective_at", "unique_external_visitors_goal", "registration_goal", "identified_external_people_goal", "marketing_budget_inr"],
    "Campaigns": ["campaign_id", "campaign_name", "channel", "owner_name"],
    "Daily Marketing": ["activity_id", "campaign_id", "activity_date", "marketing_spend_inr"],
    "People": ["person_id", "person_type"],
    "Registrations": ["registration_id", "person_id"],
    "Registration History": ["history_id", "registration_id", "effective_at", "status"],
    "Check-ins": ["event_id", "person_id", "result", "verification"],
}
EXCEL_EPOCH = datetime(1899, 12, 30)


class DatasetError(ValueError):
    pass


def col_index(ref: str) -> int:
    n = 0
    for ch in ref:
        if ch.isalpha():
            n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def read_xlsx(path: Path) -> dict[str, list[dict[str, str]]]:
    """Return {sheet: [ {header: value} ]} for every sheet with a header row."""
    try:
        book = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise DatasetError("File is not a valid .xlsx workbook.") from exc
    with book:
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        relationships = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        rels = {item.attrib["Id"]: item.attrib["Target"] for item in relationships}
        shared: list[str] = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in si.findall(".//m:t", NS)) for si in strings.findall("m:si", NS)]
        result: dict[str, list[dict[str, str]]] = {}
        for sheet in workbook.findall("m:sheets/m:sheet", NS):
            target = rels[sheet.attrib[f"{{{NS['r']}}}id"]].lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            root = ET.fromstring(book.read(target))
            grid: list[dict[int, str]] = []
            for row in root.findall(".//m:sheetData/m:row", NS):
                values: dict[int, str] = {}
                for cell in row.findall("m:c", NS):
                    v = cell.find("m:v", NS)
                    value = v.text if v is not None else ""
                    if cell.attrib.get("t") == "s" and value:
                        value = shared[int(value)]
                    elif cell.attrib.get("t") == "inlineStr":
                        value = "".join(t.text or "" for t in cell.findall(".//m:t", NS))
                    if value not in ("", None):
                        values[col_index(cell.attrib["r"])] = value
                if values:
                    grid.append(values)
            if not grid:
                continue
            header = {i: str(h).strip() for i, h in grid[0].items()}
            result[sheet.attrib["name"]] = [{header[i]: v for i, v in r.items() if i in header} for r in grid[1:]]
        return result


def to_dt(value) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        return EXCEL_EPOCH + timedelta(days=float(value))
    except (TypeError, ValueError):
        pass
    text = str(value).strip().replace("T", " ")
    if len(text) > 19 and text[19] in "+-Z":
        text = text[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[: len(fmt) + 2], fmt)
        except ValueError:
            continue
    return None


def iso(value) -> str:
    dt = to_dt(value)
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else ""


def num(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def validate(src: dict) -> None:
    missing = []
    for sheet, cols in REQUIRED.items():
        if sheet not in src:
            missing.append(f"sheet '{sheet}'")
            continue
        present = set().union(*(r.keys() for r in src[sheet])) if src[sheet] else set()
        missing += [f"{sheet}.{c}" for c in cols if c not in present]
    if missing:
        raise DatasetError("Workbook is missing: " + ", ".join(missing[:8]))


def dedupe(rows, key):
    out = {}
    for r in rows:
        k = r.get(key)
        if k and k not in out:
            out[k] = r
    return out


def build(source: Path = DEFAULT_SOURCE, out_dir: Path = BASE) -> dict:
    src = read_xlsx(source)
    validate(src)
    campaigns = src["Campaigns"]
    people = src["People"]
    registrations = src["Registrations"]
    interactions = src.get("Interest and Engagement", [])
    history = list(dedupe(src["Registration History"], "history_id").values())
    marketing = dedupe(src["Daily Marketing"], "activity_id")
    checkins = dedupe(src["Check-ins"], "event_id")

    ext = {r["person_id"] for r in people if r.get("person_type") == "external"}
    ptype = Counter(r.get("person_type", "unknown") for r in people)
    first_touch = {r["person_id"]: r.get("first_campaign_id", "") for r in people}
    first_source = {r["person_id"]: r.get("first_touch_source", "") for r in people}
    reg_person = {r["registration_id"]: r["person_id"] for r in registrations}

    def latest_status(as_of: datetime | None = None):
        latest: dict[str, tuple[datetime, dict]] = {}
        for r in history:
            dt = to_dt(r.get("effective_at"))
            if dt is None or (as_of and dt > as_of):
                continue
            rid = r["registration_id"]
            if rid not in latest or dt > latest[rid][0]:
                latest[rid] = (dt, r)
        return {rid: v[1] for rid, v in latest.items()}

    status_now = latest_status()
    ext_regs = {r["registration_id"]: r for r in registrations if r["person_id"] in ext}
    ext_status = {rid: status_now.get(rid, {}).get("status", "unknown") for rid in ext_regs}

    valid = [r for r in checkins.values() if r.get("result") == "admitted" and r.get("verification") == "verified" and r.get("person_id") in ext]
    attended: dict[str, datetime] = {}
    for r in valid:
        dt = to_dt(r.get("occurred_at")) or datetime.max
        if r["person_id"] not in attended or dt < attended[r["person_id"]]:
            attended[r["person_id"]] = dt
    confirmed_people = {reg_person.get(rid) or ext_regs[rid]["person_id"] for rid, s in ext_status.items() if s == "confirmed"}
    att_set = set(attended)

    # ---- campaign aggregates (first-touch attribution across the whole funnel)
    by_cid_daily: dict[str, list[dict]] = defaultdict(list)
    for r in marketing.values():
        by_cid_daily[r.get("campaign_id", "")].append(r)
    raw_daily = Counter(r.get("campaign_id", "") for r in src["Daily Marketing"])
    eng_by_cid: dict[str, Counter] = defaultdict(Counter)
    for r in interactions:
        if r.get("person_id") in ext:
            eng_by_cid[first_touch.get(r.get("person_id"), "")][r.get("event_type", "other")] += 1

    campaign_rows = []
    for c in campaigns:
        cid = c["campaign_id"]
        ppl = {p for p in ext if first_touch.get(p) == cid}
        regs = [rid for rid, r in ext_regs.items() if r["person_id"] in ppl]
        st = Counter(ext_status[rid] for rid in regs)
        att = att_set & ppl
        daily = by_cid_daily.get(cid, [])
        s = lambda k: round(sum(num(r.get(k)) for r in daily))
        eng = eng_by_cid.get(cid, Counter())
        campaign_rows.append({
            "id": cid, "name": c.get("campaign_name", cid), "channel": c.get("channel", ""),
            "audience": c.get("target_audience", ""), "owner": c.get("owner_name", ""),
            "start": iso(c.get("planned_start_at"))[:10], "end": iso(c.get("planned_end_at"))[:10],
            "identified": len(ppl), "registrations": len(regs),
            "confirmed": st["confirmed"], "cancelled": st["cancelled"], "waitlisted": st["waitlisted"], "interested": st["interested"],
            "attended": len(att), "confirmedAttended": len(att & confirmed_people),
            "spend": s("marketing_spend_inr"), "reach": s("reported_reach"), "impressions": s("impressions"),
            "clicks": s("clicks"), "sessions": s("landing_page_sessions"), "starts": s("registration_starts"),
            "activityRows": len(daily), "activityRawRows": raw_daily.get(cid, 0),
            "engagement": {k: eng.get(k, 0) for k in ("page_visit", "brochure_download", "registration_start", "event_question_submitted", "nurture_email_sent", "nurture_email_opened", "nurture_email_clicked", "opted_out")},
        })

    # ---- targets (dated versions)
    targets = sorted(src["Targets"], key=lambda r: to_dt(r.get("effective_at")) or datetime.min)
    target_versions = [{
        "effective": iso(t.get("effective_at"))[:10], "version": t.get("target_version", ""),
        "identified": round(num(t.get("identified_external_people_goal"))), "registrations": round(num(t.get("registration_goal"))),
        "attended": round(num(t.get("unique_external_visitors_goal"))), "budget": round(num(t.get("marketing_budget_inr"))),
    } for t in targets]
    g = target_versions[-1]

    # ---- weekly pacing (cumulative, end of each Sunday IST; no later outcome leaks into earlier weeks)
    ev = src.get("Event", [{}])[0]
    h_start = to_dt(ev.get("history_start")) or min(filter(None, (to_dt(r.get("activity_date")) for r in marketing.values())))
    h_end = to_dt(ev.get("history_end")) or max(filter(None, (to_dt(r.get("activity_date")) for r in marketing.values())))
    ev_start, ev_end = to_dt(ev.get("event_starts_at")), to_dt(ev.get("event_ends_at"))
    first_seen = {r["person_id"]: to_dt(r.get("first_seen_at")) for r in people}
    reg_at = {rid: to_dt(r.get("registered_at")) for rid, r in ext_regs.items()}
    cuts = []
    d = h_start + timedelta(days=(6 - h_start.weekday()) % 7)
    while d < h_end:
        cuts.append(d)
        d += timedelta(days=7)
    cuts.append(h_end)
    weekly = []
    for cut in cuts:
        eod = cut.replace(hour=23, minute=59, second=59)
        st = latest_status(eod)
        conf_n = sum(1 for rid in ext_regs if st.get(rid, {}).get("status") == "confirmed")
        tv = [t for t in target_versions if t["effective"] <= eod.strftime("%Y-%m-%d")] or target_versions[:1]
        weekly.append({
            "date": cut.strftime("%Y-%m-%d"),
            "identified": sum(1 for p in ext if first_seen.get(p) and first_seen[p] <= eod),
            "registrations": sum(1 for rid in ext_regs if reg_at.get(rid) and reg_at[rid] <= eod),
            "confirmed": conf_n,
            "attended": sum(1 for p, t in attended.items() if t <= eod),
            "spend": round(sum(num(r.get("marketing_spend_inr")) for r in marketing.values() if (to_dt(r.get("activity_date")) or datetime.max) <= eod)),
            "goalAttended": tv[-1]["attended"], "goalRegistrations": tv[-1]["registrations"], "budget": tv[-1]["budget"],
        })

    # ---- calendar months (spend by campaign, new registrations)
    monthly: dict[str, dict] = defaultdict(lambda: {"spend": 0, "registrations": 0, "spendByCampaign": Counter()})
    for r in marketing.values():
        dt = to_dt(r.get("activity_date"))
        if dt:
            mo = monthly[dt.strftime("%Y-%m")]
            mo["spend"] += num(r.get("marketing_spend_inr"))
            mo["spendByCampaign"][r.get("campaign_id", "")] += num(r.get("marketing_spend_inr"))
    for rid, dt in reg_at.items():
        if dt:
            monthly[dt.strftime("%Y-%m")]["registrations"] += 1
    monthly_rows = [{"month": k, "spend": round(v["spend"]), "registrations": v["registrations"],
                     "spendByCampaign": {c: round(x) for c, x in sorted(v["spendByCampaign"].items())}} for k, v in sorted(monthly.items())]

    # ---- check-in diagnostics
    all_ext_chk = [r for r in checkins.values() if r.get("person_id") in ext]
    by_day = defaultdict(set)
    for p, t in attended.items():
        by_day[t.strftime("%Y-%m-%d")].add(p)
    person_days = defaultdict(set)
    for r in valid:
        dt = to_dt(r.get("occurred_at"))
        if dt:
            person_days[r["person_id"]].add(dt.strftime("%Y-%m-%d"))
    checkin = {
        "sourceRows": len(src["Check-ins"]), "uniqueEvents": len(checkins),
        "externalEvents": len(all_ext_chk),
        "result": dict(Counter(r.get("result") for r in all_ext_chk)),
        "verification": dict(Counter(r.get("verification") for r in all_ext_chk)),
        "sourceOfVerified": dict(Counter(r.get("source") for r in valid)),
        "verifiedAdmissionEvents": len(valid),
        "firstEntryByDay": {k: len(v) for k, v in sorted(by_day.items())},
        "attendedBothDays": sum(1 for v in person_days.values() if len(v) >= 2),
    }

    eng_total = Counter()
    for r in interactions:
        if r.get("person_id") in ext:
            eng_total[r.get("event_type", "other")] += 1
    unreg_leads = len(ext - {r["person_id"] for r in ext_regs.values()} - {p for p in ext if first_source.get(p) == "walk_in"})

    known_cids = {c["campaign_id"] for c in campaigns}
    un_ppl = {p for p in ext if first_touch.get(p) not in known_cids}
    un_regs = [rid for rid, r in ext_regs.items() if r["person_id"] in un_ppl]
    un_st = Counter(ext_status[rid] for rid in un_regs)
    unattributed = {
        "identified": len(un_ppl), "registrations": len(un_regs), "confirmed": un_st["confirmed"],
        "cancelled": un_st["cancelled"], "waitlisted": un_st["waitlisted"], "interested": un_st["interested"],
        "attended": len(att_set & un_ppl), "confirmedAttended": len(att_set & un_ppl & confirmed_people),
        "bySource": dict(Counter(first_source.get(p, "") for p in un_ppl)),
    }
    st_counts = Counter(ext_status.values())
    payload = {
        "event": {
            "name": ev.get("event_name", "CampusFest"), "start": iso(ev.get("event_starts_at")), "end": iso(ev.get("event_ends_at")),
            "historyStart": h_start.strftime("%Y-%m-%d"), "historyEnd": h_end.strftime("%Y-%m-%d"),
            "dates": f"{ev_start:%d}–{ev_end:%d %b %Y}" if ev_start and ev_end else "", "timezone": ev.get("timezone", "Asia/Kolkata"),
            "currency": ev.get("currency", "INR"),
        },
        "source": {"file": source.name, "builtAt": datetime.now().strftime("%Y-%m-%d %H:%M")},
        "goals": {k: g[k] for k in ("identified", "registrations", "attended", "budget")} | {"version": g["version"], "effective": g["effective"]},
        "targetVersions": target_versions,
        "metrics": {
            "identified": len(ext), "registrations": len(ext_regs),
            "confirmed": st_counts["confirmed"], "cancelled": st_counts["cancelled"], "waitlisted": st_counts["waitlisted"], "interested": st_counts["interested"],
            "attended": len(att_set), "confirmedAttended": len(confirmed_people & att_set),
            "walkInAttendees": len(att_set - confirmed_people), "confirmedNoShow": len(confirmed_people - att_set),
            "unregisteredLeads": unreg_leads,
            "marketingSpend": sum(c["spend"] for c in campaign_rows),
            "reach": sum(c["reach"] for c in campaign_rows), "impressions": sum(c["impressions"] for c in campaign_rows),
            "clicks": sum(c["clicks"] for c in campaign_rows), "sessions": sum(c["sessions"] for c in campaign_rows),
            "registrationStarts": sum(c["starts"] for c in campaign_rows),
            "peopleByType": dict(ptype), "sourceRegistrationRecords": len(registrations),
            "nonExternalRegistrationsExcluded": len(registrations) - len(ext_regs),
            "dailyMarketingSourceRows": len(src["Daily Marketing"]), "uniqueMarketingActivityIds": len(marketing),
            "historySourceRows": len(src["Registration History"]), "uniqueHistoryIds": len(history),
            "negativeSpendRows": sum(1 for r in marketing.values() if num(r.get("marketing_spend_inr")) < 0),
        },
        "engagement": dict(eng_total),
        "checkin": checkin,
        "weekly": weekly,
        "monthly": monthly_rows,
        "campaigns": campaign_rows,
        "unattributed": unattributed,
    }
    (out_dir / "data.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    build_sqlite(src, out_dir / "dataset.db")
    return payload


SQL_TABLES = {
    "Event": "event", "Targets": "targets", "Campaigns": "campaigns", "Daily Marketing": "daily_marketing_raw",
    "People": "people", "Interest and Engagement": "interactions", "Registrations": "registrations",
    "Registration History": "registration_history_raw", "Check-ins": "checkins_raw",
}
DATE_COLS = {"effective_at", "created_at", "planned_start_at", "planned_end_at", "activity_date", "first_seen_at",
             "occurred_at", "registered_at", "history_start", "history_end", "event_starts_at", "event_ends_at"}
DAY_COLS = {"activity_date", "history_start", "history_end"}
NUM_COLS = {"impressions", "clicks", "reported_reach", "landing_page_sessions", "registration_starts", "marketing_spend_inr",
            "identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr"}


def build_sqlite(src: dict, path: Path) -> None:
    tmp = path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    for sheet, table in SQL_TABLES.items():
        rows = src.get(sheet, [])
        if not rows:
            continue
        cols = list(dict.fromkeys(k for r in rows for k in r))
        coldefs = ", ".join(c + (" REAL" if c in NUM_COLS else " TEXT") for c in cols)
        con.execute(f"CREATE TABLE {table} ({coldefs})")
        def conv(c, v):
            if v is None:
                return None
            if c in DATE_COLS:
                return (iso(v)[:10] if c in DAY_COLS else iso(v)) or v
            if c in NUM_COLS:
                return num(v)
            return v
        con.executemany(f'INSERT INTO {table} VALUES ({",".join("?" * len(cols))})', [[conv(c, r.get(c)) for c in cols] for r in rows])
    con.executescript("""
    CREATE VIEW daily_marketing AS SELECT * FROM daily_marketing_raw GROUP BY activity_id;
    CREATE VIEW registration_history AS SELECT * FROM registration_history_raw GROUP BY history_id;
    CREATE VIEW checkins AS SELECT * FROM checkins_raw GROUP BY event_id;
    CREATE VIEW latest_registration_status AS
      SELECT h.registration_id, h.person_id, h.campaign_id, h.status, h.effective_at
      FROM registration_history h
      WHERE h.effective_at = (SELECT MAX(effective_at) FROM registration_history x WHERE x.registration_id = h.registration_id);
    CREATE VIEW verified_attendees AS
      SELECT c.person_id, p.first_campaign_id, p.first_touch_source, MIN(c.occurred_at) AS first_checkin_at,
             COUNT(DISTINCT substr(c.occurred_at,1,10)) AS days_attended
      FROM checkins c JOIN people p ON p.person_id = c.person_id
      WHERE c.result='admitted' AND c.verification='verified' AND p.person_type='external'
      GROUP BY c.person_id;
    """)
    con.commit()
    con.close()
    tmp.replace(path)


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SOURCE
    p = build(source)
    m = p["metrics"]
    print(f"Built data.json + dataset.db from {source.name}: {len(p['campaigns'])} campaigns, {m['identified']} identified, "
          f"{m['registrations']} registrations, {m['confirmed']} confirmed, {m['attended']} verified attendees, INR {m['marketingSpend']:,} spend")


if __name__ == "__main__":
    main()
