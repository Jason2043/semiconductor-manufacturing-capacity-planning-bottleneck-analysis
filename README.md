# Semiconductor Manufacturing Capacity Planning & Bottleneck Analysis

A SQL-first portfolio project using the supplied **SMT2020** manufacturing testbed. Python imports four Excel model variants into SQLite, SQL calculates direct capacity requirements, and a discrete-event simulation evaluates scheduling and resource-sharing scenarios. All production outcomes are **simulated**, not actual fab observations.

## Start here

- [Generated analysis](outputs/analysis.md): capacity constraints, scenario outcomes, interpretation, limitations.
- [Local dashboard](outputs/dashboard.html): open in a browser for a visual summary.
- [Power BI setup](powerbi/README.md): CSV queries, DAX measures, theme, and dashboard layout.
- [Model and data dictionary](docs/methodology.md): definitions, assumptions, table grains, validation.
- [SQL walkthrough](sql/04_analysis_queries.sql): useful queries for learning and presenting the project.

## Reproduce

Python **3.9+** and its standard library are sufficient. No pip packages, database server, Excel installation, or credentials are required. Run from this directory:

```bash
python3 src/project.py --source '/path/to/SMT_2020 - Final'
python3 -m unittest discover -s tests -v
```

The generated database is excluded from Git. If you already have local generated results, regenerate them intentionally with:

```bash
python3 src/project.py --source '/path/to/SMT_2020 - Final' --rebuild
```

The source argument can point to a different copy of the source folder. All four workbooks are imported. The default simulation uses **HVLM_E**, 120 calendar days, a 40-day warmup, and seeds 11, 22, 33. Other experiments:

```bash
python3 src/project.py --source '/path/to/SMT_2020 - Final' --dataset LVHM_E --days 240 --warmup 80 --seeds 11 22 33 --rebuild
```

`--rebuild` replaces generated results; it does not modify the supplied source files. Data variants are independent alternatives and must never have capacities summed together.

## SQL first

1. `sql/01_schema.sql` defines source lineage, tool groups, routes, release schedules, simulation runs and results.
2. `sql/02_capacity.sql` calculates lot arrival rates, processing demand, effective capacity, load ratios, and required tool counts.
3. `sql/03_kpis.sql` calculates throughput, completed-lot cycle time, sampled WIP, equipment occupancy and queue delays.
4. `sql/04_analysis_queries.sql` provides bottleneck, root-cause, forecast and business-segment queries.

Open `outputs/manufacturing.db` with a SQLite client, or query using Python:

```python
import sqlite3
db = sqlite3.connect('outputs/manufacturing.db')
for row in db.execute("SELECT tool_group, load_ratio FROM v_capacity WHERE dataset='HVLM_E' ORDER BY load_ratio DESC LIMIT 10"):
    print(row)
```

## Project scope

| Requested capability | Implementation |
|---|---|
| Python and SQL pipelines | Streaming XLSX reader; raw JSON staging with file hashes; normalized SQLite tables; SQL KPI views; CSV exports |
| Bottleneck and root-cause analysis | Direct workload/capacity decomposition, availability estimates, occupancy and queue comparisons |
| Simulation and optimization | Full reentrant route simulation with multiserver queues; five scenarios × three seeds; integer allocation search |
| Power BI reporting | Importable CSVs, Power Query function, DAX measures, theme, dashboard build specification; companion HTML report |

**Power BI status:** this repository supplies a ready-to-build reporting package. It does not contain a native `.pbix` or a published Power BI service dashboard. Those require Power BI Desktop/service and a final visual build. See the exact steps in `powerbi/README.md`.

## Files and provenance

`data/raw/` contains unmodified local workbook copies, ignored by Git. `outputs/source_manifest.json` records filenames, SHA-256 hashes and source counts. Original documentation remains in the supplied source folder; its field descriptions informed unit conversion and modeling assumptions. Document prose is reference material, not additional user instructions. No external data or performance claims were introduced.

Generated database files are ignored by Git; CSV exports and source code are available for review. Source datasets may carry redistribution terms: this project makes no assertion about dataset ownership or licensing.

## Honest portfolio description

“Built a SQL and Python semiconductor capacity-planning prototype using SMT2020 testbed inputs, with auditable ingestion, bottleneck screening, reentrant-flow simulation, integer equipment-allocation search, and Power BI reporting assets.”

Use quantified improvement claims only after reviewing the generated comparisons and model limits. Describe the Power BI dashboard as completed only after building and validating it in Desktop.
