"""Recreate the Bengaluru college-density and audience-proxy figures."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent

# Official AISHE 2023-24 report, district college counts, Figure/Box 2.
# Bengaluru Urban is 1,148; comparator districts are copied from the same table.
districts = [
    ("Bengaluru Urban", 1148), ("Jaipur", 742), ("Pune", 517),
    ("Hyderabad", 465), ("Prayagraj", 408),
]

# AISHE 2023-24-derived Bengaluru Urban profile in the cited DRHP (source note:
# AISHE 2023-24 Excel database, as of Aug 2025). Values are rounded.
total_enrolment = 800_000
private_enrolment = 600_000
five_cluster_share_private = 0.579
attendance_goal = 2_200
cluster_proxy = round(private_enrolment * five_cluster_share_private)

with (OUT / "market_city_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["district", "AISHE_2023_24_colleges", "source"])
    w.writerows([[n, count, "AISHE 2023-24 Final Report, Box 2"] for n, count in districts])

with (OUT / "market_sizing_inputs.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["metric", "value", "unit", "source_or_formula", "interpretation"])
    w.writerow(["Bengaluru Urban total HE enrolment", total_enrolment, "students, rounded", "AISHE-derived district profile; 2023-24 database, as of Aug 2025", "Broad denominator, not eligible/reachable audience"])
    w.writerow(["Bengaluru Urban private HE enrolment", private_enrolment, "students, rounded", "AISHE-derived district profile; 2023-24 database, as of Aug 2025", "Broad private-HEI denominator"])
    w.writerow(["Share in five private HEI clusters", five_cluster_share_private, "proportion", "AISHE-derived district profile", "Geographic concentration, not event demand"])
    w.writerow(["Five-cluster private enrolment proxy", cluster_proxy, "students, approximate", "600,000 x 57.9%", "Proxy market only; eligibility/reach not known"])
    w.writerow(["Attendance goal share of total HE enrolment", attendance_goal / total_enrolment, "proportion", "2,200 / 800,000", "Scale check only"])
    w.writerow(["Attendance goal share of private HE enrolment", attendance_goal / private_enrolment, "proportion", "2,200 / 600,000", "Scale check only"])
    w.writerow(["Attendance goal share of five-cluster proxy", attendance_goal / cluster_proxy, "proportion", "2,200 / 347,400", "Scale check only; not forecast"])

plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
fig, axs = plt.subplots(1, 2, figsize=(12, 5.1), gridspec_kw={"width_ratios": [1.15, 1]})
names, counts = zip(*districts)
axs[0].barh(names[::-1], counts[::-1], color=["#b6c7bd"] * 4 + ["#2f8464"])
axs[0].set_xlabel("College count")
axs[0].set_title("AISHE 2023-24 district college counts", loc="left", weight="bold")
for y, value in enumerate(counts[::-1]):
    axs[0].text(value + 15, y, f"{value:,}", va="center", fontsize=9)
axs[0].set_xlim(0, 1300)
axs[0].grid(axis="x", alpha=.18)

bars = axs[1].bar(["Total HE\nenrolment", "Private HE\nenrolment", "5-cluster private\nenrolment proxy", "2,200 goal"],
                  [total_enrolment, private_enrolment, cluster_proxy, attendance_goal],
                  color=["#b6c7bd", "#88b29a", "#2f8464", "#d79451"])
axs[1].set_ylabel("People / enrolments")
axs[1].set_title("Bengaluru audience denominators", loc="left", weight="bold")
axs[1].grid(axis="y", alpha=.18)
axs[1].tick_params(axis="x", labelsize=8)
for bar, val in zip(bars, [total_enrolment, private_enrolment, cluster_proxy, attendance_goal]):
    axs[1].text(bar.get_x() + bar.get_width()/2, val + 12_000, f"{val:,}", ha="center", fontsize=9)
axs[1].set_ylim(0, 900_000)
fig.text(.01, .01, "Enrollment counts are rounded and AISHE-derived. The five-cluster figure is a geographic proxy, not an addressable or forecast attendance market.", fontsize=8, color="#59645f")
fig.tight_layout(rect=(0, .06, 1, 1))
fig.savefig(OUT / "bengaluru_market_proxy.png", dpi=180)
plt.close(fig)
