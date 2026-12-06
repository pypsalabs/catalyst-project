# Deferred refactors of the fork (do in one sweep, not piecemeal)

Changes that are known to be needed but too cumbersome to do one at a time. Collect them here and do them together,
ideally in the same sweep as a full model rerun (see "Why one sweep" in the entries). Add an entry when you find
another one; do not fix a single item on its own.

Pointer to this file: `CLAUDE.md` (Conventions), so every agent session in this repo sees it.

## Open items

Add new items here (problem, target, what has to change with it, why it belongs in a sweep), and put anything an item
leaves undecided under "Questions to ask before a sweep is planned".

Items N to Q (added 2026-12-04; K, L, M and O are done, see below; N and N2 are postponed, see their notes) are the next steps of the results page (Catalyst Results, tab "Next steps"; source
`models/pypsa-earth/results/z3-1126/figures/workflow/build_next.py`), in the order they are to be worked on. Two
points of that tab are not repeated here: the rest of the world (already in the model as the ten group runs) and
the transmission grid (items F, G, H). They are modelling steps, not only refactors of the fork, and come before
the older items A to J.

### N. Fuel cells with carbon capture are not 100 % clean (noted 2026-12-04)

**Problem.** `sofc-cc` has a capture rate of 0.978, so 2.2 % of the gas CO₂ is emitted, but `overlay.cfe.yaml`
lists it under `clean_carriers` (marked ASSUMPTION): its output counts fully towards the buyers' 24/7 CFE score and
the grid's clean share.

**Target.** Account for what is still emitted: either a clean share below one per MWh in `scripts/cfe.py`, or the
residual emissions offset or counted against the buyer.

**Postponed (decided 2026-12-06): not worked on now; taken up only if results show signs that it matters.** The
residual is about 8 kg CO₂ per MWh (336 kg without capture); offsetting it at 300 to 600 EUR/t would add roughly 2.5
to 5 USD/MWh, which is unlikely to change what is built. Signs to watch for in results: buyers' portfolios that rest
mainly on fuel cells with capture (the residual then scales with all of their demand; with the minimum load of item M
the buyers' fuel cells generate about 2.5 times as much as before), a visible share of the buyers' emissions in the
totals of the results page, or a reviewer's question whether gas with capture counts as carbon-free at all (a
definitional choice that matters more than the 2.2 %; upstream methane is not in the model for any gas plant).

### N2. Fuel cells: buyers' purchases with capture make the variant without capture cheaper (noted 2026-12-06)

**Problem.** `sofc-cc` and `sofc` share one learning pool, so what the 24/7 CFE buyers build with capture lowers the
cost of the fuel cell without capture, which the grid then builds where CO₂ is not priced (run of 26 Nov: India and
China, emissions above the reference by 2045).

**Postponed (decided 2026-12-06): no change; judged by whether it shows up again.** There is no engineering basis
for separate pools (the same stacks from the same factories; the capture part already has its own, fixed cost,
item L), and the spillover is the study's mechanism. Which variant the grid builds is decided by the carbon price:
with the adder fixed at 640 USD/kW, capture pays from roughly 70 USD/t at full load (own calculation). Signs to watch
for after the next pathway run (18 % learning, fixed capture adder, minimum load, carbon prices of item O): the grid
building fuel cells without capture in volume, emissions of a region above its reference, North-West Europe's grid
switching away from the capture variant (its CO₂ price of 70.4 USD/t is at the break-even). If they appear, the
levers are the carbon price of the reference (item O) or a scenario without new unabated fuel cells, not a split
pool.

### P. Result metrics (noted 2026-12-04)

**Problem.** The post-processing reports capacities, generation, CO₂ and learning, but not the metrics the findings
are to be stated in so that they line up with the literature.

**Target.** Computed per archetype from the reference and the catalytic pathway:
- indirect against direct impact: tonnes avoided system-wide per tonne avoided by the buyer (SOW §1.1, Joule 2025);
- catalysed emission reductions: Mt CO₂ avoided through learning (SOW §1.2, Breakthrough Energy ECTF 2023);
- marginal abatement cost: $ per tonne of CO₂ avoided (SOW);
- total addressable market: market size of each advanced technology, per archetype (SOW);
- green premium reduction: cost gap to the incumbent closed by learning (ECTF 2023);
- transition efficiency: Mt CO₂ per billion $ invested (Rhodium TAF 2026).

### Q. Scenario additions (noted 2026-12-04)

**Problem.** Only the reference and the 24/7 CFE catalyst pathway exist; the SOW allows up to five scenarios per
archetype.

**Target.** Overlays for, on the catalytic side (technology breakthroughs of SOW §1.2):
- advanced baseload breakthrough: rapid cost decline of small modular reactors (SOW: 4,000 EUR/kW);
- advanced geothermal breakthrough: faster drilling (diamond drill bits);
- DAC breakthrough: direct air capture at 150 EUR/tCO₂ by 2040; needs a decision on whether gas plus removal counts
  as carbon-free for the buyers, DAC is not in the model today.

The SOW's solid oxide fuel cell breakthrough is left out (decided 2026-12-03; the base case is already too
favourable: items L to N, and item K, done).

And as other starting points for the comparison, on the reference side:
- high carbon price: well above today's prices (builds on item O);
- renewable cost: higher or lower than assumed;
- abundant fossil fuels: price dumping as the world phases out;
- weather year: another year, e.g. an El Niño year (`misc-quarter1/weather-years/`).

### R. An edit of `technology_assumptions.csv` rebuilds every stage's plant list (noted 2026-12-06)

**Problem.** The cost table of the base year is rewritten whenever `technology_assumptions.csv` is newer (rule
`palette_costs`, `--rerun-triggers mtime`), also when the edit does not change a single number in it (a learning rate,
a minimum load). `build_powerplants` takes that cost table as an input (lifetimes from the cost table), the resource
cells take the plant list, and so one CSV edit reruns the plant list (10 min for Japan, 47 to 80 min for the US
halves and China) and everything after it. Seen on the Japan tests of 5 and 6 Dec 2026. Only the steps from
`add_electricity` on need the palette (availability, minimum load, extendable carriers).

**Target.** A CSV edit reruns what reads the changed values and nothing before it: e.g. the cost table written only
when its content changes, or the plant list reading its lifetimes from a table of its own.

**Also seen there.** A stage that takes its prepared inputs from a parent (`catalyst: inputs_from`, `run.sh
copy_parent`) gains nothing when the parent predates the statistics tables of the sweep of 2026-11-16 or the resource
classes: Japan's `JP-ref` dates from 2026-11-08, so every new Japan stage rebuilt its inputs in full.

### A. Tranche factors come from a table, not from numbers in the config (noted 2026-11-16)

**Problem.** `calibration: efficiency_spread` in `statistics.yaml` holds five numbers typed in by hand from
`data/validation/efficiency_spread.csv` (rounded to two digits; only `scripts/build_efficiency_spread.py --check`,
run by hand, notices a drift). It is the only adjustment of the fleet whose data sits in the config; every other one
is a switch whose rule reads `resources/<run>/statistics/<name>.csv`.
Second defect, same code: the model spreads the tranches symmetrically, `(1 - s), 1, (1 + s)`, but the measured
thirds are not symmetric (worst / best third relative to the middle one: CCGT 0.92 / 1.08, coal 0.91 / 1.08,
OCGT 0.89 / 1.18, oil 0.84 / 1.12, lignite 0.97 / 1.05; the model uses 0.86 / 1.14 for OCGT and oil).

**Target.** The spread is always per carrier: there is no single value for all carriers, neither as a number in the
config nor as a fallback in the code (decided 2026-11-16). The option becomes a plain switch (`efficiency_spread:
true`); a carrier without a row in the table is not split. `prepare_network` takes
`resources/<run>/statistics/efficiency_spread.csv` as an input; `tables.smk` writes it from
`data/validation/efficiency_spread.csv`. The table carries one factor per tranche and carrier (`factor_low`,
`factor_high`, the middle one), so the measured asymmetry enters and nothing is rounded by hand.

**The commit "efficiency spread of the tranches per carrier" (`fd2f4ba8`) is removed with it** (asked 2026-11-16):
it is redundant as a commit of its own, because the split should have been per carrier from the start. No commit of
the final history introduces a single spread for all carriers and then generalises it; the tranche paragraph of the
model doc loses its third commit and the sentence on it.

**History (decided 2026-11-16): folded into the first tranche commit (`25c6e095`)**, so that commit is per carrier
and table-driven from the start. This rewrites the 40 commits after it (third rewrite of the fork history: backup
branch, old-to-new hash map, new hashes in the model doc and README, force-push on an explicit go).

**Changes with it.** Fork: `split_tranches` in `scripts/calibrate_network.py`, `Snakefile`, `config.default.yaml`,
`doc/configtables/calibration.csv` (which still calls the option a float, wrong since the per-carrier commit).
Project: `tables.smk`, `statistics.yaml`, `scripts/build_efficiency_spread.py` (`--check` goes), `check_sources.py`.
Model doc: tranche paragraph, Table `tab:fleetspread`, YAML block `tranches`, the three commit sentences.

**Why in a sweep.** Changes every `now`, `zero` and pathway network (prepare_network and everything after it) and
touches the tranche commits of the fork.

### B. Model doc: remove the subsection "Check against real metrics" of Existing Fleet (noted 2026-11-16)

**Problem / target.** The subsubsection `sec:fleet-check` at the end of `model-doc/doc/sections/fleet.tex` (plant
list against the capacity statistic, plants dropped by filled retirement years, national capacity and heat-rate
statistics, "What stays unvalidated") is to be removed. Asked for by the maintainer; reason not recorded.

**Decided 2026-11-16.**
- "What stays unvalidated", the list at the end of the subsection, goes too.
- The two figures (`fig:fleetcheck`, `fig:fleetdropped`) and their scripts and rules are deleted
  (`model-doc/scripts/plot_fleet_check.py`, `plot_fleet_dropped.py`, rules `modeldoc_fleet_check`,
  `modeldoc_fleet_dropped`, their `modeldoc_pdf` inputs). `scripts/check_fleet.py` itself stays: it also writes the
  tables of other figures (sources, vintage, retirements, plant-list tables).
- The four sentences earlier in the section that point to `sec:fleet-check` for their evidence (intro of
  "Adjustments", gas-mapping paragraph twice, plant-list scaling) get the one number each needs written into the
  sentence; the references go.
- The grid section's twin, "Check against real project metrics" (`sec:grid-check`), stays.

**Changes with it.** `fleet.tex` and `modeldoc.smk` as above; bibliography entries cited only in the subsection;
the two "unvalidated" bullets written on 2026-11-16 (US tranche spread, nuclear 40-year lifetime) go with the list.

**Why here.** A change of the document only (no fork change, no rerun); listed here by request so it is done together
with the sweep, whose item A rewrites the same section.

### F. Clusters per market zone for every multi-node region (noted 2026-11-18)

**Now:** the 24/7 CFE buyers are matched per market zone (`catalyst: cfe: zones: statistics`, README "Market zones").
The clusters are formed per country, so a cluster can lie across a zone border; `scripts/build_market_zones.py`
gives it the zone holding most of its load. Share of load in a cluster assigned to another zone on the networks of
2026-11-18: NWE 0.9 %, BR 3.6 %, USW 6.3 %, USE 15.4 %. China (23.7 %, three municipalities without a cluster) has
the switch `catalyst: cluster_by_zone: true` in `config.CN.yaml` (decided 2026-11-18); its networks take it at
their next rebuild, which is a full one (the China base run predates the sweep of 2026-11-16).

**Change:** set `catalyst: cluster_by_zone: true` in the other regions too. `merge_config.py` turns it into
PyPSA-Earth's `subregion` block (`method: gadm`, `define_by_gadm` = the zone definitions of
`data/market_zones/`, `apply_on: [cluster_network]`); `cluster_network` then clusters per (zone, sub_network).
The mechanism is in place and tested (README "Market zones": US West 2024 dispatch with clusters per zone, same
generation mix as before, every cluster inside one zone).

**Why deferred:** it changes the network of every scenario of the region, the validated `now` / `zero` networks
included: the base run is rebuilt from `build_bus_regions` on (bus regions per zone, so all profiles too), every stage from `add_electricity` on, and all are solved again.
Findings (2026-11-18):
- `subregion_shapes.geojson` is an output of `build_shapes`; re-running that rule rewrites all shape files, which are
  inputs of the OSM steps and of `build_powerplants`. For a run that exists the two subregion files are written by
  `scripts/write_subregion_shapes.py <run>` (the functions of `build_shapes`); a fresh build needs nothing.
- `apply_on` must stay `[cluster_network]`: in `simplify_network` the threshold `s_threshold_fetch_isolated` is a
  share of the "country" load, and the country is the zone at that point.
- `build_bus_regions` is keyed on `cluster_network` in the Snakefile, so the switch changes the bus regions of a
  base run too (Voronoi cells within a zone) and with them every profile: the rebuild of a region starts at
  `build_bus_regions`, not at `cluster_network` (found on 2026-11-19 in China's rebuild; the US West test was a
  stage of an existing base run and never rebuilt the regions). PyPSA-Earth handed that rule the country's sea
  areas instead of the subregions' (`retrieve_subregion`, `method: gadm`), so every zone lost its offshore
  regions; fixed in the fork on 2026-11-19 (upstream candidate, same in upstream main).
- The clusters go to the zones by load: US West 20 = CAISO 11, Southwest 6, Northwest 3 (by country: 6 / 9 / 5);
  China 50 = Southern market 7, Shandong 4, Jiangsu 4, three zones with 3, four with 2 and 18 provinces with a
  single cluster (Inner Mongolia, Xinjiang and Gansu among them), where zone matching is node matching.
- Bus names take the zone as prefix (`PJM0 3`); `country` is put back after clustering and no zone column survives,
  so the zone still comes from the table (then with every cluster inside one zone). The bus names in
  `misc-quarter1/weather-years/config.yaml` go stale.
- A zone of two countries (Germany + Luxembourg): after clustering `country` is reset from the cluster's
  coordinates, so Luxembourg would vanish from everything keyed on `country` (energy bands, net imports, CO2 price).
  Such zones cannot use this route.
- Only `distribute_cluster: load` works (our default); every (zone, sub_network) group needs at least one cluster.

**Questions:** see below.

### I. 24/7 CFE buyers' share per country: what is left (noted 2026-11-19, list of 2026-11-22)

Since 2026-11-19 the buyers' share of demand is one value per country and horizon (`calibration/<year>/cfe_share.csv`
= min(20 %, scale x (data centres + 0.5 x other electricity use of RE100 members)); fork option
`catalyst: cfe: share: statistics`, commit 0127cc6c; evidence and builder in `misc-quarter1/datacentre-demand`, model
doc section "Demand for 24/7 Carbon-Free Electricity"). Open, in the order in which it should be done:

**Not yet tested end to end**

- **No stage has been solved with the table.** Done: the buyer loads on two prenetworks (table of 1 % = scalar 1 %,
  demand unchanged, one share per country), a dry run of `MA-cfe` 2030, the config check. Owed: Morocco one node to
  2035 and Singapore to 2030 through a throwaway overlay with its own learning market (so `results/learning/cfe*`
  stay as they are). Singapore is the one to watch: a buyer with 12.4 % of the demand of a land-constrained node may
  be infeasible. The solves could not run on 2026-11-19 / 22 because a China chain held the fork's Snakemake lock.
- **Dry runs with a free `config.yaml`.** The dry runs were made with the stage config layered over the running
  chain's config; the one of `MA-ref` stopped on a missing envelope table for oil, most likely from that layering,
  not confirmed. Repeat both when no chain runs.
- A fix after these tests means amending 0127cc6c (not pushed): the hash is cited in the README ("24/7 CFE
  catalyst") and in `model-doc/doc/sections/cfe_demand.tex`.

**Choices to revisit (all in `misc-quarter1/datacentre-demand/config.yaml`, `buyer_share`)**

- **Scale** is 1.0. Decided: bring it down to the 24/7 CFE supply that can plausibly come online by 2030; that
  check is not made (`misc-quarter1/technology-suppliers` holds the pipelines to compare with).
- **Cap** of 20 % of a country's demand: the level was set without a source, after "do the capping". It binds on
  Ireland in every horizon and on Denmark from 2045; 15 % would start to bind on the United States in 2050.
- **Weight** 0.5 on the other use of RE100 members: a choice.
- **Growth after 2030**: every country's data-centre demand grows like the world total of the `trend` variant. No
  country has a path of its own (India stays flat at 1.5 % because its demand grows as fast; Ireland sits at the cap).

**Data that is thin or does not add up**

- **Country values against the IEA's regions.** The country values sum to 161 TWh in Europe (IEA 114) and 179 TWh
  in Asia Pacific outside China (IEA 101). A country without a value still takes the full regional share, so e.g.
  Pakistan gets 1.4 %. Matters for the rest-of-world runs; a rule (remainder of the region, or a lower fallback) is
  undecided.
- **No national value found**: Belgium (elia.be refuses automated requests; 3.2 TWh today and 27.3 TWh by 2034
  seen in search results only), Austria, Czechia, Luxembourg, Taiwan, New Zealand, South Africa, Morocco.
- **No 2030 value in TWh read at the source**: Ireland (EirGrid's share only), Netherlands, Poland, Brazil, South
  Korea. **Read in a press report only**: Singapore, South Korea, Poland.
- **Found and not in use**, my judgement: Netherlands 15 % in 2030 (a bank's note on the grid operators'
  scenarios), India 57 TWh in 2030 (S&P Global through a news site).
- **Japan 2030** is a sum of two sources (Wood Mackenzie's 2024 value + OCCTO's increment), marked DERIVED.
- **Rows not checked one by one**: of the 84 country rows of the second research round six were compared with the
  downloaded documents; the 188 rows of the first round and the per-company rows of `data/buyers.csv` were checked
  for structure and totals only. Check a row before its number goes on a slide.
- **RE100 part**: held at its 2024 share of demand; the 77 of 557 TWh without a market breakdown are spread like
  the rest; the five data-centre operators' 92 TWh are taken out by data-centre use, not by their own regional
  reports.
- **Demand pathway**: the buyers' share is a share of a demand pathway that does not carry data-centre growth as an
  item (model US demand +416 TWh from 2024 to 2030, LBNL's data centres alone +457 TWh).
- **Licence**: `data/iea_table_a4.csv` is from an annex under CC BY-NC-SA 4.0; check before the data are released
  under CC BY 4.0.

**Below the country**

- **US West / US East** both take the national 9.6 % (2030). Data centres are not spread evenly over the states
  (Virginia, Texas, Arizona, Oregon); EPRI and LBNL publish state tables. A table per half would go into
  `calibration/<year>/regions/<R>/cfe_share.csv` and is picked up by `tables.smk` without a fork change.
- **Market zones** (Ireland's zone, Virginia in PJM, Chinese provinces): a share per zone needs the fork to key the
  table by zone as well as by country. Within a country the buyer sits at every bus in proportion to the load.

**Runs and documents**

- **No CFE pathway has the new share**: every CFE result on disk (Japan branches, pooled test regions, Morocco
  tests) was solved with the uniform 1 % (2030) to 10 % (2050). Reruns are launched by Lukas.
- **Model doc**: `build/model_doc.pdf` was compiled with the rule's `latexmk` command by hand. A full
  `snakemake -s modeldoc.smk` re-renders about twenty older figures whose inputs changed, some from the China
  networks that were being rebuilt. The new section points to the Demand subsection for the demand pathway, which
  is still "to be written".
- **Not pushed**: fork commit 0127cc6c and the parent commits of this work.

### J. Demand placed inside a country: what is left (noted 2026-11-23; US, India, Brazil done 2026-11-24)

China, India, Brazil and the two US regions take their state / province shares from the table
`calibration/2024/demand_shares.csv` (fork option `load_options: subnational_shares`), and every region places a
unit's load by population (`load_options: population_within_units`; README "Demand placement"). Open:

- **North-West Europe**: the units are large (England is one), population inside them is now used; whether the
  weights of the units (GDP and population) are off has not been checked against statistics per region.
- **India, Damodar Valley Corporation**: its 25.9 TWh are split half and half between Jharkhand and West Bengal
  (ASSUMPTION); a split from DVC's own sales would replace it. The reply's table also leaves 0.76 % of All India
  unlisted (mostly in the Western Region).
- **Shares over time**: constant over the horizons in every region.

### E, rest. Each US half's own demand shape (noted 2026-11-17, time shift done 2026-11-23)

The two US stages use the national hourly series moved in time (README "US West / US East"). Open: the daily and
seasonal pattern of each half from EIA-930 (hourly demand per balancing authority, from 2015; needs a rule to apply
it to the 2013 series of the model).

## Questions to ask before a sweep is planned

**To the agent that plans a sweep: put the open questions listed here to the maintainer in the planning step, before the plan
is finalised. Do not pick an answer yourself and do not bury them in the plan.**

- **Item A, what the asymmetric factors are relative to.** The measured factors are relative to the middle third of
  the US fleet; the model applies them to each country's fleet efficiency (a mean over the whole fleet). With
  asymmetric factors the three tranches no longer average to the fleet efficiency (OCGT: (0.89 + 1 + 1.18) / 3 =
  1.02), so the fuel burnt at equal dispatch shifts. Either rescale the factors per carrier so that the fleet
  efficiency is kept, or accept the shift.
- **Item A, number of tranches.** Three equal thirds as now, or more (the table could carry quintiles)?
- **Item F, which regions get clusters per market zone.** US East is the candidate (15 % of load in a cluster of
  another zone); is the re-solve of every stage worth it for US West (6 %) and Brazil (4 %)? And does Denmark need a
  second cluster so that DK1 and DK2 exist apart (one cluster today)? North-West Europe cannot take the switch as
  it is (zones made of whole countries, Germany + Luxembourg).
- **Item F, China's 18 single-cluster provinces.** With 50 clusters over 28 zones, 18 provinces are one node and are
  matched by node. More clusters, or regional grids as zones for the small provinces, or accept it?


## Dropped

- **D. Onshore wind counts every forest as eligible land** (noted 2026-11-16, dropped by the maintainer on 2026-11-22):
  not needed, the forest sites are poor resources and the good ones are not used up. Measured on 2026-11-16: 99.5 % of
  Brazil's rainforest potential lies in cells with a capacity factor below 0.2, and the 2050 screening run uses 0.6 %
  of Brazil's potential. The one region where onshore wind is tight is North-West Europe (42 % of the potential used,
  120 of 246 class generators at their limit, 40 % of the potential on forest), where wind in managed forest is common
  practice. The letters of the other items are kept.

## Done: item O, CO2 prices per planning horizon where a price is predicted (2026-12-06)

A table per horizon (`calibration/<year>/co2_prices.csv`, `scripts/build_co2_pathway.py`) and two fork options, not yet
committed: `co2: horizon_prices` (`add_brownfield_elec` moves all emitting units to the horizon's prices) and rows per
bus in the price table (states with a scheme; `tables.smk` `catalyst_co2_prices`, `scripts/build_co2_prices.py`).
Paths only from sources that describe enacted or scheduled policy: IEA stated policies for the EU ETS countries, the
UK, Switzerland and China (and Japan, Korea, Canada), Singapore's carbon tax, California's price floor for the plants
in California and Washington, the RGGI trigger price for the plants of its eleven states. India, Brazil and the rest
of the US stay at 0. Values, rules and tests: README "CO2 prices per horizon"; model doc section "CO2 Prices".
Left open, to be taken up if results call for it: California's charge on imported power (the model lets generation
move to neighbouring states); the market forecasts for Europe, about twice the IEA's path by 2035, as an alternative;
state prices in the calibrated 2024 runs; clusters that straddle a state border (item F would remove most of it);
China's price applied in full although allowances are handed out per MWh. **No result on disk has these prices.**

## Done: item M, fuel cells are always on with a minimum load (2026-12-06)

`technology_assumptions.csv`, rows `sofc` and `sofc-cc`: `min_load` 0.4 (availability 0.9 unchanged), so a unit
produces between 40 % and 90 % of its capacity in every hour and is never off. No code change (the column was already
wired, Gen IV uses it). Basis: the stack has to stay hot (around 60 thermal cycles per life, cold start over four
hours: Nousch et al. 2021, Hanasaki et al. 2014); 40 % is the lower end of Bloom's load-following tests (white paper
Feb 2024, a vendor's test on one unit; the 1.4 GW behind the cost series ran as baseload). No ramp limit (three-hour
steps), constant efficiency. Open in it: the plant with capture is probably less flexible; a floor of 0.5 for it
(air separation unit, IEAGHG report 2012/6) was found in a search summary only and could not be read at the source
(PDF too large for the fetch tool, a download needs the maintainer's go), so both rows have 0.4. Planned shutdowns and
wear from load cycling are not represented. Tested on Japan with two throwaway stages (README "Minimum load of fuel
cells"): buyers' copies and carried-over units keep the floor, both horizons optimal; the buyers' fuel cells run at a
capacity factor of 0.48 instead of 0.21 and are no longer off for 4,770 hours. **No result on disk has it.**

## Done: item L, no learning on the carbon capture part of fuel cells (2026-12-05)

`technology_assumptions.csv`, row `sofc-cc`: a second component `capture` at rate 0 with `capex_share_2` 0.135 (the
640 $/kW adder of 4,740). The pool factor of `sofc` now applies to the fuel cell's 4,100 $/kW only, cost of a year =
4,100 x factor + 640; before, the whole CAPEX took the factor. No new model logic and no fork change:
`build_palette_costs.py` already sums a row's components and leaves a component the pool's market does not have at
its CSV cost; `palette.learning_pools` now refuses such a component unless the CSV states a rate of 0. The market
files (`clear_market.py`) do not change. Builds with and without capture still count towards one cumulative capacity.
Reasons (NETL 2022, DOE/NETL-2022-3259, read 2026-12-05): capture = oxy-combustion of the unused fuel, CO2 drying,
purification and compression; the air separation unit (194 $/kW) and the purification unit (137 $/kW) are nearly
80 % of the 423 $/kW (2018 dollars) of plant cost that capture adds; both are standard industrial equipment; NETL
prices the purification unit and the oxy-combustor as initial commercial offerings and calls fuel cell and
oxy-combustion unproven at commercial scale; no fuel cell with capture was found in operation. The level of the adder
stays 640 $/kW and is uncertain in both directions (first-of-a-kind pricing above, 650 MW single trains below what
smaller plants would pay); with no learning it is about half the plant's cost by 2050, so it is a number for a
sensitivity. At the deployment of the run of 26 Nov and 18 %, the plant with capture would cost 3,049 / 2,374 / 1,510
/ 1,226 $/kW for 2035 to 2050 (whole plant learning: 2,785 / 2,004 / 1,005 / 678). **No result on disk has it**; the
2030 costs are unaffected, every later horizon changes.

## Done: item K, fuel cells learn at 18 % (2026-12-04)

`technology_assumptions.csv`, rows `sofc` and `sofc-cc`: `learning_rate` 0.30 -> 0.18, basis `decided` (the value inside both ranges that argue for a lower rate). The 30 % was the
fit to Bloom Energy's product cost alone (8 values, 2.5 doublings, one firm); in the pathway of 26 Nov it took fuel
cells from 4,100 to 124 $/kW by 2050. The value is argued in the fuel cell section of the technology assumptions
document from `misc-quarter1/technology-costs/sofc_model_rate.py`: the fit weighed against comparable technologies
(16 to 21 %), the volume at which NETL's mature plant is reached (19 to 13 % for 50 to 300 GW), and Bloom's prices
as a check (18 to 22 % if the quote of 7,000-8,000 $/kW belongs to 100 MW, more if to a later fleet). No fork change:
`clear_market.py` reads the CSV at every market step; only the `sofc` row's number is read (the pool row). At the
deployment of the run of 26 Nov the cost path would be 2,409 / 1,734 / 870 / 586 $/kW for 2035 to 2050 (was 1,577 /
874 / 253 / 124). **No result on disk has the new rate**; a pathway has to be rerun from 2030. Still no cost floor.

## Done: item H, cap on grid build-out (2026-11-23)

Decided by the maintainer: the central case is what the grids have delivered (US 1, North-West Europe 1, Brazil 2,
India 3, China 4 % per year on line volume from 2024), plans are a sensitivity; one cap per region and horizon on AC
lines and HVDC links together; the 2050 screening runs get the cap at its 2050 value. Fork option
`lines: expansion_limit` (f374de79), rates from `data/grid_expansion/grid_expansion.csv`. Record and tests: README
"Grid build-out". Not done: no pathway and no other `zero` run is solved with it; no plan-rate run; no ceiling per
corridor, no lead times.

## Done on 2026-11-23: items C, E (time shift), J (China)

- **C.** The scaled-down wind and solar plant list reaches the generators (fork 9d6a937b). Networks on disk predate it.
- **E.** Time shift of the national load series per US half (fork 8f290c58): West 1.77 h later, East 0.39 h earlier.
  The measured shapes stay open (above).
- **J.** China's demand per province from published shares (fork 563658d5), China rebuilt and re-solved; decided:
  China only for now, shares constant over the horizons.

## Done on 2026-11-24: demand placement in the US, population inside a unit, frozen grid in the 2024 runs

- **J, US part.** US states' shares from EIA retail sales of 2024 (rows of `calibration/2024/demand_shares.csv`,
  `scripts/build_demand_shares.py`; `subnational_shares: true` in `config.USW.yaml` / `config.USE.yaml`).
- **Population inside a unit** (fork option `load_options: population_within_units`, rule `build_region_population`;
  on in `statistics.yaml` for every stage). Changes the clusters of every multi-node region: all of them need a
  rebuild from the demand step on.
- **2024 runs with a frozen grid** (`overlay.now.yaml`: `ll: [v1.0]`, before `copt`). The solved networks are now
  named `..._lv1.0_3h.nc`; `model-doc/modeldoc.smk` and two model-doc scripts still name `results/NWE-now/...lcopt_3h.nc`
  and need the new name once NWE is re-solved.
- **Isolated buses**: the links that attach them carried a ramp limit of zero, which fixed their flow for the year
  (shedding at 8 buses of US East, 2 of US West, 1 of Brazil in every solve since September); fixed in
  `calibrate_network.attach_isolated_buses`.

## Done: item G, long AC lines (2026-11-23)

Decided by the maintainer on 2026-11-23, after published transfer capacities were collected for the US, Brazil,
Europe and India (`data/validation/transfer_capacities/`):

- **The rule:** fork option `lines: loadability` (commit e3b61211, a switch, off by default, upstream candidate; on in
  `statistics.yaml` for every stage). Every AC circuit of the base network carries at most `k(L) x SIL` where that is
  below its thermal rating, `k(L)` = the St. Clair curve at the circuit's own length; summed per clustered line. A
  first version took the distance between cluster centres as the length; it halved the capacity between US regions,
  which at 0.7 of the thermal rating was within 1.3 times NERC's transfer capabilities, and was dropped.
- **A security margin of 0.4 for every region** (`lines: s_max_pu` in `statistics.yaml`; PyPSA-Earth: 0.7): the
  margins at which the border circuits carry the published capacity are US West 0.60, US East 0.41, Brazil 0.40,
  India 0.35, North-West Europe 0.26 (2024) or 0.39 (reference grid of 2030); one value for all, China included,
  instead of regional values.
- Record, numbers and the India test: README "Loadability of long AC circuits"; model doc, Grid Data.
- Not done: no region but India is re-solved. Item H's last column must be measured again. The India derating test
  files were deleted on 2026-11-23 (its table is kept in the README).

## Done: sweep of 2026-11-16

All three items below were done in one go (fork history rewritten once, model doc and README updated). **No full
model rerun has been made since**: every result older than the sweep uses the old retirement rule, the old tranche
spread and the old plant lists. The rerun is launched by hand.

Decisions taken for it (2026-11-16):
- plants already past their lifetime in 2024: PyPSA-Earth's default (dropped by the plant-list filter, the capacity
  statistic scaled onto the remaining plants);
- lifetimes: the cost table's, as PyPSA-Eur's pathway code (reported year first; coal, lignite, nuclear 40 years,
  gas and oil 25, biomass and geothermal 30), with the consequences known (33 % of the US fleet of 2024 left in 2030);
- retirement figure: filled dates only, in "Standard procedure" (the dashed line there is PyPSA-Earth's default
  lifetimes, not reported dates);
- tables per run, written by a rule; tranche spread from EIA plant data; history rewritten; rerun launched by hand.

### 1. Config options do not carry file paths

The Snakemake rule wires the files, the config only switches a feature on (a boolean, `enable: true`, or the keyword
`statistics`). Tables: `resources/<run>/statistics/<name>.csv` (fork: `STATISTICS`, default rule `copy_statistics`
from `data/statistics/`); in this project written by `tables.smk` from `calibration/<year>/`, `data/hvdc/` and the
EGS potential, the palette's cost rows by `technology-assumptions/assumptions.smk`. Year and variant are plain values
(`catalyst: tables: {year, demand_year}`, `catalyst: envelope`). Details: README "Where the statistics enter".
**Keep it that way: do not add a path-valued option to the fork.** Upstream's own path options
(`conventional: nuclear: p_max_pu: data/...csv`, `custom_powerplants: filepaths`, `agg_p_nom_limits: file`) were left.

### 2. Efficiency tranches: spread measured per carrier

`calibration: efficiency_spread: {coal: 0.08, lignite: 0.04, CCGT: 0.08, OCGT: 0.14, oil: 0.14}` in
`statistics.yaml`, from EIA-923 / EIA-860 for 2024 (`scripts/build_efficiency_spread.py`, `--check` compares the
config with `data/validation/efficiency_spread.csv`). Limits, stated in the model doc: US fleet applied to every
region; lignite rests on nine plants.

### 3. Retirement by lifetimes; the never-retire commit is gone

Fork option `electricity: powerplants_lifetimes: costs` (set in `overlay.myopic.yaml`); the commit "retire power
plants only at reported retirement dates" (`fill_missing_dateout`) is no longer in the history. Hydro never retires.
The `now` / `zero` stages keep PyPSA-Earth's default lifetimes (powerplantmatching's).
Left as is, to look at when the results of the rerun are in: nuclear retires after 40 years although many reactors
hold licences for 60 (model doc, "What stays unvalidated").
