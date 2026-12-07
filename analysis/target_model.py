"""Next-edition (Bengaluru) attendee target model: base case and stretch.

Method
  1. Unit costs come from the 2025 workbook: spend / latest-confirmed registrants per first-touch channel.
  2. Spend above a channel's 2025 level buys confirmations at a worse marginal cost (saturation):
       1.0x-2.0x of 2025 spend -> 1.6x historical cost per confirmation
       beyond 2.0x             -> 2.4x historical cost per confirmation
     Spend below the 2025 level keeps the best-performing slice: cost per confirmation x 0.85.
  3. Attendance = confirmations x (channel's 2025 show-up rate + show-up uplift), capped at 95%.
  4. Verified walk-ins are added; peak-day load uses the 2025 day-1 share of unique attendees.
LEGACY / reference only: this tiered model is NOT the one used by the dashboard (app.js planModel,
power-law with beta = 0.6) or the deck (analysis/build_deck.py). Its base case (~2,535) therefore differs
from the deck's 2,449; see README "Plan model".
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
D = json.loads((BASE / "data.json").read_text(encoding="utf-8"))
M1, M2, CUT = 1.6, 2.4, 0.85

PLANS = {
    "base": {"budget": 300000, "uplift": 0.04, "walkins": 125, "reserve": 20000,
             "spend": {"C04": 75000, "C05": 40000, "C01": 60000, "C06": 18000, "C07": 22000, "C02": 40000, "C03": 15000},
             "showup_engine": 10000},
    "stretch": {"budget": 400000, "uplift": 0.07, "walkins": 200, "reserve": 0,
                "spend": {"C04": 120000, "C05": 70000, "C01": 85000, "C06": 25000, "C07": 30000, "C02": 40000, "C03": 15000},
                "showup_engine": 15000},
}


def confirmations(c, spend):
    hs, hc = c["spend"], c["confirmed"]
    cpc = hs / hc
    if spend <= hs:
        return min(hc, spend / (cpc * CUT))
    tier1 = min(spend, 2 * hs) - hs
    tier2 = max(0, spend - 2 * hs)
    return hc + tier1 / (cpc * M1) + tier2 / (cpc * M2)


def project(plan):
    rows, conf_t, att_t = [], 0, 0
    for c in D["campaigns"]:
        s = plan["spend"].get(c["id"], 0)
        conf = confirmations(c, s)
        show = min(0.95, c["confirmedAttended"] / c["confirmed"] + plan["uplift"])
        att = conf * show
        rows.append({"id": c["id"], "name": c["name"], "spend": s, "hist_spend": c["spend"], "confirmed": conf,
                     "showup": show, "attended": att, "hist_att": c["attended"],
                     "cpa": s / att if att else 0})
        conf_t += conf
        att_t += att
    total = att_t + plan["walkins"]
    m = D["metrics"]
    reg_per_conf = m["registrations"] / m["confirmed"]
    ident_per_reg = m["identified"] / m["registrations"]
    spend = sum(plan["spend"].values()) + plan["showup_engine"]
    day1_share = D["checkin"]["firstEntryByDay"][min(D["checkin"]["firstEntryByDay"])] / m["attended"]
    return {
        "rows": rows, "confirmed": conf_t, "registrations": conf_t * reg_per_conf,
        "identified": conf_t * reg_per_conf * ident_per_reg + plan["walkins"],
        "attended_registered": att_t, "walkins": plan["walkins"], "attended": total,
        "media_spend": sum(plan["spend"].values()), "spend": spend, "reserve": plan["reserve"],
        "cpa": spend / total, "peak_day": total * day1_share, "day1_share": day1_share,
    }


if __name__ == "__main__":
    m = D["metrics"]
    print(f"2025 actual: {m['attended']:,} attendees, spend {m['marketingSpend']:,}, CPA {m['marketingSpend']/m['attended']:.1f}")
    out = {}
    for name, plan in PLANS.items():
        p = project(plan)
        out[name] = p
        print(f"\n== {name.upper()} (budget {plan['budget']:,}, uplift +{plan['uplift']*100:.0f}pp)")
        for r in p["rows"]:
            print(f"  {r['name']:<22} spend {r['spend']:>7,} (2025 {r['hist_spend']:>6,})  conf {r['confirmed']:7.0f}  show {r['showup']*100:5.1f}%  att {r['attended']:6.0f} (2025 {r['hist_att']})  CPA {r['cpa']:6.1f}")
        print(f"  identified {p['identified']:.0f} | registrations {p['registrations']:.0f} | confirmed {p['confirmed']:.0f} | "
              f"attended via registration {p['attended_registered']:.0f} + walk-ins {p['walkins']} = {p['attended']:.0f}")
        print(f"  spend {p['spend']:,} (+reserve {p['reserve']:,}) | blended CPA {p['cpa']:.1f} | peak day {p['peak_day']:.0f} (day-1 share {p['day1_share']*100:.1f}%)")
    # Contribution of each bet in the base case (incremental attendees vs 2025)
    b = out["base"]
    hist = {c["id"]: c for c in D["campaigns"]}
    print("\nBase-case incremental attendees vs 2025 by channel:")
    for r in b["rows"]:
        print(f"  {r['name']:<22} {r['attended'] - r['hist_att']:+.0f}")
    no_uplift = project({**PLANS["base"], "uplift": 0})
    print(f"  show-up engine (+4pp)  {b['attended'] - no_uplift['attended']:+.0f}")
    (BASE / "analysis" / "target_model.json").write_text(json.dumps({k: {kk: vv for kk, vv in v.items()} for k, v in out.items()}, indent=1, default=float), encoding="utf-8")
