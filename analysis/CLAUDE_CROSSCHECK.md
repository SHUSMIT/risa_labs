# Independent cross-check of Claude's attendee analysis and artifacts

Date: 2026-11-25. Source: `Attendee Dataset.xlsx`; Claude files in `claude/`.

## Verdict

The attendee workbook does support Challenge A as the more provable track. The Claude attendee counts are mostly reproducible after deduplicating stable IDs and selecting the latest registration status. The supplied weekly snapshots and EDA panel are useful diagnostic artifacts. They do not establish causal effects, addressable market, venue capacity, or spend scalability.

The two `growth_center.zip` files are byte-identical; the two strategy PDFs are also byte-identical, so there is one unique app and one unique deck to review. The bundled app is a separate Flask/SQLite prototype with a different analytics and chatbot implementation; it is not the same code as this workspace's Fieldnote app. Its chatbot calls database tools for numeric facts, but its base app defaults to `llama-3.3-70b-versatile`, not GPT-OSS 120B. Its `kpis()` treats any external registered person as registered without selecting latest-confirmed status. Its channel `show_rate` is attendees / all registered people. Its forecast-style budget transfer assumes average CPV is linear and its verdict thresholds are manually chosen. Those choices need explicit labels and should not be read as validated findings.

## Reproduced facts and distinctions

| Claim | Source check | Status |
|---|---|---|
| 3,625 external people; 2,800 external registered; latest status: 2,500 confirmed, 183 cancelled, 88 waitlisted, 29 interested | Filtered `People` to `external`; deduped registration IDs; latest registration history by effective timestamp | Reproduced |
| Attendance 3,390 raw check-in rows; 3,250 deduplicated verified-admitted external events; 2,050 distinct external people | Deduped event IDs; external person join; `result=admitted`, `verification=verified` | Reproduced |
| 725 people had repeat verified admissions | 3,250 qualifying events across 2,050 distinct people; 1,200 repeat event rows | Reproduced |
| 1,925 confirmed registrants attended; 575 did not; confirmed-to-attended 77.0% | Person-level overlap between latest-confirmed external registrations and qualifying admissions | Reproduced |
| The 300 latest non-confirmed registrants produced no verified attendees | Join latest status by registration/person to deduplicated verified-admitted attendees: 183 cancelled, 88 waitlisted, 29 interested; zero overlap in each | Reproduced |
| 125 additional attendees were source-labeled walk-ins | Unique qualifying attendees not matched to a confirmed registration; workbook check-in rows have no registration ID and source says walk-in | Reproduced; report separately |
| Campaign attendee rates: Paid Social 50%, Creators 50%; other campaigns 75–85.6% | Attendees / all external registrants by first-touch campaign | Reproduced; call this registration-to-attendance |
| Campaign confirmed show-up: Paid Social 58.6%, Creators 60.3%; others 81.3–91.7% | Confirmed attendees / latest-confirmed registrants by first-touch campaign | Reproduced; different denominator from above |
| All-registration campaign comparison: chi-square 280.43, df 6, p=1.27e-57 | Pearson chi-square on attendees vs non-attendees among all registered people, by first-touch campaign | Reproduced as descriptive association only |
| Confirmed-only campaign comparison in existing audit: chi-square 253.79, df 6, p=6.36e-52 | Different population/denominator, same outcome and campaign grouping | Reproduced by existing audit; do not compare p-values as competing estimates |
| Paid Social + Creators use 55% of spend for 27% of attributed campaign visitors | ₹152k / ₹274k net spend; 515 / 1,925 attributed attendees | Reproduced (55.5%, 26.8%); this is the correct pair |
| 1,400 nurture emails, no one registered by the first observed send; later registration 700/1,400=50% | Person-level send history joined to registration timestamps | Reproduced observationally; no holdout, so no lift claim |
| Never-open later registration 234/408=57.4%; opened/no-click 233/583=40.0% | Unique people in mutually described activity cohorts, later external registration | Reproduced as association; open behavior is not randomized |
| Brochure attendance: 1,120/1,499=74.7% vs 805/1,301=61.9% | Unique external registrants, brochure activity and verified-person attendance | Reproduced. A campaign-stratified Mantel–Haenszel test gives p=0.365; this is a stratified association test, not necessarily Claude's unspecified logistic specification |
| No-show total 575 from confirmed registrants | Latest confirmed external registrants without qualifying verified attendance | Reproduced |
| Later net spend decreases by ₹2,500 from 13 Apr to 20 Apr | Weekly snapshot: ₹276,500 to ₹274,000. Later credits are ₹2,000 on 16 Apr and ₹500 on 18 Apr | Reproduced. Four credit/adjustment rows total ₹6,500 across the workbook; ₹4,000 were already reflected by 13 Apr |
| Goal revision 15 Mar; registrations 1,606 on 16 Mar; ~4 weeks until 13 Apr | Latest-status, as-of weekly snapshot | Reproduced. “Five weeks early” in Claude's slide is inaccurate for the supplied weekly timeline; use four weeks |

## Claims not established by the files

- The 1,500-per-day venue-capacity floor is not in the workbook. A 1,430 peak observed day does not imply capacity above that level. Remove the claimed capacity assumption; keep capacity unknown until venue documentation is obtained.
- Waitlist status does not prove a capacity constraint. The source records 88 waitlisted people, 50 denied admission events, 20 later admitted, and 30 pending; those states alone do not identify why someone was waitlisted or denied.
- Budget-shift arithmetic using historical average cost per visitor assumes unchanged marginal efficiency, stable audience mix, no saturation, and valid attribution. The source has lumpy daily invoices, no randomized spend experiment, and weak/variable spend-to-identification correlations. Call it a sensitivity scenario, never a forecast or “proven” reallocation.
- The 25% walk-in conversion, 25% waitlist recovery, 65% reminder show-up, 2x CPV saturation haircut, 15% overlap discount, confidence weights, and resulting 2,274 / 2,505 attendance targets are scenario guesses. They may be editable planning inputs, but they are not workbook-derived outcomes or research-backed forecasts.
- RICE-style rank scores, thresholds such as 0.75x/1.5x blended CPV, and minimum 30 visitors are decision heuristics supplied in the Claude artifact, not validated universal standards. Configure and test them against risk appetite and adequate sample size; do not call them research benchmarks.
- Claude's brochure p=0.37 is broadly consistent with a campaign-stratified calculation (p=0.365), but its exact regression cannot be reproduced from the provided `attendee_load.py` excerpt: that script stops after defining its helper. Claude's lead-time p=0.48 is also not exactly reproducible without its cohort, date, model, and coding specification. A reproducible controlled logistic sensitivity on latest-confirmed registrants, first-touch campaign fixed effects, and registration-to-event days gives a Wald p≈0.62 (the optimizer reports precision-loss warning); treat both as non-decisive and specify the model before citing a p-value.
- The provided Claude EDA panel's CPV interval description says bootstrap over registration and show-up rates, but the supplied loader does not include the bootstrap code or seed. Its exact interval method is therefore not independently reproducible from that script alone. Keep it descriptive until the generating code is supplied.

## What the app/report should communicate

1. Put metric definitions and denominators in the UI: `attendee / all registrations` and `confirmed attendee / latest-confirmed registrants` are separate rates.
2. Keep source facts, editable scenario assumptions, and external research in separate visual styles/fields. A user-edited capacity is a scenario constraint, not a discovered source fact.
3. Lead with one decision: randomize one 24-hour logistics reminder against business-as-usual, using unique verified external attendance as the primary outcome. State the sample size, confidence interval, capacity gate, guardrails, and stop/scale rule before launch.
4. Report uncertainty honestly: effect size + interval; don't present a small p-value as causality. One synthetic event is a historical diagnostic, not a market benchmark.
5. The APM assignment's own scoring criteria control: ambition (20%), creativity/prioritization (20%), experimentation/adaptability (15%), dashboard/management (20%), AI analyst utility (20%), and ownership (5%). External case-writing guidance can inform clarity and trade-offs, but cannot substitute for that rubric. The product should make the experiment and changing-assumption workflow demonstrable before any slides are built.

## Case-competition guidance reviewed

- HBS BAHM competition's published criteria assign weight to written analysis, feasibility, presentation and Q&A; its analysis criteria include research, problem framing, analysis and risks/uncertainty: [official rules](https://www.hbs.edu/healthcare/Documents/UCDBAHMCaseCompetitionRulesandReg%20initial%20web%20teaser%20%20docx.pdf).
- HBS New Venture Competition criteria emphasize customer value, market/differentiation, economics, go-to-market and team: [official judging criteria](https://www.hbs.edu/newventurecompetition/business-track/judging).
- IIM Calcutta's published case-writing criteria emphasize a clear decision dilemma and timeframe, contextual constraints, higher-order analysis, multiple/integrative solutions, trade-offs, and concise relevant exhibits: [judging criteria](https://www.iimcal.ac.in/faculty/centers-of-excellence/centre-for-development-environment-policy/case-writing-compitition), [style guide](https://stafflive.iimcal.ac.in/carbon-transition-and-business-2022-global-case-writing-competition-style-guide).
- Stanford GSB's public presentation advice emphasizes audience-centered structure and practice; it is presentation guidance, not a universal case competition scoring rubric: [GSB guidance](https://www.gsb.stanford.edu/insights/matt-abrahams-tips-techniques-more-confident-compelling-presentations).
- FMS Delhi's public site confirms student participation in case competitions but I did not find a general official judging rubric. Do not attribute a universal rubric to FMS: [FMS corporate competitions](https://www.fms.edu/corporate-relations/corporate-competitions).
