# Analysis results — HVLM_E

These are model-derived estimates and simulated outcomes, not historical fab performance.

## Capacity screen

The highest HVM direct-load tool group is **Implant_90**, at **96.8%** of estimated effective capacity. This full-batch planning screen excludes engineering demand and rework. A ratio over 100% indicates a direct-load capacity deficit under these assumptions.

The integer allocation search selected **{"Implant_90": 1, "Litho_BE_110": 1}** from the six highest-load groups, with a two-tool budget. Its objective minimizes the maximum HVM load ratio. It does not guarantee the highest simulated throughput or a global optimum.

## Simulation comparison

| Scenario | Wafers/week | 95% CI half-width | Cycle days | Daily WIP lots |
|---|---:|---:|---:|---:|
| add_two_tools | 10221.4 | 24.7 | 20.33 | 1278.3 |
| hvm_release_90pct | 9229.1 | 17.1 | 19.89 | 1135.8 |
| shared_fifo | 9768.5 | 22.5 | 22.13 | 1412.2 |
| shared_priority | 9761.9 | 5.5 | 22.06 | 1409.2 |
| td_reserved | 5097.9 | 22.9 | 46.66 | 3288.5 |

The selected two-tool scenario changes mean simulated throughput by **+4.7%** versus shared priority. This is a conditional model result, not a realized manufacturing gain.

The baseline's highest mean queue delay is **Implant_90**, at **3985.6 minutes** for operations starting in the observation window, with **100.0%** modeled occupancy. Compare this observed simulation congestion with the direct HVM capacity ranking; engineering demand and reentrant arrivals can change the constraint.

Cycle time is completion-conditioned: long unfinished lots are censored and remain in WIP. The model starts empty; the configured warmup is not proof of steady state. Confidence intervals reflect random service/sampling variation across independent seeds, not uncertainty in model assumptions.

## Root-cause interpretation

Use `capacity.csv` to distinguish direct demand from installed capacity and maintenance/breakdown derating. Use `equipment_kpis.csv` to compare modeled occupancy and queue delay. High queue delay with high occupancy supports a congestion hypothesis; high load alone does not prove the observed throughput constraint. Reentrant flows can shift congestion after capacity is added.

Compare shared versus TD reservation using `business_kpis.csv`: aggregate throughput can hide harm to engineering lots or HVM. TD reservation removes one server from HVM at each engineering-used group with at least two tools. Single-tool groups remain shared. Lower release rates are applied to HVM only; TD schedules remain fixed.

## Limits before operational use

The simulator uses fractional full-batch capacity rather than physical batch formation, availability-stretched service rather than explicit failure/PM calendars, fixed mean transport, and per-visit setup means rather than sequence-dependent setup matrices. Rework, lot-to-lens dedication, critical queue-time constraints, superhot tool reservation, counter-based PM and variable due-date sheets are not modeled. These simplifications can materially change bottleneck rankings and cycle times. Validate against a qualified fab simulator before using results for production decisions.
