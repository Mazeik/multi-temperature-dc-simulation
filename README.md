# Multi-temperature DC: simulation and optimization

🇧🇷 [Versão em português](README.pt-BR.md)

My background is in process engineering and quality. I wanted to understand how a warehouse is actually
run, so I asked Claude, an AI assistant, to build this case the way an experienced supply chain analyst would. Claude set up a fictional food distribution center (dry, chilled and frozen) in southern Minas Gerais, Brazil, generated two years of synthetic operations and a first full analysis. I then re-investigated the data problem by problem and logged every step in my [analysis diary](docs/diario_de_analise.md) (Portuguese; the findings are summarized below).

The company (*Sapucaí Distribution Center*) and the data are made up. R$ figures are order-of-magnitude
estimates for comparing decisions, not a budget. Assumptions in [`docs/assumptions.md`](docs/assumptions.md).

For a quick look: [interactive dashboard](https://mazeik.github.io/multi-temperature-dc-simulation/dashboard/en/)
and [executive report](reports/executive_report.md) (one page, Portuguese with an English summary).

[![Cost reduction program dashboard](docs/img/dashboard_en.png)](https://mazeik.github.io/multi-temperature-dc-simulation/dashboard/en/)

## What I investigated

Each item starts from an idea of mine, tested against the data. The diary keeps apart what was a hunch,
what the data shows and what it cannot show.

1. **Stock-outs come from 5 suppliers.** They account for 84% of the units not delivered: 53% from loads
   rejected for short shelf life (004 and 014) and 31% from late deliveries (007, 009 and 011). Without
   them, the fill rate would be 98.3%. A store order has ~32 lines, so one missing item is enough to make
   it incomplete, which is why store OTIF is 21%. ([entries 2, 8, 9 and 13](docs/diario_de_analise.md))
2. **Supplier 004's lots are already old when they leave the supplier.** They arrive 178 days after
   production (others, ~50), in every half-year, and 57% of the loads are rejected. It is not transport or
   lead time; the reason is still a hypothesis. Stock-outs on its items are 22%, against 3% for other dry
   suppliers (excluding 007, which is late). The proposal is a conversation with the supplier, with an
   [action plan](docs/plano_fornecedor_004.md). ([entries 3 to 6](docs/diario_de_analise.md))
3. **The 70% shelf-life rule at receiving does not work as it stands.** Applied to the letter, stock-outs
   on supplier 004's items would reach 78–93%; today, what keeps sales going are unrecorded exceptions. A
   minimum shelf life per product cuts dry stock-outs on A items from 8.8% to 3.0% with no increase in
   expired stock. ([entries 14 to 16](docs/diario_de_analise.md))
4. **At Christmas, supplier 004's best-selling item ran out because of a rule, not a warehouse error.**
   The Dec 23 load was rejected in full with 81 days of shelf life left, against a 45-day minimum for
   sale. ([entry 7](docs/diario_de_analise.md))
5. **The January 2026 cold-chain loss was concentrated in two weeks and hit every cold supplier.** 453 of
   1,181 cold pallets were lost, almost always only part of each truck. The truck temperature check in the
   receiving procedure would not have prevented it; the cause is still a hypothesis.
   ([entry 10](docs/diario_de_analise.md))
6. **Putaway errors concentrate in one shift and one operator.** One of four operators accounts for 520 of
   791 location corrections; before blaming the person, the proposal is to observe the work and test a
   per-shift checklist. ([entries 11 and 12](docs/diario_de_analise.md))

## Where the DC stands today

Service measured over the 24 simulated months (Nov/2024 to Oct/2026); cost and cold-chain loss in the
base year (Nov/2025 to Oct/2026). ~1,500 stores (B2B) plus e-commerce, ~6,000 SKUs, 18,144 pallet
positions and 24 docks.

| Indicator | Today |
|---|---|
| OTIF (complete and on time) | 52% (stores: 21%) |
| Fill rate (units) | 92.6% |
| Inventory accuracy | 96% |
| Cold-chain loss (at cost) | 4.1% of cold revenue |
| December orders picked on the planned night | 19% (Dec/2025; the simulation gives 17%) |
| DC cost | R$ 96.7M/yr |

Targets, market reference and end goal for each indicator (in Portuguese): [`docs/metas_e_indicadores.md`](docs/metas_e_indicadores.md).

## Other findings from the analysis

- **Cold pallets sit on the dock too long.** 27% of chilled and 63% of frozen pallets go over the time
  limit. About 40% of the base-year cold-chain loss comes from the January failure (loads received Jan 5–20). Without it, chilled is
  at 1.1%, close to the market, and frozen at 5.7%: the chronic problem is in frozen.
- **Christmas overwhelms picking.** Without preparation, a +40% peak builds an ~8-day order queue. Moving
  the most-visited items to the closest slots handles most of it without hiring.
- **Small e-commerce orders lose money.** Under R$ 25 (1 order in 4), the margin barely covers picking and
  packing.

## What I would do first

A low-cost pilot on 2 cold docks (seals, air curtain and a receiving procedure), plus dock scheduling and
a per-product minimum shelf life at receiving, with a record of who authorizes exceptions. The cost plan
has three waves over 12 months:

| Wave | What changes | Estimated savings (R$ M/yr) | Investment (R$ M) |
|---|---|---|---|
| 0 to 3 months | Cold-dock kit and receiving procedure, dock scheduling, slotting, per-product minimum shelf life at receiving, min-based replenishment, cycle counting | 4.6 | 0.8 |
| 3 to 6 months | E-commerce multi-order carts, per-SKU safety stock | 0.7 | 0.1 |
| 6 to 12 months | One more cold dock per chamber, if scheduling is not enough | 1.1 | 0.8 |
| Total | | 6.4 | 1.7 |

In the first year, savings come to roughly R$ 4.4M and the investment pays back around month 5. Most of
the uncertainty sits in the cold-dock kit, which is why it starts as a pilot. Ranges, assumptions and
sensitivity are in the [Phase 10 summary](reports/phase10_summary.md).

This plan only measures DC costs. Lost sales are larger: the margin on units not delivered reaches about
R$ 75M/yr (upper bound, assuming every short unit is a lost sale), and the per-product rule alone recovers
about R$ 25M/yr (estimate from the 10% dataset). On Nov 27, 2026, the 70% shelf-life lock that was in the
plan was replaced by the per-product minimum, and the total went from R$ 7.1M to R$ 6.4M/yr.

## How I worked with AI

I built this together with Claude, an AI assistant by Anthropic. It wrote most of the code and helped me
with the analysis. I brought the process and quality perspective and made the calls. Claude also wrote the
data generator and hid 12 problems in it. In the first analysis, Claude only compared the results with
the answer key at the end (my own re-analysis is still in progress): 11 problems showed up in Phase 4 and the last one in Phase 5.

Some of the decisions that were mine:

- **Not taking the cold-chain loss in the data at face value.** 4% of cold revenue is too high for a real
  DC. I asked for a second, market-adjusted view, and that is the one that sets the priorities. Later,
  breaking the number down, I saw that about 40% came from the January 2026 failure and that the chronic
  problem is in frozen.
- **Not adding up the savings from each phase.** The straight sum was R$ 23.3M/yr, but it mixed data
  scales and counted slotting in four phases. I had it consolidated without double counting, and it came
  down to about R$ 7M (R$ 6.4M after the Nov 27 revision).
- **Committing to a 12-month plan.** A one-year plan is easier to hold people to. The 5-year NPV stays
  as a reference only.
- **Leaving the cold-room racking choice to whoever holds the budget.** Selective, drive-in or mobile
  racking depends on real quotes, so I set it up as a decision for management instead of settling it on
  assumptions.

The quality part (Pareto, fishbone, FMEA, standard procedures and cycle counting) is the closest to what
I already did at work.

## Timeline

I built this project in **2 days**, but it came after months of study and smaller projects.

| When | What happened |
|---|---|
| Before Aug 2026 | Hands-on experience in processes, quality, production planning and logistics |
| Aug 2026 | Started learning Python with AI, in the Data Science Academy course |
| Sep 2026 | Python, Git/GitHub and pandas, in the Téo Me Why course |
| Oct 2026 | Power BI, at Data Science Academy. Reading *Supply Chain Management* by Chopra and Meindl (Portuguese edition), the book this project builds on |
| Nov 2026 | First analysis projects on GitHub |
| Nov 20–21 | Idea for the multi-temperature DC, scenario choice and plan approval |
| **Nov 21–22** | **Built phases 0 to 11 with Claude**: I set the questions, assumptions and decisions, and the AI wrote most of the code |
| From Nov 23 | Phase-by-phase study and re-investigation of the data, logged in [`docs/diario_de_analise.md`](docs/diario_de_analise.md) |

The speed comes from the AI. What I bring is knowing **which questions to ask, what to doubt and what to decide**.

## What a simulation can't replace

In a real DC, I would not start with the spreadsheet. Before opening the data, I would spend a few shifts
on the cold docks talking to the people who receive, check and put away the pallets: why does a pallet
sit there for 30 minutes? Not enough people, no room in the anteroom, trucks all arriving at once? I
would do the same with the picking team before Christmas. The data shows where it hurts. The people
working there know why.

That isn't possible here, so the causes I point to are hypotheses I would confirm on the floor before
spending any money.

Other limitations:

- Stores in the data have nearly identical profiles, so cost-to-serve barely varies by customer. With real
  data, that is where the expensive customers show up. Freight and taxes are out of scope.
- Most analyses run on a 10% data scale and are scaled up. Each write-up states its scale.
- Cost assumptions live in [`config/`](config/) and would need to be calibrated with real accounting.

## How it was built

So far I have reviewed Phases 0 to 3 (layout, generator and database) and re-analyzed part of Phase 4 in the
[diary](docs/diario_de_analise.md) (suppliers, the January failure, putaway and inventory accuracy). The other phases **have not been
reviewed by me yet**: they are the first version, built by Claude, and may contain errors I will fix as I reach each one. Each
summary says what I have already reviewed.

| Phase | Question | Method | Write-up |
|---|---|---|---|
| 0–1 Foundation, layout | What does the DC look like? | Assumptions, zoning, addressing, U-flow | [assumptions](docs/assumptions.md), [layout](docs/layout.md), [processes](docs/processes.md) |
| 2 Data generator | How do we get realistic data? | 24-month synthetic operation with stock conservation checks and a "dirty legacy" export | [data model](docs/data_model.md) |
| 3 Database | How do we query it? | SQLite star schema and KPI queries | [schema](sql/01_schema.sql), [KPIs](sql/02_kpis.sql) |
| 4 Diagnosis & inventory | Why is OTIF 52%? | Data quality, KPI deep-dive, ABC/XYZ, forecasting, safety stock, FEFO | [summary](reports/phase4_summary.md), [Power BI model](powerbi/README.md) |
| 5 Slotting | Where should each SKU sit? | Assignment model (PuLP + HiGHS) compared with a simple rule | [summary](reports/phase5_summary.md) |
| 6 Simulation | What happens at Christmas +40%? | SimPy discrete-event model, validated and calibrated | [summary](reports/phase6_summary.md) |
| 7 Picking & labor | How many people per shift? | Batch picking, routing, 12-month staffing plan | [summary](reports/phase7_summary.md) |
| 8 Costs & scenarios | What does it cost and where to invest? | Activity-based costing, cost-to-serve, NPV, cold-room racking decision | [summary](reports/phase8_summary.md) |
| 9 Quality | Where do losses come from? | Pareto, fishbone, FMEA, recall traceability, cycle counting, [SOPs](docs/sops/) | [summary](reports/phase9_summary.md) |
| 10 Cost program | How much can we really save? | Consolidation without double counting, Monte Carlo, prioritization, roadmap, cost-to-serve by customer and SKU | [summary](reports/phase10_summary.md) |
| 11 Wrap-up | How do we present it? | Executive report and dashboard | [report](reports/executive_report.md), [dashboard](docs/dashboard/en/index.html) |

## Run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python src/check_setup.py
python src/generate_data.py          # 10% scale, ~30 s -> data/raw/ (Parquet); --scale 1.0 = full size
python src/validate_data.py          # integrity + stock-conservation checks + KPI summary
python src/export_legacy.py          # optional: dirty legacy-style CSVs in data/legacy/ for cleaning practice
python src/build_db.py               # SQLite star schema (data/sdc.db)
python src/run_kpis.py               # KPI queries
python notebooks/build_notebooks.py  # all analysis notebooks (04a-10c) -> reports/ (06b takes ~30 min)
python src/export_powerbi.py         # Power BI tables -> powerbi/data/
python src/build_dashboard.py        # HTML dashboard -> docs/dashboard/index.html
```

Same seed + same scale = identical data. The generator is open source, so the answer key is technically
discoverable: for the exercise to be meaningful, analyze the data first and read the generator afterwards.

## Repository structure

```
├── config/          # parameters.yaml (facility), data_generation.yaml, cost_program.yaml (Phase 10)
├── docs/            # assumptions, layout, processes, scenarios, SOPs, dashboard/
├── src/             # data generator (dcsim), simulation (flowsim), helpers, dashboard builder
├── sql/             # schema and KPI queries
├── notebooks/       # analyses 04a-10c (edit notebooks/src/*.py, then rebuild)
├── powerbi/         # Power BI model, DAX measures and page guide
├── reports/         # phase summaries, executive report, tables and charts
└── data/            # generated locally, not versioned
```

## Tech stack

Python (pandas, NumPy, statsmodels, SimPy, PuLP), SQL (SQLite), Power BI (DAX), HTML/SVG and Git.

## Author

**John Wesley da Silva**, production engineer with a postgraduate degree in process engineering, coming
from process and quality work and moving into supply chain and data analytics.
[LinkedIn](https://www.linkedin.com/in/john-wesley-da-silva/)
