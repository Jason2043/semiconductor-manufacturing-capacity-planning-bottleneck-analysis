# Data, calculations and model boundaries

## Source evidence

The four supplied workbooks are model variants, identified from their filenames: HVLM, HVLM_E, LVHM, LVHM_E. The generic-format document's introduction describes dataset numbers differently from the workbook filenames. This project uses **filenames and actual sheet contents**, rather than inferring the mix from that introduction. `_E` variants include explicit engineering release schedules and engineering routes.

The generic-format documentation defines processing units, timing units, release intervals, batch sizes, priorities, PM and breakdown parameters. These definitions are data evidence. Any document directions about other tools do not override the user's request.

The reader handles shared strings, inline strings, sparse cells and numeric values. Empty formatted rows do not become records. Duplicate headers such as `OFFSET` are renamed `OFFSET_2`. Original workbooks are copied without modification and hashed. Formula cells, if present, use stored cached values; Excel formulas are not recalculated. The importer is intentionally tailored to these supplied workbooks, rather than an arbitrary Excel engine.

## Table grains and lineage

| Table | Grain and meaning |
|---|---|
| source_file | One workbook variant; filename and SHA-256 |
| source_row | One nonempty data row per sheet; source row number and JSON payload |
| tool_group | One group per variant; installed tools, handling time, estimated availability |
| route_step | One route step per variant; times normalized to minutes |
| release_stream | One recurring HVM lot-type stream; engineering templates with missing intervals are excluded |
| engineering_release | One explicitly scheduled engineering lot; engineering sheets only |
| run | One scenario × seed for one variant and horizon |
| lot_result | One released lot per run; null completion means unfinished at horizon |
| resource_result | One tool group per run; observation-window busy occupancy and start/queue aggregates |
| wip_snapshot | One business segment × calendar-day endpoint per run |

No joins use tool-group labels across variants without the dataset key. The original Excel release date is an epoch: the earliest recurring start is simulation minute zero. The source's old calendar dates are **not** presented as current actuals. All simulation times are elapsed minutes; day 1 is minute 1440.

The alternative `Lotrelease - variable due dates` sheets are staged for lineage but not combined with recurring release streams: combining them would double-count alternative release descriptions. Due-date performance is not reported.

## Capacity formulas

For a constant stream, `lots/day = lots_per_release × 1440 / interval_min`.

Expected direct step demand, before availability:

- Lot processing: mean processing minutes.
- Wafer processing without cascade: mean × wafers per lot.
- Wafer processing with cascade: mean + (wafers − 1) × cascade interval.
- Batch processing: mean × wafers / maximum batch wafers, assuming full batches.
- Add mean setup time plus group loading and unloading time per visited lot-step.
- Multiply by sampling probability. Blank sampling means 100%; explicit zero means zero.

`demand_min/day = Σ(lots/day × expected minutes/lot-step)`.

Breakdown availability for each matching area/group event is `MTTF/(MTTF+MTTR)`. For each matching calendar PM, the approximation is `max(0.01, 1 − mean PM duration / PM interval)`. Multiplying these factors estimates net availability; overlapping events are not modeled. Counter-based PM is excluded and counted in the source manifest (event-group matches).

`effective capacity = tools × 1440 × availability`.

`load ratio = direct HVM demand / effective capacity`.

`required tools = ceil(demand / (1440 × availability))`.

The HVM screen excludes explicit engineering demand and rework visits, so it is not a complete fab-capacity commitment. It is a consistent planning comparison under documented approximations. Availability includes only matching source events and should not be interpreted as observed OEE.

## Simulation

The event heap processes releases, step arrivals, service completions and day-end WIP snapshots. Each tool group has an integer number of parallel servers. Each lot traverses the source route in step order and may revisit the same group. Sampling decides whether each step is executed.

Processing time is sampled uniformly from `[mean − offset, mean + offset]`, with a zero lower clamp. Wafer, cascade and batch conversions match the planning formulas. Setup and handling means are added, then the complete service time is divided by availability. A fixed 7.5-minute transport delay precedes every executed step, including the first. This matches the source mean, but does not model transport variability.

This is a **capacity-equivalent** model: fractional batch work is processed as lot work. It does not wait for actual batch formation or hold a physical full-batch chamber for the original batch duration. Cycle-time and queue predictions are therefore approximate, especially at low batch fill.

Shared priority dispatch uses descending source lot priority with FIFO ties. FIFO ignores priority. “SuperHotLot” retains its numeric priority but does not reserve downstream equipment. Priority cannot preempt an operation already in progress. TD and HVM use the same eligibility groups.

| Scenario | Change from shared priority |
|---|---|
| shared_priority | Baseline; all eligible tools shared |
| shared_fifo | FIFO dispatch, ignoring lot priority |
| td_reserved | One tool reserved to TD at each TD-used group having >1 tools; other tools reserved to HVM; single-tool groups stay shared |
| add_two_tools | Integer allocation chosen by the HVM direct-load screen; same eligibility/availability |
| hvm_release_90pct | HVM recurring release rate ×0.9; fixed TD schedule unchanged |

Seeds are independent replications. The same seed across scenarios does not guarantee matched common random numbers, because scheduling changes random draw order. Confidence intervals use the Student-t multiplier across replications (implemented for 2–10 seeds); one replication produces no CI. They describe Monte Carlo variation only.

## KPI semantics

| KPI | Definition |
|---|---|
| Throughput, wafers/week | Wafers completed after warmup and through horizon ×10080 / observation minutes |
| Cycle time, days | Mean `(completion − release)/1440` for lots completed in observation window; includes lots released before warmup |
| WIP lots | Released and unfinished at a daily snapshot; output mean averages post-warmup daily endpoint totals |
| Effective occupancy | Availability-stretched occupied server minutes overlapping the observation window / installed server-minutes in that window |
| Mean queue minutes, started | Queue wait for operations starting in observation window / their start count; may include queue time before warmup |
| Unfinished lots | Released lots with no completion by horizon; reported to expose censoring |

Busy intervals are clipped at both warmup and horizon. Work started before warmup can contribute busy time during the observation window. Unfinished service intervals contribute occupancy through horizon. Starts and queue aggregates use start timestamps rather than completion timestamps.

WIP is an endpoint sample average, not an exact time-weighted WIP integral. Cycle time is completion-conditioned; never use it alone to claim that an overloaded scenario has improved. Little's Law is not asserted as an exact reconciliation for these finite-horizon, sampled, censored statistics.

## Allocation optimization

The search enumerates all two-tool allocations (21 combinations) across the top six direct HVM load groups. It minimizes the maximum group load ratio under an equal-cost budget. The solution is exact **within that candidate set and simplified objective**. It is not a global equipment design, a cost-benefit optimum, or simulation optimization. The chosen allocation is evaluated in a separate simulation scenario.

## Validation and extension

Run `python3 -m unittest discover -s tests -v`. Tests verify known deterministic service/cycle times, reentrant flow and censoring, warmup occupancy clipping, zero sampling, overload occupancy bounds and WIP conservation, TD/shared release conservation, and time-unit/capacity conversions.

The completed dataset run additionally checks SQLite relationships, source hashes, positive capacities, probability ranges, release/completion accounting, occupancy bounds, scenario counts and exported row counts. See `outputs/validation.json` for the actual generated-data check results.

Before operational use, extend physical batching, sequence-dependent setup transitions, explicit failure and PM calendars including counter PM, source rework loops and dedication, critical queue-time rules, downstream superhot reservations, realistic transport and due-date policy. Establish steady state through longer horizons and warmup sensitivity; calibrate against a reference simulator or measured event history. No throughput improvement should be called realized or causal from this prototype alone.
