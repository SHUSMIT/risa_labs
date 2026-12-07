# City and addressable-audience research note

## Decision

Choose **Bengaluru Urban** for the assignment's city choice. This is supported by a measurable higher-education supply concentration, not an assumption about festival affinity: AISHE's 2023-24 report lists 1,148 colleges in Bengaluru Urban, the highest Indian district count, compared with Jaipur 742, Pune 517, and Hyderabad 465. Karnataka also has college density 69 per lakh population aged 18-23, compared with the national density of 32. These figures support a large partner-distribution surface. They do not show how many students are reachable or will attend.

The exact district comparison is reproduced in `market_city_comparison.csv`; source is the Government of India's [AISHE 2023-24 final report, Box 2 and section 2.1.2.2](https://cdnbbsr.s3waas.gov.in/s392049debbe566ca5782a3045cf300a3c/uploads/2026/07/202607131602421770.pdf). The [Ministry release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=6) says 2023-24 survey data are uploaded by HEIs and participation is voluntary, with more than 90% participation. The official report itself says data accuracy is the responsibility of institutional nodal officers and that the Ministry applies validation/scrutiny checks.

## Audience denominator bridge

An AISHE-derived Bengaluru district profile in a publicly filed prospectus reports the following from the AISHE 2023-24 Excel database (as of August 2025): approximately 0.8 million total higher-education enrolments in the district; approximately 0.6 million in private HEIs; five major private-HEI clusters containing 57.9% of private enrolment. The cited profile is a secondary source; AISHE is named as the underlying data source. [Profile and footnote/source date](https://nsearchives.nseindia.com/corporate/Registration_29092025062424_ProjectScholarspaceConsolidatedDRHP.pdf).

Calculations from its rounded values:

| Denominator | Calculation | Share represented by 2,200 attendance goal | What it means |
|---|---:|---:|---|
| Total district HE enrolment, approx. 800,000 | 2,200 / 800,000 | 0.275% | Scale check only |
| Private HE enrolment, approx. 600,000 | 2,200 / 600,000 | 0.367% | Broad institution segment |
| Private HE enrolment in five clusters | 600,000 x 57.9% = approx. 347,400; 2,200 / 347,400 | 0.633% | Geographic concentration proxy |

These are **TAM-like enrollment denominators**, not the true total addressable market (TAM), serviceable available market (SAM), or serviceable obtainable market (SOM) for this event. They include students of unknown age, eligibility, schedule, preferences, ability to travel, and willingness to attend. The five-cluster estimate compounds rounding and a profile's cluster-share statistic. Do not label 347,400 as prospective attendees. The 2,200 is a planning target, not a forecast or evidence-backed market share target.

## Why not claim more

The assignment's historical workbook is fictional and has no venue city. Its first-touch conversion and attendance rates cannot be interpreted as Bengaluru market rates. The workbook also provides no event radius, institution-level enrollment, event calendar, permissioned distribution access, competing event dates, venue capacity, or ticket economics. Before a real budget commitment, build an institution roster from current AISHE directories, match each participating college to the event's travel-time catchment and eligible student cohort, then obtain permissioned channel reach and calendar/capacity constraints.

The official AISHE 2023-24 report does not publish district enrollment in the city-comparison section; the district enrollment values above therefore remain a secondary AISHE-derived summary. The current report does verify the city ranking by college count and Karnataka density. Raw inputs and derived percentages are in `market_sizing_inputs.csv`; `market_research.py` recreates the CSVs and chart.

![Bengaluru market proxy and college comparison](bengaluru_market_proxy.png)
