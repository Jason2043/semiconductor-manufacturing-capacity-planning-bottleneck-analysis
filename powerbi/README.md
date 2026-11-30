# Power BI reporting package

The generated CSVs, Power Query function, typed import expressions, DAX measures and theme are ready for a native report build. **No `.pbix` or published dashboard has been created or validated in Power BI Desktop in this environment.** The companion `outputs/dashboard.html` previews the project's results independently.

## Build steps

1. Copy this project or its `outputs` and `powerbi` folders to a computer with Power BI Desktop.
2. In Power Query, create a text parameter `OutputFolder` pointing to the copied `outputs` directory.
3. Create a blank query named `LoadProjectCsv`; paste the function from `load_csv.pq` into Advanced Editor. Disable loading this helper.
4. Create separate queries named **Runs**, **RunKpis**, **Equipment**, **Wip**, **Business**, **Capacity**, and **Scenarios**. Paste the corresponding expression from `queries.pq` into each query. The expressions are separate queries, not one combined M script.
5. Close and apply. Create the relationships below and turn off automatic relationships if they create ambiguous paths.
6. Add the measures from `measures.dax` individually. Format percentages to one decimal, times to two decimals, counts to whole numbers.
7. Import `theme.json` using the report theme import command. Build the pages below and save as `Semiconductor_Capacity.pbix`.

Microsoft's references describe the [Text/CSV connector](https://learn.microsoft.com/en-us/power-query/connectors/text-csv) and [report theme import](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-report-themes).

## Model relationships

| One side | Many side | Filter direction |
|---|---|---|
| Runs[run_id] | RunKpis[run_id] | Runs → RunKpis (set 1:many explicitly despite unique result rows) |
| Runs[run_id] | Equipment[run_id] | Runs → Equipment |
| Runs[run_id] | Wip[run_id] | Runs → Wip |
| Runs[run_id] | Business[run_id] | Runs → Business |

Capacity is independent because its grain includes four alternative input variants. Use a **single-select Capacity[dataset] slicer**, default HVLM_E. Do not sum capacities across variants. Scenarios is an independent summary table; it contains mean/CI results for the one variant selected when generating the project. Do not join it to Runs on scenario: that would create a second filter path.

All simulation-page slicers and axes should use **Runs[scenario]**, **Runs[seed]**, and **Runs[dataset]**. This allows the baseline DAX measure to replace the scenario filter correctly. Capacity-page slicers are independent and should not be synced to simulation pages.

## Report pages

Use a 16:9 canvas, navy headings, pale background, white panels and teal accents. Display “SIMULATED / SMT2020” on every page.

### 1 — Manufacturing overview

- Slicers: Runs dataset, scenario (single-select), optional seed.
- Cards: Throughput Wafers per Week, Cycle Time Days, Mean Daily WIP Lots, Throughput Change vs Baseline.
- Line chart: Wip day vs Daily WIP Lots; business legend optional. Filter days greater than 40 for the default observation window, or show all days and label the warmup.
- Bar chart: Equipment tool_group vs Mean Queue Minutes Started, top 10 descending.
- Footer: cycle time is completion-conditioned; WIP is daily endpoint sampling.

### 2 — Capacity and bottlenecks

- Slicer: Capacity dataset, single-select.
- Matrix: area, tool_group, tools, availability, demand_min_day, effective_min_day, Direct HVM Load Ratio. Sort load descending.
- Bar chart: top 10 tool groups vs Direct HVM Load Ratio; reference line 100%.
- Forecast comparison: current Direct HVM Load Ratio vs Forecast Direct HVM Load Plus10Pct.
- Footer: HVM-only direct-load planning; engineering/rework excluded; full-batch assumption. +10% is demand sensitivity, not simulated throughput.

### 3 — Scenarios and TD sharing

- Chart: Runs scenario vs Throughput Wafers per Week. Use Runs filters; avoid aggregation of seeds as additional production.
- Matrix: Runs scenario and Business business vs Business Wafers per Week, Business Cycle Days, Unfinished Lots per Replication.
- Summary table: Scenarios scenario, throughput_wafers_week, throughput_ci95_halfwidth and replications. Do not imply that this disconnected summary responds to seed or scenario slicers; disable their interactions with this visual and title it “All generated scenarios / all replications.”
- Footer: TD reservation is one server per TD-used multiserver group; tool additions come from an HVM direct-load allocation search.

## Acceptance checks in Desktop

- Baseline cards match `run_kpis.csv` aggregated over the selected seeds. Throughput averages seeds; it must not sum them.
- A single run/seed's completed count matches the SQL view exactly.
- The capacity matrix shows only one dataset. Check its top tool group against `outputs/analysis.md`.
- Scenario and seed slicers filter all simulation fact tables, and the baseline delta remains stable when changing the scenario.
- Business metrics separate TD from HVM and retain unfinished-lot counts.
- Blank cycle time for zero completions remains blank, rather than appearing as zero days.
- Refresh after rerunning Python; confirm the OutputFolder parameter points to the regenerated files.

M/DAX expressions are supplied as source and were reviewed for table/column consistency. Native query refresh, DAX execution, relationships, visuals and interactions require the Desktop acceptance checks above.
