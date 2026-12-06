"""Table of the CO2 prices per planning horizon (section CO2 Prices).

build/co2_prices.tex: one row per group of countries or states with a price path, one for the rest; the base year
2024 and the planning horizons 2030 to 2050, USD2024 per tonne. Reads calibration/<year>/co2_prices.csv, the tables
the model itself reads (scripts/build_co2_pathway.py).

Standalone (from config-pypsa-earth/model-doc):
    ../../models/priam-myopic/.pixi/envs/default/bin/python scripts/table_co2_prices.py
"""

import argparse
from pathlib import Path

import pandas as pd

TOP = Path(__file__).resolve().parents[1]
STUDY = TOP.parent
YEARS = [2024, 2030, 2035, 2040, 2045, 2050]
# label, key of the tables (a country code or a state's GADM id), source; None = a gap between blocks
ROWS = [("EU ETS countries, Switzerland", "DE", "IEA"), ("United Kingdom", "GB", "IEA"), ("China", "CN", "IEA"),
        ("Singapore", "SG", "carbon tax"), None,
        ("California, Washington", "US.5_1", "price floor"), ("RGGI states", "US.33_1", "reserve trigger"),
        ("Rest of the United States", "US", "--"), None,
        ("India", "IN", "--"), ("Brazil", "BR", "--"), None,
        ("Japan", "JP", "IEA"), ("Korea", "KR", "IEA"), ("Canada", "CA", "IEA")]


def main():
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("--calibration", default=STUDY / "calibration")
    p.add_argument("--out", default=TOP / "build/co2_prices.tex")
    if "snakemake" in globals():
        a = p.parse_args(["--calibration", snakemake.params.calibration, "--out", snakemake.output[0]])
    else:
        a = p.parse_args()

    price = {y: pd.read_csv(Path(a.calibration) / str(y) / "co2_prices.csv", comment="#", keep_default_na=False)
             .set_index("country").price.astype(float) for y in YEARS}

    def value(key, y):
        t = price[y]
        v = t.get(key, t.get(key.split(".")[0], 0.0))    # a state without a row has its country's price
        return "0" if v == 0 else f"{v:.0f}"

    lines = [r"\begin{tabular}{@{}lrrrrrrl@{}}", r"\toprule",
             " & ".join(["", *map(str, YEARS), "Path from"]) + r" \\", r"\midrule"]
    for row in ROWS:
        if row is None:
            lines.append(r"\addlinespace")
            continue
        label, key, source = row
        lines.append(" & ".join([label, *(value(key, y) for y in YEARS), source]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines) + "\n")
    print(f"{len([r for r in ROWS if r])} rows -> {a.out}")


if __name__ == "__main__" or "snakemake" in globals():
    main()
