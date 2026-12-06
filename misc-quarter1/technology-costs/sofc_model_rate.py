"""Solid oxide fuel cell: the evidence the model's learning rate is argued from (build/sofc_model_rate.csv).

The fit of this workflow (build/learning/sofc.json) gives 30 % per doubling on Bloom Energy's product cost: one
firm, 8 points, 2.5 doublings, a manufacturing cost. The model (technology_assumptions.csv, rows sofc / sofc-cc)
applies its rate to a price and lets the result decide what is built, so the rate is set lower than the fit
(decided 2026-12-04). This script computes the numbers that decision is argued from; nothing here is fitted anew.

  A  the Bloom estimate by the method of Way et al. 2022 (Wright's law in first differences): rate and interval
  B  that estimate weighed by precision against the rate of one comparable technology at a time:
       exponent = (w1 b1 + w2 b2) / (w1 + w2), w = 1 / se^2. The standard errors are those of each fit; they do not
       contain how well a rate transfers from one technology to another, so the comparison classes are kept apart
  C  the rate implied by Bloom's prices: the capital cost quoted about 2014-2016 (Wei, Smith & Sohn 2016) against the
       product billings per kW of 2020. Two points from two sources, nominal dollars: a check, not a fit. The
       cumulative capacity the quote belongs to is not known, so the result is a range
  D  the cumulative capacity at which a rate brings the model's CAPEX down to NETL's mature 650 MW plant, and the
       rate that reaches it at a given capacity. The capture adder of the row sofc-cc does not learn (CSV: second
       component at rate 0, decided 2026-12-05), so the rate works on the fuel cell part of that row alone

Run standalone:  python sofc_model_rate.py
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats

if "snakemake" in globals():
    _HERE = Path(snakemake.input.config).resolve().parent
    CFG = snakemake.config
    IN_FIT, IN_PUB = Path(snakemake.input.fit), Path(snakemake.input.published)
    IN_ASSUMPTIONS = Path(snakemake.input.assumptions)
    OUT = Path(snakemake.output[0])
else:
    _HERE = Path(__file__).resolve().parent
    CFG = yaml.safe_load((_HERE / "config.yaml").read_text())
    IN_FIT = _HERE / "build" / "learning" / "sofc.json"
    IN_PUB = _HERE / "data" / "learning" / "schmidt2018_published.csv"
    IN_ASSUMPTIONS = (_HERE / CFG["learning"]["assumptions_csv"]).resolve()
    OUT = _HERE / "build" / "sofc_model_rate.csv"

# --- figures taken from the literature (everything else is read from this workflow's files) -------------------
# Way, Mealy & Farmer, INET Oxford working paper 2021-01, Table S18 (also the parameters of Way et al. 2022, Joule):
# PEM electrolysers, the nearest technology they forecast; they have no fuel cell series
WAY_PEM = {"omega": 0.194, "se": 0.090}
# Wei, Smith & Sohn, LBNL working paper July 2016 (Applied Energy 191, 2017): "Bloom currently quotes capital costs of
# $7000-8000 per kW"; the California incentive data it analyses end at about 100 MW of cumulative volume (database
# accessed February 2014). The latest the quote can refer to is the paper's date, i.e. Bloom's fleet of end 2016
QUOTE_USD_KW = (7000.0, 8000.0)
QUOTE_MW_LOW = 100.0
# Bloom Energy 10-K for FY2020, key operating metrics: product billings per kW accepted, the last year reported;
# the model's start value (meeting of 2026-09-30)
BILLED_2020_USD_KW, BILLED_YEAR = 4100.0, 2020
# NETL (2022) DOE/NETL-2022-3259, total overnight cost of the 650 MW reference plant without / with capture, USD2018,
# and the US CPI factor 2018 -> 2024 used for the capture adder of the sofc-cc row
NETL_USD2018_KW = {"sofc": 1116.0, "sofc-cc": 1627.0}
CPI_2018_2024 = 1.249
MATURE_AT_GW = (50.0, 100.0, 300.0)


def lr(b):
    """Learning rate per doubling of an experience exponent."""
    return 1.0 - 2.0 ** (-b)


def combine(b1, se1, b2, se2):
    w1, w2 = 1.0 / se1 ** 2, 1.0 / se2 ** 2
    return (w1 * b1 + w2 * b2) / (w1 + w2), (w1 + w2) ** -0.5


comp = json.loads(IN_FIT.read_text())["components"][0]
fd = comp["first_difference"]                       # Bloom product cost, the fitted series
jp = next(s for s in comp["secondary"] if s["series"] == "enefarm-sofc")["first_difference"]
pub = pd.read_csv(IN_PUB)
sch = pub[pub.series.str.contains("fuel-cells-residential") & (pub.component == "plant")].iloc[0]
ta = pd.read_csv(IN_ASSUMPTIONS, dtype=str, keep_default_na=False).set_index("technology")
points = {p["year"]: p["z"] for p in comp["points"] if p["series"] == "bloom-product-cost"}   # GW at year end
rows = []
add = lambda arg, item, value, unit, note="": rows.append(dict(argument=arg, item=item, value=value, unit=unit, note=note))

# A. Way's method on the Bloom series
b, se, m = fd["omega"], fd["sigma_omega"], fd["m"]
t = stats.t.ppf(0.975, m - 1)
add("A", "Bloom product cost, first differences: exponent", b, "-", f"standard error {se:.3f}, {m} steps")
add("A", "Bloom product cost, first differences: rate", lr(b), "per doubling")
add("A", "95 % interval, low", lr(b - t * se), "per doubling", f"Student t, {m - 1} degrees of freedom")
add("A", "95 % interval, high", lr(b + t * se), "per doubling", f"Student t, {m - 1} degrees of freedom")
add("A", "95 % interval, low (normal)", lr(b - 1.96 * se), "per doubling", "normal approximation")
add("A", "95 % interval, high (normal)", lr(b + 1.96 * se), "per doubling", "normal approximation")

# B. weighed against one comparable technology at a time
for name, b2, se2, note in [
        ("residential fuel cells, Japan (Schmidt et al., published)", float(sch.b), float(sch.sigma), str(sch.ER)),
        ("PEM electrolysers (Way et al., Table S18)", WAY_PEM["omega"], WAY_PEM["se"], ""),
        ("residential solid oxide units, Japan (own fit, first differences)", jp["omega"], jp["sigma_omega"], "")]:
    bc, sec = combine(b, se, b2, se2)
    add("B", f"{name}: its rate", lr(b2), "per doubling", f"exponent {b2:.3f} +- {se2:.3f} {note}".strip())
    add("B", f"{name}: combined with Bloom", lr(bc), "per doubling",
        f"exponent {bc:.3f} +- {sec:.3f}; 95 % {lr(bc - 1.96 * sec):.3f} to {lr(bc + 1.96 * sec):.3f}")

# C. the rate prices showed
z1 = points[BILLED_YEAR] * 1e3                      # MW at the end of the billing year
z0_high = min(points.values()) * 1e3                # Bloom's fleet at the end of the first year of the series (2016)
for quote in QUOTE_USD_KW:
    for z0, what in ((QUOTE_MW_LOW, "California volume, about 2014"), (z0_high, f"Bloom's fleet, end {min(points)}")):
        d = np.log2(z1 / z0)
        add("C", f"quote {quote:,.0f} USD/kW at {z0:,.0f} MW -> {BILLED_2020_USD_KW:,.0f} billed at {z1:,.0f} MW",
            1.0 - (BILLED_2020_USD_KW / quote) ** (1.0 / d), "per doubling", f"{what}; {d:.2f} doublings, nominal USD")

# D. NETL's mature plant
model_rate = float(ta.at["sofc", "learning_rate"])
q0 = float(ta.at["sofc", "existing_gw"] or 0) + float(ta.at["sofc", "pipeline_gw"] or 0)
fit_rate = comp["level"]["lr"]
for tech in ("sofc", "sofc-cc"):
    capex, mature = float(ta.at[tech, "capex_power_usd_kw"]), NETL_USD2018_KW[tech] * CPI_2018_2024
    # the part of the CAPEX that does not learn (CSV: a second component at rate 0, the capture adder of sofc-cc,
    # decided 2026-12-05); the rate works on the rest, so the fixed part is taken off both sides
    fixed = capex * float(ta.at[tech, "capex_share_2"] or 0) if float(ta.at[tech, "learning_rate_2"] or 0) == 0 else 0.0
    add("D", f"{tech}: NETL mature plant", mature, "USD2024/kW", f"model CAPEX {capex:,.0f} at {q0:g} GW")
    if fixed:
        add("D", f"{tech}: part of the CAPEX that does not learn", fixed, "USD2024/kW",
            f"{ta.at[tech, 'learning_on_2']}, {fixed / capex:.1%} of the CAPEX; NETL's difference is {mature - NETL_USD2018_KW['sofc'] * CPI_2018_2024:,.0f}")
    for label, r in (("fit", fit_rate), ("model", model_rate)):
        d = np.log((mature - fixed) / (capex - fixed)) / np.log(1.0 - r)
        add("D", f"{tech}: reached with the {label} rate ({r:.1%})", q0 * 2 ** d, "GW cumulative", f"{d:.2f} doublings")
    for gw in MATURE_AT_GW:
        add("D", f"{tech}: rate that reaches it at {gw:g} GW",
            1.0 - ((mature - fixed) / (capex - fixed)) ** (1.0 / np.log2(gw / q0)), "per doubling")

out = pd.DataFrame(rows)
OUT.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT, index=False, float_format="%.4g")
with pd.option_context("display.width", 250, "display.max_colwidth", 95, "display.float_format", "{:.4g}".format):
    print(out.to_string(index=False))
print("->", OUT, file=sys.stderr)
