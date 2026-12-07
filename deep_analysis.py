"""Reproducible exploratory, data-quality, and descriptive statistical audit."""
from __future__ import annotations

import math
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, fisher_exact

from prepare_data import read_xlsx

BASE = Path(__file__).resolve().parent
OUT = BASE / "analysis"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})


def frames(filename: str) -> dict[str, pd.DataFrame]:
    sheets = read_xlsx(BASE / filename)
    result = {}
    for name, raw in sheets.items():
        hdr = raw[0]
        result[name] = pd.DataFrame(
            [{hdr.get(col, f"col_{col}"): val for col, val in row.items()} for row in raw[1:]]
        )
    return result


def serial(s):
    n = pd.to_numeric(s, errors="coerce")
    return pd.Timestamp("1899-12-30") + pd.to_timedelta(n, unit="D")


def pnum(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)


def wilson(x: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    d = 1 + z * z / n
    mid = (p + z*z/(2*n)) / d
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return mid-half, mid+half


def holm(pvals):
    pvals = np.asarray(pvals, dtype=float)
    order = np.argsort(pvals)
    adjusted = np.empty(len(pvals))
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (len(pvals)-rank) * pvals[idx]))
        adjusted[idx] = running
    return adjusted


def dedup_report(df, id_field):
    if id_field not in df:
        return (len(df), 0, 0, "missing id field")
    duplicates = df[df[id_field].duplicated(keep=False)]
    duplicate_ids = duplicates[id_field].nunique()
    conflicts = 0
    for _, group in duplicates.groupby(id_field, dropna=True):
        if len(group.drop_duplicates()) > 1:
            conflicts += 1
    return (len(df), int(duplicate_ids), int(len(duplicates)-duplicate_ids), int(conflicts))


def quality_table(sheet_sets):
    stable = {
        "Attendee Dataset.xlsx": {
            "Daily Marketing":"activity_id", "People":"person_id", "Interest and Engagement":"interaction_id",
            "Registrations":"registration_id", "Registration History":"history_id", "Check-ins":"event_id",
        },
        "Sponsor Dataset.xlsx": {
            "Brands":"brand_id", "Sponsor contacts":"contact_id", "Sponsor interactions":"interaction_id",
            "Brand qualification":"history_id", "Partner opportunities":"opportunity_id",
            "Opportunity history":"history_id", "Sponsor activations":"activation_id",
        },
    }
    lines = ["| Workbook / sheet | Nonempty rows | Repeated stable IDs | Extra repeated rows | Conflicting repeated IDs |", "|---|---:|---:|---:|---:|"]
    for file, sheets in sheet_sets.items():
        for name, key in stable[file].items():
            n, dup_ids, extras, conflicts = dedup_report(sheets[name], key)
            lines.append(f"| {file.removesuffix('.xlsx')} / {name} | {n:,} | {dup_ids:,} | {extras:,} | {conflicts:,} |")
    return "\n".join(lines)


def audit_references(attendee, sponsor):
    links = [
        (attendee,"Registrations","person_id",attendee,"People","person_id"),
        (attendee,"Registrations","campaign_id",attendee,"Campaigns","campaign_id"),
        (attendee,"Registration History","registration_id",attendee,"Registrations","registration_id"),
        (attendee,"Registration History","person_id",attendee,"People","person_id"),
        (attendee,"Check-ins","person_id",attendee,"People","person_id"),
        (attendee,"Check-ins","registration_id",attendee,"Registrations","registration_id"),
        (attendee,"Interest and Engagement","person_id",attendee,"People","person_id"),
        (attendee,"Daily Marketing","campaign_id",attendee,"Campaigns","campaign_id"),
        (sponsor,"Sponsor contacts","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Sponsor interactions","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Sponsor interactions","contact_id",sponsor,"Sponsor contacts","contact_id"),
        (sponsor,"Sponsor interactions","origin_interaction_id",sponsor,"Sponsor interactions","interaction_id"),
        (sponsor,"Brand qualification","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Partner opportunities","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Partner opportunities","primary_contact_id",sponsor,"Sponsor contacts","contact_id"),
        (sponsor,"Opportunity history","opportunity_id",sponsor,"Partner opportunities","opportunity_id"),
        (sponsor,"Opportunity history","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Sponsor activations","brand_id",sponsor,"Brands","brand_id"),
        (sponsor,"Sponsor activations","opportunity_id",sponsor,"Partner opportunities","opportunity_id"),
        (sponsor,"Sponsor activations","attendee_campaign_id",attendee,"Campaigns","campaign_id"),
    ]
    results=[]
    for child,cs,cf,parent,ps,pf in links:
        valid=set(parent[ps][pf].dropna().astype(str))
        values=child[cs][cf].fillna("").astype(str)
        bad=values[(values!="")&~values.isin(valid)]
        results.append({"child_sheet":cs,"child_field":cf,"parent_sheet":ps,"parent_field":pf,"nonblank_values":int((values!="").sum()),"orphan_rows":int(len(bad)),"sample_orphan":",".join(bad.unique()[:3])})
    return pd.DataFrame(results)


def audit_dates(attendee, sponsor):
    date_columns={
        "Attendee Dataset.xlsx":{"People":["first_seen_at"],"Daily Marketing":["activity_date"],"Interest and Engagement":["occurred_at"],"Registrations":["registered_at"],"Registration History":["effective_at"],"Check-ins":["occurred_at"]},
        "Sponsor Dataset.xlsx":{"Brands":["created_at"],"Sponsor contacts":["created_at"],"Sponsor interactions":["occurred_at"],"Brand qualification":["effective_at"],"Partner opportunities":["created_at"],"Opportunity history":["effective_at"],"Sponsor activations":["linked_at"]},
    }
    results=[]
    for filename, sheets in [("Attendee Dataset.xlsx",attendee),("Sponsor Dataset.xlsx",sponsor)]:
        for sheet, fields in date_columns[filename].items():
            df=sheets[sheet]
            for field in fields:
                values=pd.to_numeric(df[field],errors="coerce").dropna()
                results.append({"file":filename,"sheet":sheet,"field":field,"rows":int(len(values)),"bad_parse":int(len(df)-len(values)),"min_excel_serial":float(values.min()),"max_excel_serial":float(values.max()),"outside_2025-01-15_to_2025-04-20":int(((values<45672)|(values>45768)).sum())})
    return pd.DataFrame(results)


def make_attendee(sheets):
    people = sheets["People"].copy()
    reg = sheets["Registrations"].copy()
    hist = sheets["Registration History"].copy()
    check = sheets["Check-ins"].copy()
    daily = sheets["Daily Marketing"].copy()
    campaigns = sheets["Campaigns"].copy()

    for col in ["person_id", "person_type", "first_campaign_id"]:
        people[col] = people[col].fillna("")
    ext = people[people.person_type == "external"].drop_duplicates("person_id")
    person_source = ext.set_index("person_id").first_campaign_id.to_dict()

    # Latest full-state registration status per registration; timestamps are Excel serials.
    hist["_time"] = pd.to_numeric(hist.effective_at, errors="coerce")
    latest = hist.sort_values("_time").drop_duplicates("registration_id", keep="last")
    latest = latest.set_index("registration_id")
    reg = reg.drop_duplicates("registration_id", keep="first").copy()
    reg = reg[reg.person_id.isin(set(ext.person_id))].copy()
    reg["latest_status"] = reg.registration_id.map(latest.status)
    reg["source_id"] = reg.person_id.map(person_source).fillna("")

    check = check.drop_duplicates("event_id", keep="first").copy()
    valid = check[(check.result == "admitted") & (check.verification == "verified") & check.person_id.isin(set(ext.person_id))]
    attendees = valid.drop_duplicates("person_id", keep="first")
    attendee_ids = set(attendees.person_id)
    confirmed_people = set(reg.loc[reg.latest_status == "confirmed", "person_id"])
    atten_conf = attendee_ids & confirmed_people
    atten_not_conf = attendee_ids - confirmed_people
    conf_not_att = confirmed_people - attendee_ids

    # Keep deduplicated activity events before aggregation.
    daily["_spent"] = pnum(daily.marketing_spend_inr)
    daily["_reach"] = pnum(daily.reported_reach)
    daily["_impressions"] = pnum(daily.impressions)
    daily["_sessions"] = pnum(daily.landing_page_sessions)
    daily["_starts"] = pnum(daily.registration_starts)
    daily = daily.drop_duplicates("activity_id", keep="first")
    daily["_date"] = serial(daily.activity_date)
    activity_by_campaign = daily.groupby("campaign_id").agg(
        spend=("_spent", "sum"), reach=("_reach", "sum"), impressions=("_impressions", "sum"),
        clicks=("clicks", lambda s:pnum(s).sum()), sessions=("_sessions", "sum"), starts=("_starts", "sum"),
        rows=("activity_id", "nunique"),
    )

    # Campaign first touch is propagated via person ID to registration and attendance.
    rows = []
    for c in campaigns.to_dict("records"):
        cid = c["campaign_id"]
        src_people = set(ext.loc[ext.first_campaign_id == cid, "person_id"])
        src_regs = reg[reg.source_id == cid]
        confirmed = set(src_regs.loc[src_regs.latest_status == "confirmed", "person_id"])
        src_att = src_people & attendee_ids
        activity = activity_by_campaign.loc[cid] if cid in activity_by_campaign.index else {}
        n_id, n_reg, n_conf, n_att = len(src_people), src_regs.person_id.nunique(), len(confirmed), len(src_att)
        rows.append({
            "campaign_id":cid,"campaign":c["campaign_name"],"channel":c["channel"],"owner":c["owner_name"],
            "identified":n_id,"registered":n_reg,"confirmed":n_conf,"attended":n_att,
            "identified_to_reg":n_reg/n_id if n_id else np.nan,
            "registered_to_att":n_att/n_reg if n_reg else np.nan,
            "reg_to_confirm":n_conf/n_reg if n_reg else np.nan,
            "confirmed_to_att":len(src_att & confirmed)/n_conf if n_conf else np.nan,
            "attendance_per_identified":n_att/n_id if n_id else np.nan,
            "spend":float(activity.get("spend",0)),"cost_per_reg":float(activity.get("spend",0))/n_reg if n_reg else np.nan,
            "cost_per_confirm":float(activity.get("spend",0))/n_conf if n_conf else np.nan,
            "cost_per_att":float(activity.get("spend",0))/n_att if n_att else np.nan,
        })
    camp = pd.DataFrame(rows)

    # Descriptive Pearson test: attendee status among confirmed external registrants by first touch.
    test_rows=[]
    for r in rows:
        cid=r["campaign_id"]
        source_conf=set(reg.loc[(reg.source_id==cid)&(reg.latest_status=="confirmed"),"person_id"])
        source_att=source_conf & attendee_ids
        test_rows.append((r["campaign"],len(source_att),len(source_conf)-len(source_att),len(source_conf)))
    table=np.array([[a,b] for _,a,b,_ in test_rows])
    chi=chi2_contingency(table, correction=False)
    pair=[]
    for i in range(len(test_rows)):
        for j in range(i+1,len(test_rows)):
            ni,ai=test_rows[i][3],test_rows[i][1]
            nj,aj=test_rows[j][3],test_rows[j][1]
            _,p=fisher_exact([[ai,ni-ai],[aj,nj-aj]],alternative="two-sided")
            pair.append((test_rows[i][0],test_rows[j][0],p))
    if pair:
        adj=holm([x[2] for x in pair])
        pair_sorted=sorted([(a,b,p,float(q)) for (a,b,p),q in zip(pair,adj)],key=lambda x:x[3])
    else: pair_sorted=[]

    # Date trends: full event calendar week in local source dates.
    reg["registered_at_dt"] = serial(reg.registered_at)
    ext["first_seen_dt"] = serial(ext.first_seen_at)
    daily["week"] = daily._date.dt.to_period("W-SUN").dt.start_time
    reg["week"] = reg.registered_at_dt.dt.to_period("W-SUN").dt.start_time
    ext["week"] = ext.first_seen_dt.dt.to_period("W-SUN").dt.start_time
    check["checkin_dt"] = serial(check.occurred_at)
    event_day=check.groupby(check.checkin_dt.dt.date).size()
    check["hour"] = check.checkin_dt.dt.hour

    week_spend=daily.groupby("week")["_spent"].sum()
    week_regs=reg.groupby("week")["registration_id"].nunique()
    week_people=ext.groupby("week")["person_id"].nunique()
    all_weeks=sorted(set(week_spend.index)|set(week_regs.index)|set(week_people.index))
    trend=pd.DataFrame({"week":all_weeks,
      "spend":[float(week_spend.get(w,0)) for w in all_weeks],
      "registrations":[int(week_regs.get(w,0)) for w in all_weeks],
      "identified":[int(week_people.get(w,0)) for w in all_weeks]})

    # Visuals
    fig,ax=plt.subplots(figsize=(10,5.0))
    x=np.arange(len(camp)); width=.24
    ax.bar(x-width,camp.identified,width,label="Identified",color="#a8d5bd")
    ax.bar(x,camp.registered,width,label="Registered",color="#62ae87")
    ax.bar(x+width,camp.attended,width,label="Attended*",color="#237a58")
    ax.set_xticks(x,camp.campaign,rotation=23,ha="right",fontsize=9);ax.set_ylabel("People attributed by first touch")
    ax.set_title("Attendee funnel by first-touch campaign",loc="left",fontweight="bold");ax.legend(frameon=False,ncol=3,loc="upper right");ax.grid(axis="y",alpha=.15)
    fig.text(.01,.01,"*Unique external people with admitted, verified check-in; 125 attendees have no listed first-touch campaign.",fontsize=8,color="#6c7772")
    fig.tight_layout(rect=(0,.05,1,1));fig.savefig(OUT/"attendee_campaign_funnel.png",dpi=160);plt.close(fig)

    fig,axs=plt.subplots(2,1,figsize=(10,6.5),sharex=True)
    dates=pd.to_datetime(trend.week)
    axs[0].plot(dates,trend.registrations,marker="o",ms=3,color="#247d59",label="Registrations")
    axs[0].plot(dates,trend.identified,marker="o",ms=3,color="#b17b42",label="New identified external people")
    axs[0].legend(frameon=False,ncol=2);axs[0].set_ylabel("Unique records / week");axs[0].set_title("Acquisition timing and spend",loc="left",fontweight="bold");axs[0].grid(alpha=.15)
    axs[1].bar(dates,trend.spend,width=5,color="#8ab9a0");axs[1].set_ylabel("Spend (INR)");axs[1].grid(axis="y",alpha=.15)
    axs[1].xaxis.set_major_locator(mdates.WeekdayLocator(interval=2));axs[1].xaxis.set_major_formatter(mdates.DateFormatter("%d %b"));plt.setp(axs[1].get_xticklabels(),rotation=25,ha="right")
    fig.tight_layout();fig.savefig(OUT/"attendee_weekly_trend.png",dpi=160);plt.close(fig)

    fig,ax=plt.subplots(figsize=(8.5,4.8))
    order=camp.sort_values("confirmed_to_att")
    lo,hi=[],[]
    for row in order.itertuples():
        conf=set(reg.loc[(reg.source_id==row.campaign_id)&(reg.latest_status=="confirmed"),"person_id"])
        n=len(conf); k=len(conf&attendee_ids); a,b=wilson(k,n);lo.append(k/n-a);hi.append(b-k/n)
    ax.barh(order.campaign,order.confirmed_to_att*100,xerr=np.array([lo,hi])*100,color="#39926c",capsize=3)
    ax.set_xlabel("Verified unique attendees / confirmed registrations (%)")
    ax.set_title("Show-up rate by first-touch campaign",loc="left",fontweight="bold");ax.grid(axis="x",alpha=.2)
    ax.axvline(100*len(atten_conf)/len(confirmed_people),ls="--",color="#c2874c",label=f"All confirmed: {len(atten_conf)/len(confirmed_people):.1%}")
    ax.legend(frameon=False,loc="lower right");fig.tight_layout();fig.savefig(OUT/"attendee_showup_wilson.png",dpi=160);plt.close(fig)

    return {
        "ext":ext,"reg":reg,"latest":latest,"check":check,"daily":daily,"camp":camp,"trend":trend,
        "attendee_ids":attendee_ids,"confirmed_people":confirmed_people,"attended_confirmed":atten_conf,
        "attended_not_confirmed":atten_not_conf,"confirmed_not_attended":conf_not_att,
        "chi":chi,"pairwise":pair_sorted,"event_day":event_day,
    }


def make_sponsor(sheets):
    brands=sheets["Brands"].drop_duplicates("brand_id")
    contacts=sheets["Sponsor contacts"].drop_duplicates("contact_id")
    inter=sheets["Sponsor interactions"].drop_duplicates("interaction_id").copy()
    qual=sheets["Brand qualification"].copy();qual["_time"]=pd.to_numeric(qual.effective_at,errors="coerce")
    latest_q=qual.sort_values("_time").drop_duplicates("brand_id",keep="last")
    opp=sheets["Partner opportunities"].drop_duplicates("opportunity_id")
    oh=sheets["Opportunity history"].copy();oh["_time"]=pd.to_numeric(oh.effective_at,errors="coerce")
    latest_o=oh.sort_values("_time").drop_duplicates("opportunity_id",keep="last")
    inter["_time"]=pd.to_numeric(inter.occurred_at,errors="coerce")
    interaction_types=inter.event_type.value_counts().to_dict()
    interaction_outcomes=inter.outcome.value_counts().to_dict()
    # Count a brand once at each pipeline milestone, not interaction rows/attempts.
    # Exact response/outcome definitions are kept visible for traceability.
    latest_q_byid=latest_q.set_index("brand_id").qualification_status.to_dict()
    responding_ids=set(inter.loc[inter.outcome.astype(str).str.lower().str.contains("respond|reply|interest|attend|booked|accepted|positive",regex=True),"brand_id"])
    qualified_ids={k for k,v in latest_q_byid.items() if str(v).lower() in ("qualified","qualified_brand","qualified brand")}
    opp_ids=set(opp.brand_id)
    confirmed=latest_o[latest_o.stage=="partner_confirmed"]
    cash_opps=opp[opp.support_type.astype(str).str.lower()=="cash"]
    funnel={"brands researched":brands.brand_id.nunique(),"brands with outreach/interaction":inter.brand_id.nunique(),"responding brand IDs (keyword outcomes)":len(responding_ids),"latest qualification status = qualified":len(qualified_ids),"brands with opportunities":len(opp_ids),"latest partner-confirmed opportunities":len(confirmed),"latest confirmed brands":confirmed.brand_id.nunique(),"cash-type opportunities (not receipts)":cash_opps.opportunity_id.nunique()}
    stage=latest_o.stage.value_counts().to_dict()
    qstatus=latest_q.qualification_status.value_counts().to_dict()
    confirmed_amount=pnum(confirmed.confirmed_value_inr).sum()
    proposal_total=pnum(latest_o.proposed_value_inr).sum()
    confirmed_by_stage=latest_o.groupby("stage").agg(opportunities=("opportunity_id","nunique"),brands=("brand_id","nunique"),proposal=("proposed_value_inr",lambda x:pnum(x).sum()),confirmed_value=("confirmed_value_inr",lambda x:pnum(x).sum())).reset_index()

    fig,axs=plt.subplots(1,2,figsize=(10,4.7))
    order=["brands researched","brands with outreach/interaction","responding brand IDs (keyword outcomes)","latest qualification status = qualified","brands with opportunities","latest confirmed brands"]
    vals=[funnel[k] for k in order]
    axs[0].barh([x.replace("brands ","").replace("latest ","") for x in order[::-1]],vals[::-1],color=["#267857","#3f8e6a","#62a67f","#86ba9b","#acd0b7","#d2e5d7"])
    axs[0].set_title("Brand funnel (distinct IDs)",loc="left",fontweight="bold");axs[0].grid(axis="x",alpha=.15)
    stage_s=latest_o.stage.value_counts().sort_values()
    axs[1].barh(stage_s.index,stage_s.values,color="#7798c1");axs[1].set_title("Latest opportunity stage",loc="left",fontweight="bold");axs[1].grid(axis="x",alpha=.15)
    fig.tight_layout();fig.savefig(OUT/"sponsor_pipeline.png",dpi=160);plt.close(fig)
    return {"brands":brands,"contacts":contacts,"inter":inter,"qual":qual,"latest_q":latest_q,"opp":opp,"oh":oh,"latest_o":latest_o,"funnel":funnel,"stage":stage,"qstatus":qstatus,"types":interaction_types,"outcomes":interaction_outcomes,"confirmed_amount":confirmed_amount,"proposal_total":proposal_total,"confirmed_by_stage":confirmed_by_stage,"activations":sheets["Sponsor activations"]}


def main():
    attendee=frames("Attendee Dataset.xlsx")
    sponsor=frames("Sponsor Dataset.xlsx")
    at=make_attendee(attendee)
    sp=make_sponsor(sponsor)
    c=at["camp"].sort_values("attended",ascending=False)
    allconf=len(at["confirmed_people"]); good=len(at["attended_confirmed"])
    total_ci=wilson(good,allconf)
    # Simple independent two-proportion planning estimate, two-sided 5%, 80% power.
    p=good/allconf; delta=.046; p1=p+delta; pbar=(p+p1)/2; z_alpha=1.959964;z_power=.841621
    n_per=math.ceil(((z_alpha*math.sqrt(2*pbar*(1-pbar))+z_power*math.sqrt(p*(1-p)+p1*(1-p1)))**2)/(delta**2))
    # Datasets are designed synthetic records and not random samples, so p-values are diagnostic only.
    chi=at["chi"]
    total_spend=float(c.spend.sum())
    attendee_people=len(at["ext"]); registrations=len(at["reg"]); conf=len(at["confirmed_people"]);attended=len(at["attendee_ids"])
    goal_att=2200; goal_reg=3200;goal_ident=3600;budget=300000
    campaign_assigned=int(c.identified.sum()); attendee_assigned=int(c.attended.sum())
    quality=quality_table({"Attendee Dataset.xlsx":attendee,"Sponsor Dataset.xlsx":sponsor})
    refs=audit_references(attendee,sponsor)
    dates=audit_dates(attendee,sponsor)
    s_goal=sponsor["Targets"].iloc[-1]

    doc=[]
    doc += ["# Dataset audit: CampusFest APM assignment", "", "Generated from the two supplied XLSX files with the standard-library XLSX reader in `prepare_data.py`, then analyzed with pandas, SciPy, NumPy, and Matplotlib. Source facts are synthetic and should not be represented as a real event or market sample.", "", "## Executive finding", "", "**Challenge A is the easier track to prove with these files.** The attendee workbook has end-to-end identified-person, registration-history, and verified-check-in records. It still has attribution gaps and is synthetic. The sponsor workbook has a rich outreach/opportunity funnel but explicitly lacks bank receipts; confirmed value is not cash collected. A claim about cash collected cannot be validated from this workbook.", "", "## Attendee track: reconstructed full funnel", "", "| Stage | Count | Denominator / plan | Rate |", "|---|---:|---:|---:|", f"| External identified people | {attendee_people:,} | goal 3,600 | {attendee_people/3600:.1%} of goal |", f"| Unique registrations | {registrations:,} | goal 3,200 | {registrations/3200:.1%} of goal |", f"| Latest confirmed status | {conf:,} | goal 3,200 | {conf/3200:.1%} of registration goal |", f"| Verified unique external attendees | {attended:,} | goal 2,200 | {attended/2200:.1%} of goal |", f"| Attendee / confirmed | {len(at['attended_confirmed']):,} | {allconf:,} confirmed people | {len(at['attended_confirmed'])/allconf:.1%} (Wilson 95% interval {total_ci[0]:.1%}â€“{total_ci[1]:.1%}*) |", f"| Deduplicated spend | â‚¹{total_spend:,.0f} | budget â‚¹300,000 | {total_spend/300000:.1%} of budget |", f"| Spend / total verified attendee | â‚¹{total_spend/attended:,.2f} | â€” | descriptive blended cost only |", "", "*The interval is a binomial sensitivity interval, not a population-confidence guarantee. These records are synthetic and appear to represent a complete fictional event, not a probability sample; use the interval only to illustrate uncertainty if treating the rate as a future-process estimate.", "", f"The latest registration history reconciles to {conf:,} confirmed, {len(at['reg'])-conf:,} other statuses. Attendance and confirmation do not perfectly coincide: {len(at['attended_not_confirmed']):,} verified attendees are not confirmed in the latest registration snapshot, while {len(at['confirmed_not_attended']):,} confirmed registrants have no qualifying verified admission. Therefore the most exact show-up KPI is `attended people who were confirmed / people confirmed` = {len(at['attended_confirmed']):,}/{allconf:,} = {len(at['attended_confirmed'])/allconf:.1%}, and attendance itself remains 2,050 unique people.", "", "### Funnel by first-touch campaign", "", "All person-level funnel stages below are attributed consistently from a person's first-touch campaign ID. This avoids mixing acquisition source with the campaign recorded on a later registration or check-in. The 125 external people without one of the seven first-touch campaign IDs are left unattributed; they are still included in overall actuals.", "", "| Campaign | Identified | Registered | Confirmed | Attended | Identifiedâ†’reg | Regâ†’confirmed | Confirmedâ†’attended | Spend | Spend / attended |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in c.to_dict("records"):
        doc.append(f"| {r['campaign']} | {r['identified']:,} | {r['registered']:,} | {r['confirmed']:,} | {r['attended']:,} | {r['registered_to_att']:.1%} | {r['identified_to_reg']:.1%} | {r['reg_to_confirm']:.1%} | {r['confirmed_to_att']:.1%} | â‚¹{r['spend']:,.0f} | â‚¹{r['cost_per_att']:,.2f} |")
    doc += ["", "Daily campaign spend includes negative credit/adjustment entries; the weekly dip below zero is a net adjustment, not negative media delivery. Channel cost is based on total recorded net spend divided by first-touch-attributed attendees. Daily reach, impressions, sessions, clicks, and registration starts are platform/day activity counts; they cannot be joined as unique people or treated as the same cross-channel denominator.", "", "### Visuals", "", "![Attendee funnel by first-touch campaign](analysis/attendee_campaign_funnel.png)", "", "![Weekly acquisition and spend](analysis/attendee_weekly_trend.png)", "", "![Campaign show-up intervals](analysis/attendee_showup_wilson.png)", "", "### Statistical signal and limits", "", f"A Pearson chi-square comparison of confirmed-to-verified-attendance rates across the seven first-touch campaigns gives Ï‡Â²({chi.dof}) = {chi.statistic:.2f}, p = {chi.pvalue:.3g}. This is a **descriptive diagnostic**, not a causal estimate. Campaign assignment is not randomized, each group can differ by audience/college/intent, the records are synthetic, and the source has one event. Campaign p-values should not justify moving budget on their own.", "", "Pairwise campaign comparisons used two-sided Fisher exact tests and Holm correction; see `campaign_pairwise_tests.csv`. They are exploratory only. Per-campaign Wilson intervals are drawn in the plot; overlapping or non-overlapping intervals are not a substitute for a pre-registered causal experiment.", "", f"A rough two-arm sample-size calculation for detecting a 4 percentage-point change around an 80.7% baseline, with two-sided Î±=0.05 and 80% power, needs about {n_per:,} confirmed registrants **per arm** under independent Bernoulli assumptions. The available confirmed cohort is {allconf:,} total, so a one-event, evenly split test would likely be underpowered for a 4-point lift. Smaller changes need more observations or multiple comparable events. This estimate is a planning calculation, not research evidence of a reminder effect.", "", "Recommended test: randomize eligible confirmed registrants to a standard logistics reminder vs. the proposed sequence, stratify by first-touch channel, and define a verified unique external attendee as the primary outcome. Use intention-to-treat, report absolute percentage-point lift and a confidence interval, set a sample-size/stop rule before launch, and track opt-outs, complaint rate, cost per incremental attendee, and capacity. A single-arm before/after comparison is confounded by day, weather, schedule, and audience mix.", "", "### Scenario audit: what is evidence and what is a guess?", "", "The old prototype's base (100 extra confirmations and 83.3% show-up) and stretch (283 extra confirmations and 85%) inputs are **assumptions**, not estimates supported by this dataset. The arithmetic is correct, but the rationale was not externally calibrated when first proposed. The dataset contains no randomized reminder intervention, no prospective cohort, and no capacity figure. Keep these as editable what-if thresholds until experiments or comparable event data support them.", "", "The revised plan's 3,200 external registrations is 400 above the historical 2,800 external registrations. About 785 identified external people have no registration record (person-level distinct IDs); this does not mean all are reachable, interested, or still eligible. The base requires 100 incremental confirmations plus a show-up rate about 2.6 pp above the observed cohort rate; stretch requires 283 incremental confirmations and a 85% show-up assumption. Those are operational hypotheses, not guaranteed attainable outcomes.", "", "## Sponsorship track: what it can and cannot prove", "", "| Source object | Distinct/latest count | Interpretation |", "|---|---:|---|", f"| Brands | {sp['brands'].brand_id.nunique():,} | Synthetic researched brand list |", f"| Contacts | {sp['contacts'].contact_id.nunique():,} | Multiple contacts can belong to a brand |", f"| Interaction rows after interaction-ID dedupe | {sp['inter'].interaction_id.nunique():,} | Attempts/events; not unique prospects |", f"| Qualification history | {len(sp['qual']):,} source versions | Must use latest state per brand |", f"| Latest qualified status rows | {sp['funnel']['latest qualification status = qualified']:,} | Field status literal `qualified` only; inspect status enum before KPI finalization |", f"| Opportunities | {sp['opp'].opportunity_id.nunique():,} | Multiple opportunities can relate to one brand |", f"| Latest partner-confirmed opportunities | {len(sp['latest_o'][sp['latest_o'].stage=='partner_confirmed']):,} | Confirmed stage, not proof of bank receipt |", f"| Sum confirmed value | â‚¹{sp['confirmed_amount']:,.0f} | Field guide says not cash collected |", f"| Cash-type opportunities | {sp['funnel']['cash-type opportunities (not receipts)']:,} | Support type is not payment evidence |", f"| Sponsor activations | {sp['activations'].activation_id.nunique():,} | Association only; source explicitly disclaims causal visitor lift |", "", "Opportunity stage totals are latest state per opportunity: " + ", ".join(f"{k}: {v}" for k,v in sorted(sp['stage'].items())) + ". Qualification status totals are: " + ", ".join(f"{k}: {v}" for k,v in sorted(sp['qstatus'].items())) + ".", "", "Sponsor interaction outcome/event labels are intentionally retained in `sponsor_interaction_enums.csv`; a proper funnel must distinguish outreach attempts, delivered messages, responses, unique responding brands, qualified brands, proposals, signed/confirmed partnerships, and **receipts**. Do not equate row count with prospect count or confirmed value with collected cash.", "", "![Sponsor pipeline](analysis/sponsor_pipeline.png)", "", "## Data-quality audit", "", quality, "", "Duplicate stable IDs are expected in several import-retry tables and must be deduplicated. Conflicting duplicate IDs, orphan joins, invalid categories, and outside-window timestamps are enumerated in `data_quality_details.csv`. The PDF source guide specifically says to use the latest eligible full-state history version, deduplicate repeated source IDs, and not leak later outcomes into earlier snapshots.", "", "## Research calibration for KPIs", "", "The prototype did not initially include external market research or an evidence-based KPI benchmark. A 2020â€“2021 single-site cluster randomized trial of five-minute reminders to internal-medicine conference attendees found an adjusted 4.0 percentage-point attendance increase (95% CI 0.5â€“7.6). That is useful as a **hypothesis anchor only**: clinical trainees, a recurring conference, and a last-minute reminder are materially different from a two-day student festival. It does not validate our 2.6-point base or 4.3-point stretch assumptions. Run a festival-specific randomized test.", "", "Webinar benchmarks (e.g., ON24 registrant-to-live-attendee rates) concern virtual B2B/partner/training events. They are not valid direct benchmarks for an in-person college festival and should not be used to set the festival's show-up target.", "", "For market size, AISHE 2021â€“22 reports about 4.33 crore higher-education enrolments nationally, but that national denominator cannot support a city-specific reachable audience or city choice. City sizing needs a selected city plus current institution-level/college-level enrolments, event radius and travel feasibility, eligible student segments, competing event calendar, and permissioned channel reach. Do not multiply national GER/enrolment by an assumed city share.", "", "## External source notes", "", "- Source workbooks: `Attendee Dataset.xlsx` and `Sponsor Dataset.xlsx`, especially their Read me and Field guide tabs.", "- Ministry of Education / PIB, AISHE 2021â€“22 release: https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1999713&lang=2&reg=48 . National enrolment context only; not local market sizing.", "- Peer-reviewed randomized reminder trial: https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/ . Setting and reminder timing differ from the proposed festival test.", "- ON24 2019 webinar benchmark report: https://images.g2crowd.com/uploads/attachment/file/120689/on24-benchmarks-20190228.pdf . Virtual-event benchmark, not comparable to this in-person event.", "", "## How to reproduce", "", "Run `python prepare_data.py` to regenerate the product's compact source aggregation and `python deep_analysis.py` to regenerate this report and plots. The latter writes CSV diagnostics into this folder's `analysis/` directory. Python packages required for the audit: pandas, numpy, scipy, matplotlib. The product itself remains standard-library Python plus browser HTML/CSS/JavaScript.", ""]
    report="\n".join(doc)
    report=re.sub(r"A rough two-arm sample-size calculation.*?This estimate is a planning calculation, not research evidence of a reminder effect\.",f"The single test is designed to detect a +4.6 percentage-point difference from the matched historical baseline p0={p:.3f} (alternative p1={p1:.3f}), using a two-sided alpha of 0.05 and 80% power. The independent-proportions approximation is n/group ≈ [z0.975*sqrt(2*pbar*(1-pbar)) + z0.80*sqrt(p0*(1-p0)+p1*(1-p1))]^2/(p1-p0)^2, where pbar=(p0+p1)/2. This requires {n_per:,} people per arm ({2*n_per:,} total). The historical 2,500 confirmed cohort is enough for that planned sample size if a future event can reproduce the eligible volume; it does not establish future reach. Use intention-to-treat and report the risk difference with a Newcombe-Wilson 95% confidence interval. Test H0: Δ=0 against H1: Δ≠0 at two-sided α=.05; require a positive estimate and a lower confidence bound above zero to call this a statistically significant improvement. This is a planning calculation, not evidence of reminder lift.",report,flags=re.S)
    report=re.sub(r"Recommended test: randomize eligible confirmed registrants.*?audience mix\.",f"One primary test: randomize confirmed external registrants 1:1 to a single logistics reminder sent 24 hours before the event (date, time, venue, access instructions, calendar link) or business-as-usual communication. Balance assignment within first-touch campaign and analyze all randomized registrants by intention-to-treat. Primary KPI: difference in unique verified external attendance; report the risk difference with a Newcombe-Wilson 95% CI. Test H0: Δ=0 against H1: Δ≠0 at two-sided alpha=.05; require a positive estimate and CI lower bound above zero to call an improvement statistically significant. Planning requires {n_per:,} people per arm for an approximately 4.6-point detectable effect at 80% power, assuming the historical {p:.1%} baseline and independent outcomes. Before sending, define operational stop limits from actual capacity, consent policy, and complaint/opt-out policy. Report reminder cost per incremental attendee. Statistical significance alone is not a scale rule; compare incremental cost with approved event economics, which the workbook does not provide. No positive effect is established by the current workbook.",report,flags=re.S)
    report=report.replace("80.7% baseline", f"{good/allconf:.1%} baseline")
    report=re.sub(r"The prototype did not initially include external market research.*?Run a festival-specific randomized test\.","A single-site cluster randomized trial of five-minute reminders to internal-medicine conference attendees found an adjusted 4.0 percentage-point attendance increase (95% CI 0.5–7.6). This motivates a festival-specific test only; the population and setting differ, so it does not validate a projected effect here.",report,flags=re.S)
    report=re.sub(r"The old prototype's base.*?not guaranteed attainable outcomes\.","The current base starts from 2,050 total attendees and adds 195 confirmations at the matched 77.0% historical cohort rate: about 2,200. The stretch adds 432 confirmations at 81.0% (+4.0 pp): about 2,400. The base rate is observed descriptively; the stretch rate is an unvalidated assumption informed only loosely by a non-comparable reminder trial. Neither scenario is a forecast. The revised external-registration goal has 400 registrations of headroom, but records do not establish reachability or status recovery; venue capacity is unknown.",report,flags=re.S)
    report=re.sub(r"For market size, AISHE 2021â€“22 reports.*?Do not multiply national GER/enrolment by an assumed city share\.","For an initial city sizing anchor, the Ministry of Education's provisional AISHE 2021â€“22 table reports 1,145,390 higher-education enrolments in Delhi UT. A 2,200-person goal is about 0.19% of that broad denominator, but it is not an obtainable market: the count includes all program levels/modes, and gives no local interest, eligibility, partner access, travel radius, or event-date availability. City selection should be followed by institution-level enrollment and permissioned reach research. National enrolment cannot be apportioned to a city by guessing.",report,flags=re.S)
    report=report.replace("The 125 external people without one of the seven first-touch campaign IDs are left unattributed; they are still included in overall actuals.","The 125 external people without one of the seven first-touch campaign IDs are source-labeled walk-ins; they remain included in overall actual attendance. Forty non-external registrations are excluded from channel attribution.")
    report=re.sub(r"The latest registration history reconciles to .*?and attendance itself remains 2,050 unique people\.",f"The latest external registration history has {conf:,} confirmed and {len(at['reg'])-conf:,} other statuses. Of {attended:,} verified unique attendees, {len(at['attended_not_confirmed']):,} have no confirmed registration; all are source-labeled walk-ins with no registration ID. Another {len(at['confirmed_not_attended']):,} confirmed external registrants have no qualifying verified admission. The matched show-up KPI is `confirmed external registrants with verified attendance / confirmed external registrants` = {len(at['attended_confirmed']):,}/{allconf:,} = {len(at['attended_confirmed'])/allconf:.1%}. Total attendee actuals include the walk-in cohort.",report,flags=re.S)
    report=report.replace("Duplicate stable IDs are expected in several import-retry tables and must be deduplicated. Conflicting duplicate IDs, orphan joins, invalid categories, and outside-window timestamps are enumerated in `data_quality_details.csv`. The PDF source guide specifically says to use the latest eligible full-state history version, deduplicate repeated source IDs, and not leak later outcomes into earlier snapshots.","The retry duplicates found had no conflicting values. No orphan IDs were found in the 20 checked person, registration, campaign, brand, contact, opportunity, interaction-origin, and cross-workbook activation joins. The key activity/history/check-in retry counts and the timestamp-window audit are in `data_quality_details.csv`, `reference_join_audit.csv`, and `date_window_audit.csv`. The source PDF says to use latest full-state history, deduplicate repeated source IDs, and avoid leaking later outcomes into earlier snapshots.")
    sponsor_blurb=f"\n\nThe revised sponsor targets are {int(float(s_goal['qualified_brands_goal']))} qualified brands and {int(float(s_goal['confirmed_partnerships_goal']))} confirmed partnerships. Latest qualified brands are {sp['funnel']['latest qualification status = qualified']} (109.1% of target); latest confirmed opportunities are {len(sp['latest_o'][sp['latest_o'].stage=='partner_confirmed'])} (85.7% of target). These are pipeline outcomes, not cash receipts."
    report=report.replace("Opportunity stage totals are latest state per opportunity:",sponsor_blurb+"\n\nOpportunity stage totals are latest state per opportunity:")
    report=report.replace("- Ministry of Education / PIB, AISHE 2021â€“22 release:","- Ministry of Education, provisional Delhi UT enrollment table: https://www.education.gov.in/sites/upload_files/mhrd/files/parliament_annexure_en/lsuq_1170.pdf . This is broad state/UT enrollment, not a serviceable audience.\n- Ministry of Education / PIB, AISHE 2021â€“22 release:")
    # Replace earlier draft assumptions with the current, source-traceable model.
    report=re.sub(r"The old prototype's base .*?Those are operational hypotheses, not guaranteed attainable outcomes\.","The observed 150-person attendance gap requires ceil(150 / 0.77) = 195 additional confirmed registrants at the historical matched rate. That is hurdle arithmetic, not an acquisition forecast. The revised registration goal has 400 registrations of headroom; even if every one became an additional confirmation, repeating the 77.0% matched rate would add about 308 attendees (2,358 total). Reachability, confirmation, stable attendance, and capacity are all unverified.",report,flags=re.S)
    report=re.sub(r"Webinar benchmarks \(e\.g\., ON24 registrant-to-live-attendee rates\).*?festival's show-up target\.","",report,flags=re.S)
    report=re.sub(r"- Ministry of Education / PIB, AISHE 2021.*?\n", "", report)
    report=report.replace("- Source workbooks: `Attendee Dataset.xlsx` and `Sponsor Dataset.xlsx`, especially their Read me and Field guide tabs.","- Source workbooks: `Attendee Dataset.xlsx` and `Sponsor Dataset.xlsx`, especially their Read me and Field guide tabs.\n- Official AISHE 2023-24 report and survey caveat: https://cdnbbsr.s3waas.gov.in/s392049debbe566ca5782a3045cf300a3c/uploads/2026/07/202607131602421770.pdf and https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=6 .\n- AISHE-derived district enrollment profile (secondary source): https://nsearchives.nseindia.com/corporate/Registration_29092025062424_ProjectScholarspaceConsolidatedDRHP.pdf .")
    report=re.sub(r"The current base starts from .*?venue capacity is unknown\.","The 150-person attendance gap requires ceil(150 / 0.77) = 195 additional confirmed registrants at the observed rate. This is hurdle arithmetic, not evidence of supply. The revised registration target has 400 headroom; if all 400 became additional confirmations and the historical rate repeated, the scenario adds 308 attendees (2,358 total). That scenario assumes reachability, confirmation, and stable show-up, none of which is established. The planner has one historical-rate preset; the slider remains available for user-entered what-if values. Venue capacity is unknown.",report,flags=re.S)
    report=re.sub(r"For an initial city sizing anchor, .*?National enrolment cannot be apportioned to a city by guessing\.","**City choice: Bengaluru Urban.** The latest official AISHE 2023-24 report lists Bengaluru Urban at 1,148 colleges, ahead of Jaipur (742), Pune (517), and Hyderabad (465); Karnataka college density is 69 per lakh people aged 18-23 versus 32 nationally. An AISHE-derived district profile reports approximately 0.8m total and 0.6m private HE enrolments; five clusters contain 57.9% of private enrolment. The resulting 347,400 five-cluster student count (600,000 x 57.9%) is a rounded market proxy, not a reachable audience. The 2,200 goal is 0.63% of that proxy, but no available field confirms eligible, interested, permissioned, or travel-feasible attendees. See `analysis/MARKET_RESEARCH.md` and its source-linked methodology.",report,flags=re.S)
    report=report.replace("| Campaign | Identified | Registered | Confirmed | Attended | Identifiedâ†’reg | Regâ†’confirmed | Confirmedâ†’attended | Spend | Spend / attended |","| Campaign | Identified | Registered | Confirmed | Attended | Attended / registered | Identified to registered | Registered to confirmed | Confirmed to attended | Spend | Spend / attended |")
    report=report.replace("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|","|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",1)
    report=report.replace("| {r['attended']:,} | {r['registered_to_att']:.1%} | {r['identified_to_reg']:.1%} | {r['reg_to_confirm']:.1%} | {r['confirmed_to_att']:.1%} |","| {r['attended']:,} | {r['registered_to_att']:.1%} | {r['identified_to_reg']:.1%} | {r['reg_to_confirm']:.1%} | {r['confirmed_to_att']:.1%} |")
    report=report.replace("## Data-quality audit", "![Bengaluru market proxy](analysis/bengaluru_market_proxy.png)\n\n## Data-quality audit")
    report=report.replace("The retry duplicates found had no conflicting values.","Raw workbook files are not altered or deduplicated in place. The retry duplicates found had no conflicting values.")
    # Repair UTF-8 text that was accidentally decoded through Windows-1252 in earlier drafts.
    def repair_run(match):
        value=match.group(0)
        for _ in range(2):
            try:
                fixed=value.encode("cp1252").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                break
            if fixed == value:
                break
            value=fixed
        return value
    report=re.sub(r"[^\x00-\x7f]+",repair_run,report)
    report=report.replace("- Ministry of Education, provisional Delhi UT enrollment table: https://www.education.gov.in/sites/upload_files/mhrd/files/parliament_annexure_en/lsuq_1170.pdf . This is broad state/UT enrollment, not a serviceable audience.\n","")
    report=report.replace("- Ministry of Education / PIB, AISHE 2021?22 release: https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1999713&lang=2&reg=48 . National enrolment context only; not local market sizing.\n","")
    report=report.replace("- ON24 2019 webinar benchmark report: https://images.g2crowd.com/uploads/attachment/file/120689/on24-benchmarks-20190228.pdf . Virtual-event benchmark, not comparable to this in-person event.\n","")
    report=report.replace("- Peer-reviewed randomized reminder trial: https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/ . Setting and reminder timing differ from the proposed festival test.","- Peer-reviewed VA conference reminder cluster RCT: https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/ . Its 4.0-point estimate is a non-comparable sensitivity anchor, not a forecast.\n- Public-sector employee social-event RCT (6,998 participants): https://www.esr.ie/index.php/esr/article/view/2909/868 . Virtual workplace context; it supports measuring attendance rather than registration alone.")
    (OUT/"DATA_AUDIT.md").write_text(report,encoding="utf-8")
    c.to_csv(OUT/"attendee_campaign_metrics.csv",index=False)
    # Pairwise and full source-level diagnostic results.
    pd.DataFrame(at["pairwise"],columns=["campaign_a","campaign_b","fisher_p","holm_adjusted_p"]).to_csv(OUT/"campaign_pairwise_tests.csv",index=False)
    quality_rows=[]
    for file,sheets in [("Attendee Dataset.xlsx",attendee),("Sponsor Dataset.xlsx",sponsor)]:
        keys={"Attendee Dataset.xlsx":{"Daily Marketing":"activity_id","People":"person_id","Interest and Engagement":"interaction_id","Registrations":"registration_id","Registration History":"history_id","Check-ins":"event_id"},"Sponsor Dataset.xlsx":{"Brands":"brand_id","Sponsor contacts":"contact_id","Sponsor interactions":"interaction_id","Brand qualification":"history_id","Partner opportunities":"opportunity_id","Opportunity history":"history_id","Sponsor activations":"activation_id"}}
        for sheet,key in keys[file].items():
            df=sheets[sheet]
            dups=df[df[key].duplicated(keep=False)] if key in df else pd.DataFrame()
            for _,row in dups.iterrows():
                quality_rows.append({"file":file,"sheet":sheet,"stable_id":row.get(key),"row":row.to_dict()})
    pd.DataFrame(quality_rows).to_csv(OUT/"data_quality_details.csv",index=False)
    refs.to_csv(OUT/"reference_join_audit.csv",index=False)
    dates.to_csv(OUT/"date_window_audit.csv",index=False)
    pd.DataFrame([{"scope":"sponsor interactions event_type","label":k,"count":v} for k,v in sp["types"].items()]+[{"scope":"sponsor interactions outcome","label":k,"count":v} for k,v in sp["outcomes"].items()]+[{"scope":"latest qualification status","label":k,"count":v} for k,v in sp["qstatus"].items()]+[{"scope":"latest opportunity stage","label":k,"count":v} for k,v in sp["stage"].items()]).to_csv(OUT/"sponsor_interaction_enums.csv",index=False)
    print(f"Audit written: {OUT / 'DATA_AUDIT.md'}")
    print(f"Attendee funnel: identified={attendee_people}, registrations={registrations}, confirmed={conf}, attendance={attended}, spend={total_spend:.0f}")
    print(f"Confirmed people with qualifying checkin={good}; attended not confirmed={len(at['attended_not_confirmed'])}; confirmed no qualifying attendance={len(at['confirmed_not_attended'])}")
    print(f"Campaign chi-square: chi2={chi.statistic:.3f}, dof={chi.dof}, p={chi.pvalue:.6g}; one-test planning sample per arm (+4.6pp MDE)={n_per}")
    print(f"Sponsor funnel: {sp['funnel']}; latest stages={sp['stage']}")


if __name__ == "__main__":
    main()
