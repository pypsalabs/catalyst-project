#!/usr/bin/env python
# SPDX-License-Identifier: MIT
"""
CO2 price table of a run for a planning horizon, with the prices of states as prices per clustered bus: the table
statistics/co2_prices_<horizon>.csv of a run whose country has states with a price of their own (tables.smk rule
catalyst_co2_prices; fork option co2: horizon_prices).

    cd models/pypsa-earth && pixi run python ../../config-pypsa-earth/scripts/build_co2_prices.py --run USW --year 2030 [--out f.csv]
    ... --table ../../config-pypsa-earth/calibration/2030/co2_prices.csv --simplified networks/USW/elec_s.nc \
        --busmap resources/USW/bus_regions/busmap_elec_s_20.csv --gadm resources/USW/shapes/gadm_shapes.geojson --out ...

The table of a year (calibration/<year>/co2_prices.csv, scripts/build_co2_pathway.py) has a row per country and,
for the US, rows for the states with a carbon price (key = GADM level-1 id). A clustered bus is not inside one
state, so, as for the market zones (scripts/build_market_zones.py, whose bus and GADM functions are used here):
  1. every bus of the simplified network gets the GADM unit that contains it; its own price is that of its state
     where the state has a row, else that of its country;
  2. the mean load of the simplified buses is summed per cluster and price key (state with a row, or country);
  3. the cluster takes the price of the key with the largest sum.
Output: the country rows of the table unchanged, plus one row per clustered bus whose price differs from its
country's (columns country, bus, price, source); the fork prices a bus by its own row where there is one.

The report says how good this is: the load in clusters that hold parts with another price than the cluster got,
and per state with a price the share of its load that carries the price.
The plants of a cluster all get the cluster's price, wherever in the cluster they stand.
"""
import argparse
import glob
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_market_zones import simplified_buses, unit_of_buses  # noqa: E402

CAL = os.path.join(os.path.dirname(HERE), "calibration")


def build(table, simplified, busmap, gadm):
    t = pd.read_csv(table, comment="#", keep_default_na=False)
    t["price"] = t.price.astype(float)
    states = t[t.country.str.contains(".", regex=False)].set_index("country")
    countries = t[~t.country.str.contains(".", regex=False)]
    by_country = countries.set_index("country").price

    b = simplified_buses(simplified)
    clusters = pd.read_csv(busmap, index_col=0, dtype=str).squeeze("columns")
    clusters.index = clusters.index.astype(str)
    b["cluster"] = clusters.reindex(b.index)
    b = b[b.cluster.notna()]
    b["unit"] = unit_of_buses(b, gadm)
    b["key"] = b.unit.where(b.unit.isin(states.index), b.country)
    b["own_price"] = b.key.map(states.price).fillna(b.country.map(by_country)).fillna(by_country.get("*", 0.0))

    load = b.groupby(["cluster", "key"]).load.sum().unstack(fill_value=0.0)
    count = b.groupby(["cluster", "key"]).size().unstack(fill_value=0)
    weight = load.where(load.sum(axis=1) > 0, count, axis=0)
    out = pd.DataFrame({"key": weight.idxmax(axis=1)})
    out["country"] = b.groupby("cluster").country.first()
    out["price"] = out.key.map(states.price).fillna(out.country.map(by_country)).fillna(by_country.get("*", 0.0))
    out["load_mw"] = load.sum(axis=1)
    # load of the cluster whose own price is not the price the cluster got
    other = (b.own_price != b.cluster.map(out.price))
    out["load_other_price_mw"] = b.load.where(other, 0.0).groupby(b.cluster).sum()
    out.index.name = "bus"
    # per state with a price: its load, and the part of it in clusters that carry the state's price
    b["at_own_price"] = ~other
    in_state = b[b.unit.isin(states.index)]
    coverage = pd.DataFrame({"load_mw": in_state.groupby("unit").load.sum(),
                             "at_own_price_mw": in_state.load.where(in_state.at_own_price, 0.0).groupby(in_state.unit).sum()})
    return countries, states, out, coverage


def table_of_run(countries, states, out):
    """The run's table: country rows, and a row per bus priced differently from its country."""
    by_country = countries.set_index("country").price
    own = out[(out.price - out.country.map(by_country).fillna(by_country.get("*", 0.0))).abs() > 1e-9]
    buses = pd.DataFrame({"country": own.country.values, "bus": own.index, "price": own.price.values,
                          "source": [f"bus in {states.source.get(k, k)}" for k in own.key]})
    return pd.concat([countries.assign(bus="")[["country", "bus", "price", "source"]], buses], ignore_index=True)


def report(run, year, states, out, coverage):
    total = out.load_mw.sum()
    priced = out[out.key.isin(states.index)]
    print(f"{run} {year}: {len(priced)} of {len(out)} clustered buses carry a state's price "
          f"({priced.load_mw.sum() / total:.1%} of load); {out.load_other_price_mw.sum() / total:.1%} of load lies in a "
          f"cluster that got another price than its own state's")
    name = states.source.str.split(":").str[0]
    print("   load of each state with a price, and the share of it that carries the price: "
          + ", ".join(f"{name[k]} {r.load_mw / 1e3:.1f} GW ({r.at_own_price_mw / r.load_mw:.0%})" if r.load_mw else f"{name[k]} no load"
                      for k, r in coverage.sort_values("load_mw", ascending=False).iterrows()))
    mixed = out[out.load_other_price_mw > 0.05 * out.load_mw].sort_values("load_other_price_mw", ascending=False)
    if len(mixed):
        print("   clusters with more than 5 % of their load at another price: "
              + ", ".join(f"{k} -> {r.key} at {r.price:.1f} ({r.load_other_price_mw / r.load_mw:.0%} other)" for k, r in mixed.iterrows()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--run", help="run name: the standard paths of networks/<run>/ and resources/<run>/ (cwd = fork root)")
    p.add_argument("--year", help="planning horizon: the table calibration/<year>/co2_prices.csv")
    p.add_argument("--table"); p.add_argument("--simplified"); p.add_argument("--busmap"); p.add_argument("--gadm")
    p.add_argument("--out")
    a = p.parse_args()
    if a.year and not a.table:
        a.table = os.path.join(CAL, a.year, "co2_prices.csv")
    if a.run:
        a.simplified = a.simplified or f"networks/{a.run}/elec_s.nc"
        a.gadm = a.gadm or f"resources/{a.run}/shapes/gadm_shapes.geojson"
        if not a.busmap:
            found = sorted(glob.glob(f"resources/{a.run}/bus_regions/busmap_elec_s_[0-9]*.csv"))
            if len(found) != 1:
                sys.exit(f"--busmap needed: {len(found)} clustered busmaps in resources/{a.run}/bus_regions/")
            a.busmap = found[0]
    if not (a.table and a.simplified and a.busmap and a.gadm):
        p.error("--table or --year, and --run or --simplified, --busmap and --gadm")
    countries, states, out, coverage = build(a.table, a.simplified, a.busmap, a.gadm)
    report(a.run or os.path.basename(os.path.dirname(a.simplified)), a.year or os.path.basename(os.path.dirname(a.table)),
           states, out, coverage)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        table_of_run(countries, states, out).to_csv(a.out, index=False)
