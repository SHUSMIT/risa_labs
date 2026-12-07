# Dataset audit: CampusFest APM assignment

Generated from the two supplied XLSX files with the standard-library XLSX reader in `prepare_data.py`, then analyzed with pandas, SciPy, NumPy, and Matplotlib. Source facts are synthetic and should not be represented as a real event or market sample.

## Executive finding

**Challenge A is the easier track to prove with these files.** The attendee workbook has end-to-end identified-person, registration-history, and verified-check-in records. It still has attribution gaps and is synthetic. The sponsor workbook has a rich outreach/opportunity funnel but explicitly lacks bank receipts; confirmed value is not cash collected. A claim about cash collected cannot be validated from this workbook.

## Attendee track: reconstructed full funnel

| Stage | Count | Denominator / plan | Rate |
|---|---:|---:|---:|
| External identified people | 3,625 | goal 3,600 | 100.7% of goal |
| Unique registrations | 2,800 | goal 3,200 | 87.5% of goal |
| Latest confirmed status | 2,500 | goal 3,200 | 78.1% of registration goal |
| Verified unique external attendees | 2,050 | goal 2,200 | 93.2% of goal |
| Attendee / confirmed | 1,925 | 2,500 confirmed people | 77.0% (Wilson 95% interval 75.3%–78.6%*) |
| Deduplicated spend | ₹274,000 | budget ₹300,000 | 91.3% of budget |
| Spend / total verified attendee | ₹133.66 | — | descriptive blended cost only |

*The interval is a binomial sensitivity interval, not a population-confidence guarantee. These records are synthetic and appear to represent a complete fictional event, not a probability sample; use the interval only to illustrate uncertainty if treating the rate as a future-process estimate.

The latest external registration history has 2,500 confirmed and 300 other statuses. Of 2,050 verified unique attendees, 125 have no confirmed registration; all are source-labeled walk-ins with no registration ID. Another 575 confirmed external registrants have no qualifying verified admission. The matched show-up KPI is `confirmed external registrants with verified attendance / confirmed external registrants` = 1,925/2,500 = 77.0%. Total attendee actuals include the walk-in cohort.

### Funnel by first-touch campaign

All person-level funnel stages below are attributed consistently from a person's first-touch campaign ID. This avoids mixing acquisition source with the campaign recorded on a later registration or check-in. The 125 external people without one of the seven first-touch campaign IDs are source-labeled walk-ins; they remain included in overall actual attendance. Forty non-external registrations are excluded from channel attribution.

| Campaign | Identified | Registered | Confirmed | Attended | Attended / registered | Identified to registered | Registered to confirmed | Confirmed to attended | Spend | Spend / attended |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Campus Ambassadors | 600 | 520 | 480 | 390 | 75.0% | 86.7% | 92.3% | 81.2% | ₹42,000 | ₹107.69 |
| College Partnerships | 500 | 450 | 420 | 385 | 85.6% | 90.0% | 93.3% | 91.7% | ₹31,000 | ₹80.52 |
| Paid Social | 960 | 680 | 580 | 340 | 50.0% | 70.8% | 85.3% | 58.6% | ₹93,000 | ₹273.53 |
| Student Referrals | 410 | 350 | 320 | 275 | 78.6% | 85.4% | 91.4% | 85.9% | ₹19,000 | ₹69.09 |
| Organic Search | 290 | 250 | 225 | 195 | 78.0% | 86.2% | 90.0% | 86.7% | ₹14,000 | ₹71.79 |
| Creator Partners | 490 | 350 | 290 | 175 | 50.0% | 71.4% | 82.9% | 60.3% | ₹59,000 | ₹337.14 |
| Community Groups | 250 | 200 | 185 | 165 | 82.5% | 80.0% | 92.5% | 89.2% | ₹16,000 | ₹96.97 |

Daily campaign spend includes negative credit/adjustment entries; the weekly dip below zero is a net adjustment, not negative media delivery. Channel cost is based on total recorded net spend divided by first-touch-attributed attendees. Daily reach, impressions, sessions, clicks, and registration starts are platform/day activity counts; they cannot be joined as unique people or treated as the same cross-channel denominator.

### Visuals

![Attendee funnel by first-touch campaign](analysis/attendee_campaign_funnel.png)

![Weekly acquisition and spend](analysis/attendee_weekly_trend.png)

![Campaign show-up intervals](analysis/attendee_showup_wilson.png)

### Statistical signal and limits

A Pearson chi-square comparison of confirmed-to-verified-attendance rates across the seven first-touch campaigns gives χ²(6) = 253.79, p = 6.36e-52. This is a **descriptive diagnostic**, not a causal estimate. Campaign assignment is not randomized, each group can differ by audience/college/intent, the records are synthetic, and the source has one event. Campaign p-values should not justify moving budget on their own.

Pairwise campaign comparisons used two-sided Fisher exact tests and Holm correction; see `campaign_pairwise_tests.csv`. They are exploratory only. Per-campaign Wilson intervals are drawn in the plot; overlapping or non-overlapping intervals are not a substitute for a pre-registered causal experiment.

The single test is designed to detect a +4.6 percentage-point difference from the matched historical baseline p0=0.770 (alternative p1=0.816), using a two-sided alpha of 0.05 and 80% power. The independent-proportions approximation is n/group ≈ [z0.975*sqrt(2*pbar*(1-pbar)) + z0.80*sqrt(p0*(1-p0)+p1*(1-p1))]^2/(p1-p0)^2, where pbar=(p0+p1)/2. This requires 1,217 people per arm (2,434 total). The historical 2,500 confirmed cohort is enough for that planned sample size if a future event can reproduce the eligible volume; it does not establish future reach. Use intention-to-treat and report the risk difference with a Newcombe-Wilson 95% confidence interval. Test H0: Δ=0 against H1: Δ≠0 at two-sided α=.05; require a positive estimate and a lower confidence bound above zero to call this a statistically significant improvement. This is a planning calculation, not evidence of reminder lift.

One primary test: randomize confirmed external registrants 1:1 to a single logistics reminder sent 24 hours before the event (date, time, venue, access instructions, calendar link) or business-as-usual communication. Balance assignment within first-touch campaign and analyze all randomized registrants by intention-to-treat. Primary KPI: difference in unique verified external attendance; report the risk difference with a Newcombe-Wilson 95% CI. Test H0: Δ=0 against H1: Δ≠0 at two-sided alpha=.05; require a positive estimate and CI lower bound above zero to call an improvement statistically significant. Planning requires 1,217 people per arm for an approximately 4.6-point detectable effect at 80% power, assuming the historical 77.0% baseline and independent outcomes. Before sending, define operational stop limits from actual capacity, consent policy, and complaint/opt-out policy. Report reminder cost per incremental attendee. Statistical significance alone is not a scale rule; compare incremental cost with approved event economics, which the workbook does not provide. No positive effect is established by the current workbook.

### Scenario audit: what is evidence and what is a guess?

The 150-person attendance gap requires ceil(150 / 0.77) = 195 additional confirmed registrants at the observed rate. This is hurdle arithmetic, not evidence of supply. The revised registration target has 400 headroom; if all 400 became additional confirmations and the historical rate repeated, the scenario adds 308 attendees (2,358 total). That scenario assumes reachability, confirmation, and stable show-up, none of which is established. The planner has one historical-rate preset; the slider remains available for user-entered what-if values. Venue capacity is unknown.

## Sponsorship track: what it can and cannot prove

| Source object | Distinct/latest count | Interpretation |
|---|---:|---|
| Brands | 180 | Synthetic researched brand list |
| Contacts | 270 | Multiple contacts can belong to a brand |
| Interaction rows after interaction-ID dedupe | 950 | Attempts/events; not unique prospects |
| Qualification history | 434 source versions | Must use latest state per brand |
| Latest qualified status rows | 60 | Field status literal `qualified` only; inspect status enum before KPI finalization |
| Opportunities | 58 | Multiple opportunities can relate to one brand |
| Latest partner-confirmed opportunities | 24 | Confirmed stage, not proof of bank receipt |
| Sum confirmed value | ₹2,240,000 | Field guide says not cash collected |
| Cash-type opportunities | 54 | Support type is not payment evidence |
| Sponsor activations | 3 | Association only; source explicitly disclaims causal visitor lift |



The revised sponsor targets are 55 qualified brands and 28 confirmed partnerships. Latest qualified brands are 60 (109.1% of target); latest confirmed opportunities are 24 (85.7% of target). These are pipeline outcomes, not cash receipts.

Opportunity stage totals are latest state per opportunity: contacted: 6, lost: 7, negotiating: 8, partner_confirmed: 24, proposal_sent: 6, prospecting: 6, withdrawn: 1. Qualification status totals are: dormant: 63, engaged: 28, qualified: 60, unqualified: 21, unreviewed: 8.

Sponsor interaction outcome/event labels are intentionally retained in `sponsor_interaction_enums.csv`; a proper funnel must distinguish outreach attempts, delivered messages, responses, unique responding brands, qualified brands, proposals, signed/confirmed partnerships, and **receipts**. Do not equate row count with prospect count or confirmed value with collected cash.

![Sponsor pipeline](analysis/sponsor_pipeline.png)

![Bengaluru market proxy](analysis/bengaluru_market_proxy.png)

## Data-quality audit

| Workbook / sheet | Nonempty rows | Repeated stable IDs | Extra repeated rows | Conflicting repeated IDs |
|---|---:|---:|---:|---:|
| Attendee Dataset / Daily Marketing | 483 | 2 | 2 | 0 |
| Attendee Dataset / People | 3,685 | 0 | 0 | 0 |
| Attendee Dataset / Interest and Engagement | 11,650 | 0 | 0 | 0 |
| Attendee Dataset / Registrations | 2,840 | 0 | 0 | 0 |
| Attendee Dataset / Registration History | 5,911 | 4 | 4 | 0 |
| Attendee Dataset / Check-ins | 3,390 | 20 | 20 | 0 |
| Sponsor Dataset / Brands | 180 | 0 | 0 | 0 |
| Sponsor Dataset / Sponsor contacts | 270 | 0 | 0 | 0 |
| Sponsor Dataset / Sponsor interactions | 953 | 3 | 3 | 0 |
| Sponsor Dataset / Brand qualification | 434 | 1 | 1 | 0 |
| Sponsor Dataset / Partner opportunities | 58 | 0 | 0 | 0 |
| Sponsor Dataset / Opportunity history | 230 | 2 | 2 | 0 |
| Sponsor Dataset / Sponsor activations | 3 | 0 | 0 | 0 |

Raw workbook files are not altered or deduplicated in place. The retry duplicates found had no conflicting values. No orphan IDs were found in the 20 checked person, registration, campaign, brand, contact, opportunity, interaction-origin, and cross-workbook activation joins. The key activity/history/check-in retry counts and the timestamp-window audit are in `data_quality_details.csv`, `reference_join_audit.csv`, and `date_window_audit.csv`. The source PDF says to use latest full-state history, deduplicate repeated source IDs, and avoid leaking later outcomes into earlier snapshots.

## Research calibration for KPIs

A single-site cluster randomized trial of five-minute reminders to internal-medicine conference attendees found an adjusted 4.0 percentage-point attendance increase (95% CI 0.5–7.6). This motivates a festival-specific test only; the population and setting differ, so it does not validate a projected effect here.



**City choice: Bengaluru Urban.** The latest official AISHE 2023-24 report lists Bengaluru Urban at 1,148 colleges, ahead of Jaipur (742), Pune (517), and Hyderabad (465); Karnataka college density is 69 per lakh people aged 18-23 versus 32 nationally. An AISHE-derived district profile reports approximately 0.8m total and 0.6m private HE enrolments; five clusters contain 57.9% of private enrolment. The resulting 347,400 five-cluster student count (600,000 x 57.9%) is a rounded market proxy, not a reachable audience. The 2,200 goal is 0.63% of that proxy, but no available field confirms eligible, interested, permissioned, or travel-feasible attendees. See `analysis/MARKET_RESEARCH.md` and its source-linked methodology.

## External source notes

- Source workbooks: `Attendee Dataset.xlsx` and `Sponsor Dataset.xlsx`, especially their Read me and Field guide tabs.
- Official AISHE 2023-24 report and survey caveat: https://cdnbbsr.s3waas.gov.in/s392049debbe566ca5782a3045cf300a3c/uploads/2026/07/202607131602421770.pdf and https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=6 .
- AISHE-derived district enrollment profile (secondary source): https://nsearchives.nseindia.com/corporate/Registration_29092025062424_ProjectScholarspaceConsolidatedDRHP.pdf .
- Peer-reviewed VA conference reminder cluster RCT: https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/ . Its 4.0-point estimate is a non-comparable sensitivity anchor, not a forecast.
- Public-sector employee social-event RCT (6,998 participants): https://www.esr.ie/index.php/esr/article/view/2909/868 . Virtual workplace context; it supports measuring attendance rather than registration alone.

## How to reproduce

Run `python prepare_data.py` to regenerate the product's compact source aggregation and `python deep_analysis.py` to regenerate this report and plots. The latter writes CSV diagnostics into this folder's `analysis/` directory. Python packages required for the audit: pandas, numpy, scipy, matplotlib. The product itself remains standard-library Python plus browser HTML/CSS/JavaScript.
