#!/usr/bin/env python
# SPDX-License-Identifier: MIT
"""
Build the CO2 price tables of the future model years: a price path only where a source predicts one.

    python config-pypsa-earth/scripts/build_co2_pathway.py [--check]

writes config-pypsa-earth/calibration/<year>/co2_prices.csv for 2025, 2030, ..., 2050
    country, price, source      price in USD2024/tCO2; `country` is a country code or the GADM level-1 id of a state
and config-pypsa-earth/calibration/co2_price_pathway.csv
    scheme, key, name, year, price      the paths behind them (model doc, table of the section "CO2 Prices")

The base is calibration/2024/co2_prices.csv (the prices of the calibrated 2024 runs, not touched). Every key keeps
its 2024 value in every year unless it is a member of a scheme of data/co2_prices/ (co2_price_outlook.csv = the
anchors and programme rules as published, co2_price_members.csv = who is in a scheme; both files explain their
columns and sources):

    price(key, y) = linear between the key's 2024 value and the scheme's anchors, in USD2024;
                    held after the last anchor; the 2024 value before the scheme's `start` year

A scheme whose members are states (GADM ids) adds rows for those states; the rest of the country keeps the
country's row. tables.smk turns the state rows into rows per bus of a run (scripts/build_co2_prices.py).
Decided 2026-12-06 (README "CO2 prices per horizon"): no price where none is predicted (India, Brazil, the US
outside California, Washington and the RGGI states).

`--check` prints the table and writes nothing. A file is rewritten only when its content changes (a rewritten table
would make Snakemake re-run every horizon that reads it).
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.dirname(HERE)
CAL = os.path.join(CFG, "calibration")
OUTLOOK = os.path.join(CFG, "data", "co2_prices", "co2_price_outlook.csv")
MEMBERS = os.path.join(CFG, "data", "co2_prices", "co2_price_members.csv")

BASE = 2024
YEARS = [2025, 2030, 2035, 2040, 2045, 2050]
INFLATION = 0.02            # ASSUMPTION: nominal values of later years -> 2024 dollars
USD_PER = {"USD": 1.0,
           "SGD": 18.4 / 25.0}   # as the 2024 table (calibration/co2_prices_2024.csv: 25 SGD/t = 18.4 USD2024/t)
TONNES_PER = {"t": 1.0, "short ton": 0.90718474}
SOURCES = {"iea": "IEA GEC Model Documentation 2025, Table 2.4, Stated Policies",
           "nccs": "Singapore carbon tax (NCCS): 45 SGD in 2026-27, lower end of 50-80 SGD by 2030",
           "carb": "California Auction Reserve Price (CARB): 27.94 USD in 2026, +5 % per year above inflation to 2045",
           "rggi": "RGGI Cost Containment Reserve, first trigger (RGGI Inc.): 19.50 USD/short ton in 2027, +7 % per year to 2037"}
# rows of --check: label, key
ARCHETYPES = [("North-West Europe (DE)", "DE"), ("United Kingdom", "GB"), ("China", "CN"), ("Singapore", "SG"),
              ("California, Washington", "US.5_1"), ("RGGI states", "US.33_1"), ("rest of the US", "US"),
              ("India", "IN"), ("Brazil", "BR"), ("Japan", "JP"), ("Korea", "KR"), ("Canada", "CA")]


def usd2024(value, unit, year):
    """A published value of `year` in USD2024 per tonne."""
    if unit == "USD2024/t":
        return float(value)
    currency, per = unit.split("/")
    return float(value) * USD_PER[currency] / TONNES_PER[per] / (1 + INFLATION) ** (year - BASE)


def anchors(rows):
    """{year: USD2024/t} of a scheme: its published anchors and every year of a programme rule."""
    out = {}
    for r in rows.itertuples():
        if pd.isna(r.growth):
            out[int(r.year)] = usd2024(r.value, r.unit, int(r.year))
            continue
        for y in range(int(r.year), int(r.until) + 1):
            n = y - int(r.year)
            if r.growth_basis == "real":
                out[y] = usd2024(r.value, r.unit, int(r.year)) * (1 + r.growth) ** n
            elif r.growth_basis == "nominal":
                out[y] = usd2024(r.value * (1 + r.growth) ** n, r.unit, y)
            else:
                raise ValueError(f"{r.scheme}: growth_basis must be real or nominal, not {r.growth_basis!r}")
    return out


def path(base_value, points, start, years):
    """Price of a key in `years`: its 2024 value before `start`, else linear through 2024 and the anchors, held after."""
    xs = [BASE] + sorted(points)
    ys = [base_value] + [points[y] for y in sorted(points)]
    return {y: (base_value if start and y < start else float(np.interp(y, xs, ys))) for y in years}


def build():
    base = pd.read_csv(os.path.join(CAL, str(BASE), "co2_prices.csv"), comment="#", keep_default_na=False)
    base["price"] = base.price.astype(float)
    outlook = pd.read_csv(OUTLOOK, comment="#")
    members = pd.read_csv(MEMBERS, comment="#", keep_default_na=False)
    unknown = sorted(set(outlook.scheme) ^ set(members.scheme))
    if unknown:
        raise ValueError(f"schemes in only one of the two tables of data/co2_prices: {unknown}")
    value_2024 = base.set_index("country").price
    long = []
    for scheme, rows in outlook.groupby("scheme", sort=False):
        pts = anchors(rows)
        start = int(rows.start.dropna().iloc[0]) if rows.start.notna().any() else None
        source = SOURCES[rows.source.iloc[0]]
        for m in members[members.scheme == scheme].itertuples():
            country = m.key.split(".")[0]
            if country not in value_2024.index:
                raise ValueError(f"{scheme}: {m.key} has no row in calibration/{BASE}/co2_prices.csv")
            state = "." in m.key
            if not state and m.key not in value_2024.index:
                raise ValueError(f"{scheme}: {m.key} has no row in calibration/{BASE}/co2_prices.csv")
            for y, p in path(value_2024[country], pts, start, YEARS).items():
                if state and start and y < start:
                    continue    # before its start a state has no row of its own
                long.append(dict(scheme=scheme, key=m.key, name=m.name, year=y, price=round(p, 1), source=source))
    long = pd.DataFrame(long)
    dup = long[long.duplicated(["key", "year"])]
    if len(dup):
        raise ValueError(f"keys in more than one scheme: {sorted(set(dup.key))}")
    tables = {}
    for y in YEARS:
        of_year = long[long.year == y].set_index("key")
        t = base[["country", "price", "source"]].copy()
        hit = t.country.isin(of_year.index)
        t.loc[hit, "price"] = t.loc[hit, "country"].map(of_year.price)
        t.loc[hit, "source"] = t.loc[hit, "country"].map(of_year.source)
        t.loc[~hit, "source"] = [f"2024 value held (no predicted price path): {s}" for s in t.loc[~hit, "source"]]
        states = of_year[~of_year.index.isin(t.country)]
        states = pd.DataFrame({"country": states.index, "price": states.price.values,
                               "source": [f"{n}: {s}" for n, s in zip(states.name, states.source)]})
        tables[y] = pd.concat([t, states], ignore_index=True)
    return base, long, tables


def write(path_, text):
    if os.path.exists(path_) and open(path_).read() == text:
        return False
    os.makedirs(os.path.dirname(path_), exist_ok=True)
    with open(path_, "w") as f:
        f.write(text)
    return True


def check(base, tables):
    value_2024 = base.set_index("country").price
    rows = []
    for label, key in ARCHETYPES:
        country = key.split(".")[0]
        row = {"": label, BASE: value_2024.get(country, 0.0)}
        for y, t in tables.items():
            p = t.set_index("country").price
            row[y] = p.get(key, p.get(country, 0.0))
        rows.append(row)
    print(pd.DataFrame(rows).set_index("").round(1).to_string())
    listed = set(pd.read_csv(MEMBERS, comment="#", keep_default_na=False).key)
    for y, t in tables.items():
        other = t[~t.country.isin(listed)].set_index("country").price
        diff = other[(other - value_2024.reindex(other.index)).abs() > 1e-9]
        assert diff.empty, f"{y}: keys outside every scheme must keep their 2024 value: {list(diff.index)}"
    print("every key outside the schemes keeps its 2024 value in every year")


def main():
    base, long, tables = build()
    check(base, tables)
    if "--check" in sys.argv[1:]:
        return
    header = ("# CO2 prices of the planning horizon {y}, USD2024/tCO2 (scripts/build_co2_pathway.py from\n"
              "# calibration/2024/co2_prices.csv and data/co2_prices/; README \"CO2 prices per horizon\")\n"
              "# country = a country code, or the GADM level-1 id of a state whose plants have a price of their own\n")
    for y, t in tables.items():
        f = os.path.join(CAL, str(y), "co2_prices.csv")
        print(("wrote " if write(f, header.format(y=y) + t.to_csv(index=False)) else "unchanged ") + os.path.relpath(f, CFG))
    f = os.path.join(CAL, "co2_price_pathway.csv")
    print(("wrote " if write(f, long.drop(columns="source").to_csv(index=False)) else "unchanged ") + os.path.relpath(f, CFG))


if __name__ == "__main__":
    main()
