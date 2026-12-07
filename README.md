# Fieldnote - CampusFest growth center

This is the working product for the attendee growth assignment. It uses **Challenge A: Attendee Growth**. The presentation contains exactly three strategy slides, as requested.

## Track decision

Challenge A is easier to substantiate with the supplied workbooks. The attendee file includes person IDs, status history, marketing activity, and check-in events. Challenge B has a sponsorship pipeline, but its field guide says confirmed opportunity value is not cash collected and there is no receipt model. The assignment asks for cash collected, so sponsorship needs additional payment evidence before it can be proved.

## Source facts and metric definitions

All supplied attendee records describe a synthetic event on 12-13 April 2025, with records spanning 15 January-20 April 2025. The source files are kept unchanged. Retry rows are reported, not deleted; calculations use stable IDs where the KPI means a unique event, registration, or person.

| Metric | Historical result | Revised goal | Definition |
|---|---:|---:|---|
| Identified external people | 3,625 | 3,600 | Distinct external person IDs |
| External registrations | 2,800 | 3,200 | Distinct registration IDs for external people |
| Latest confirmed external registrations | 2,500 | - | Latest full-state history row per registration |
| Verified unique external attendees | 2,050 | 2,200 | Distinct external people with admitted + verified check-in |
| Confirmed-to-attended | 1,925 / 2,500 = 77.0% | - | Person-level overlap / latest-confirmed people |
| Spend | INR 274,000 | INR 300,000 | Deduplicated daily activity IDs, including negative adjustments |
| Blended spend per verified attendee | INR 133.66 | - | INR 274,000 / 2,050; descriptive, not incremental CAC |

Raw and derived attendance counts are all visible: 3,390 check-in source rows; 3,370 distinct event IDs; 3,250 verified-admitted external admission events; 2,050 unique external people. Of the 2,050 attendees, 1,925 were latest-confirmed registrants and 125 were recorded as walk-ins without registration IDs. There are 575 confirmed registrants without qualifying attendance. The 300 latest non-confirmed registrants (183 cancelled, 88 waitlisted, 29 interested) produced no verified attendees.

Other retry counts: Daily Marketing has 483 rows / 481 unique activity IDs; Registration History has 5,911 rows / 5,907 unique history IDs; Check-ins has 3,390 rows / 3,370 unique event IDs; Sponsor interactions has 953 rows / 950 unique interaction IDs. Duplicate IDs do not conflict. The original XLSX files remain available for inspection. See `analysis/data_quality_details.csv`, `analysis/reference_join_audit.csv`, and `analysis/date_window_audit.csv`.

Campaign results follow first-touch person attribution. Campaign rates must state their denominator: **attendees / all external registrations** differs from **confirmed attendees / latest-confirmed registrants**. The dashboard displays both. Campaign cost per attendee uses attributed attendance and is not a causal or incremental return. Summed daily reach (666,297) may repeat the same people and is not unique audience.

## Market choice and market sizing

**Selected city: Bengaluru.** The Ministry of Education's latest AISHE report (2023-24, released July 2026) reports Bengaluru Urban as the Indian district with the highest college count: 1,148, followed by Jaipur (742), Pune (517), and Hyderabad (465). Karnataka's college density is 69 per lakh population aged 18-23 versus 32 nationally. These official figures support a dense college-distribution opportunity, not event demand. AISHE is institution-reported/voluntary and has survey limitations. [AISHE 2023-24 report](https://cdnbbsr.s3waas.gov.in/s392049debbe566ca5782a3045cf300a3c/uploads/2026/07/202607131602421770.pdf); [Ministry release and survey caveat](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=6).

An AISHE-derived Bengaluru district profile reports approximately 0.8 million higher-education enrolments, 0.6 million in private HEIs, and five clusters containing 57.9% of private-HEI enrolment. Approximate cluster pool: 600,000 x 57.9% = 347,400; the 2,200 goal is about 0.63% of that broad pool. This is only a **market-sizing proxy**, not serviceable market or forecast. It lacks age/eligibility, an event radius, current student-level availability, consented reach, demand, event-date conflicts, and competing events. The profile is secondary and cites AISHE 2023-24 data as of August 2025; replace it with institution-level enrollment and partner-confirmed reach before committing spend. [AISHE-derived district profile](https://nsearchives.nseindia.com/corporate/Registration_29092025062424_ProjectScholarspaceConsolidatedDRHP.pdf).

The Ministry reports AISHE participation is voluntary and institution-reported, with survey limitations; the college count is therefore a distribution-density signal, not validated festival demand. [AISHE survey note](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=6).

## Statistical analysis and its limits

The analysis script is `deep_analysis.py`; it regenerates `analysis/DATA_AUDIT.md`, CSV diagnostics, and figures. It uses unique external people, latest registration state, deduplicated source event IDs, first-touch campaign, Wilson intervals, Pearson chi-square, Fisher exact pairwise tests with Holm adjustment, and an approximate two-arm sample-size calculation.

Among latest-confirmed external registrants, campaign show-up differs descriptively: Pearson chi-square(6)=253.79, p=6.36e-52. This is not causal: campaign choice is not randomized, groups differ, and the event is synthetic and singular. Pairwise tests are exploratory and Holm-adjusted, so every budget move below is paired with a test and a stop rule. Wilson intervals describe binomial uncertainty conditional on treating this single synthetic process as a future cohort; they are not population confidence intervals for a real festival.

Run one person-level 1:1 randomized test of a single 24-hour logistics reminder against business-as-usual communication. The primary outcome is verified unique external attendance among all randomized confirmed registrants (intention-to-treat), stratified by first-touch campaign. The planning baseline is 77.0%; the historical 2,500-person cohort supports a design of 1,250 per arm, giving about 80% power for a +4.6 percentage-point difference at two-sided alpha=.05. This sample volume is a planning input, not proof of future reach. See the full sample-size calculation in `analysis/DATA_AUDIT.md`.

A cluster-randomized study at one VA medical-center conference reported a +4.0pp adjusted attendance difference (95% CI 0.5–7.6). Its clinical recurring-conference setting differs from a college festival; use it as context for testing reminders, not as this experiment's expected lift. [VA conference RCT](https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/).

## Plan model (base and stretch)

The **Plan & bets** page and the deck use one model:

`attendees_c = 2025 confirmed_c × (plan spend_c / 2025 spend_c)^β × (2025 show-up_c + lift)`, plus 125 walk-ins held flat.

- **Calibration:** with 2025 spend and lift 0 it returns exactly 2,050.
- **β = 0.6 (diminishing returns)** is an assumption. Daily marketing data cannot estimate it: a campaign fixed-effects regression of log registration starts on log spend gives an elasticity of −0.20 (95% CI −0.70 to 0.30, n = 56 days). Sensitivity: base 2,301–2,631 and stretch 2,777–3,822 for β between 0.4 and 0.8.
- **Show-up lift:** +2 pts in the base case and +4 pts in the stretch case. Context: in a cluster-randomized trial, reminder pages raised attendance by 4.0 pts (95% CI 0.5–7.6) ([Ganatra et al., 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10984682/)). That trial was a medical conference, so the lift is tested before it is relied on.
- **Capacity:** 69.8% of 2025 attendees came on the peak day (1,430 of 2,050). Peak-day load is checked against an editable venue assumption of 2,500 per day.

| Scenario | Budget | Identified | Registered | Confirmed | Attendees | ₹ per attendee (full budget) | Peak day |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025 actual | ₹2,74,000 | 3,625 | 2,800 | 2,500 | 2,050 | ₹134 | 1,430 |
| Base | ₹3,00,000 (₹2.85L allocated + ₹15k reserve) | 3,856 | 3,083 | 2,791 | **2,449** | ₹123 | 1,709 |
| Stretch | ₹4,50,000 (₹4.35L + ₹15k reserve) | 4,936 | 3,993 | 3,623 | **3,237** | ₹139 | 2,258 |

## Five ranked bets (base case, incremental vs 2025)

Rank = extra attendees per extra ₹1,000 × confidence (0.5–0.8, based on 2025 sample size, significance and execution risk).

| # | Bet | Base Δ attendees | Stretch Δ | Base spend (Δ) | Score |
|---|---|---:|---:|---:|---:|
| 1 | College club partnerships | +187 | +392 | ₹60k (+₹29k) | 5.2 |
| 2 | Give-get student referrals | +155 | +326 | ₹40k (+₹21k) | 5.2 |
| 3 | Organic search + community groups | +97 | +234 | ₹45k (+₹15k) | 3.9 |
| 4 | Ambassadors in dense clusters | +93 | +226 | ₹60k (+₹18k) | 3.6 |
| 5 | 24-hour show-up program (randomized) | +56 | +145 | ₹10k | 2.8 |
| ✕ | Paid social: retargeting only | −106 | −53 | ₹50k (−₹43k) | — |
| ✕ | Creator partners held at ₹20k | −84 | −84 | ₹20k (−₹39k) | — |

Evidence for the shift: show-up differs across campaigns, Pearson χ²(6) = 253.8, p = 6.4e−52. In Holm-adjusted Fisher tests, each of the top five campaigns beats Paid Social and Creators (adjusted p < 1e−8). Attribution is first-touch and observational, so every bet carries a test and a stop rule (slide 3).

**Show-up test design:** 1:1 person-level randomization of about 2,791 confirmed registrants, stratified by channel. The analysis is an intention-to-treat difference with a Newcombe-Wilson 95% CI. With 1,395 per arm, the test detects ≥ 4.5 pts at 80% power from a 77.0% baseline.

**Pacing gate:** 2025 had 57% of final registrations by T−4 weeks and 82% by T−2 weeks. For the base case, that means 1,768 and 2,514 registrations.

## Product

- **Overview:** goals vs actuals (goals come from the workbook and can be edited), the unique-person funnel with walk-ins, top-of-funnel rates, drop-out ranking, weekly pacing and spend charts, channel table with Scale/Change/Stop calls, signals and next actions.
- **Campaigns:** inline edits to spend, identified, registered, confirmed, attended and owner. Every view, the plan and the analyst recalculate. Also: Wilson 95% CIs on show-up, cost per attendee chart, editable decision thresholds, and planned campaigns (owner, dates, budget, expected attendees).
- **Plan & bets:** base / stretch / 2025 presets, editable per-channel allocation, budget, lift, β, capacity and peak-day share. Shows the projected funnel, the five ranked bets and the goal-gap calculator.
- **Work queue:** tasks with owner, due date, priority, status, campaign link and filters.
- **Growth Analyst:** streaming answers with formatted markdown (tables, bold, lists). Each question sends the live workspace (edited campaigns, goals, plan, scenarios, tasks, weekly and monthly series). The analyst can also run read-only SQL over the full workbook. Proposed tasks are added only after **Add to work queue** is confirmed. Persistent threads and long-term memory (“remember …”) are stored in SQLite. Guardrails: it names missing data instead of guessing, declines off-topic requests and prompt injection, and never writes. If the provider is unreachable, a local analyst answers from the same numbers.
- **Data:** the active workbook, download of the original, upload of a replacement `.xlsx` (validated, then every aggregate and the SQL copy are rebuilt), restore, and record-count audit.
- **Persistence:** workspace state, chat threads, messages and memories live in `data/workspace.db` (SQLite) on the server, with a browser copy as backup.

## Deploy the app

This is a small Python web app with a server-side Groq API and SQLite persistence. GitHub Pages cannot run its Python backend or persist SQLite writes. The included `render.yaml` deploys it as a native Python web service on Render and attaches a 1 GB persistent disk for workspace state and uploaded workbooks. The Render Starter service and disk are paid resources; do not deploy without reviewing their current pricing. The service does not use the repository's optional Dockerfile.

1. Push this repository to GitHub.
2. In Render, choose **New + ? Blueprint**, connect `SHUSMIT/risa_labs`, and deploy the `render.yaml` blueprint.
3. In the Render service environment settings, set `GROQ_API_KEY` to a valid key. The key is not stored in GitHub or embedded in the Docker image.
4. Open the Render URL. Workspace edits, chat history, and uploaded workbook state are stored under `/var/data` on the persistent disk.

If you choose a host other than Render, mount persistent storage and set `CAMPUSFEST_DATA_DIR` to its mount path. Without persistent storage, the app can run but SQLite workspace changes may disappear when the instance is replaced. The included attendee workbook is used to rebuild the read-only analytics database at startup.

## Run locally

Requirements: Python 3.10+ (standard library only) and a browser.

```powershell
python prepare_data.py      # builds data.json + dataset.db from the workbook
python serve.py             # http://127.0.0.1:8000 (local analyst unless Groq env is configured)
```

For local live chat, copy `.env.example` to `.env` and set `GROQ_API_KEY`, or set it in your shell before launching. The key is read by the server and is never sent to the browser. `run_with_groq.ps1` starts at `http://127.0.0.1:8001`; it does not contain a credential. Models are tried in order: `openai/gpt-oss-120b`, then `openai/gpt-oss-20b`, then `qwen/qwen3.8-27b`; override with `GROQ_MODELS`. Set the port with `PORT`.

## Testing done (26 Nov 2026; Growth Center rerun 7 Dec 2026)

- Every headline number was recomputed independently with pandas from the raw workbook and matched: 3,625 / 2,800 / 2,500 / 2,050 / 1,925 / 125 walk-ins / ₹2,74,000; per-campaign spend, attendees, show-up and cost; χ²; the 725 people who attended both days.
- Headless-browser runs (Edge + Playwright) covered every page with no script errors; changed-data edits (Paid Social attended 340 → 500 updated totals to 2,210, cost to ₹186 and the call to Change, both in the UI and in the analyst); task proposal → confirm → work queue; reload persistence of edits, threads, messages and memory; workbook upload (goal 2,500, spend ₹2,84,000 rebuilt everywhere) and restore.
- Analyst questions checked against ground truth:
  - goals vs actuals; worst vs best show-up with significance; follow-up what-ifs (+107 attendees)
  - people attending both days (725, 35.4%); peak registration week (week ending 30 Mar, 354)
  - manual check-ins (305 / 3,250 = 9.4%); March spend (₹1,12,800, Paid Social highest); 10–20 March spend (₹39,225, via SQL)
  - stretch capacity feasibility using a remembered 2,400/day limit (peak 2,259)
  - refusals for revenue/profit and colleges (not in data), off-topic, and prompt injection
- Defects found and fixed during testing:
  - weekly vs monthly confusion and the date-filter edge case (dates are now stored as `YYYY-MM-DD`)
  - unfiltered internal people in SQL
  - invented "on target" goals, and comparing total attendees with per-day capacity
  - Windows console encoding crashing requests
  - past due dates on drafted tasks

### Restored app verification (7 Dec 2026)

The current top-level CampusFest Growth Center was checked in headless Edge against an isolated server and temporary database. The live Groq request and formatted response passed; task proposals remained pending until confirmed. The UI run covered dashboard navigation/export, goal and gap edits, campaign edits and thresholds, every plan input and preset, planned campaign add/edit/delete, task add/edit/delete/tick/status/filter/owner, server state sync, and reload persistence. `analysis/verify_app.cjs`, `analysis/verify_chat.py`, and Python/JavaScript syntax checks also passed. See `analysis/CHATBOT_RUNTIME.md`.

## Known limits

- The data is a fictional single event. Campaign attribution is first-touch and observational, not causal lift.
- β and the show-up lift are assumptions, shown as editable inputs with sensitivity.
- Venue capacity, ticket economics, attendee college and demographics, and unique reach are not in the workbook.
- AISHE figures are cited from the Ministry release and an AISHE-derived district profile. The PIB page blocks automated fetches, so it was not re-fetched during this review.
- The model can still make arithmetic slips on unusual questions; every answer shows its arithmetic so a reader can check it.
- Single-workspace persistence; no authentication.

## Presentation outputs

- `Attendee_Growth_Strategy.pptx` / `.pdf`: exactly three slides (Aim, Bets, Prove), built by `analysis/build_deck.py` from `data.json` with the same model as the dashboard.
