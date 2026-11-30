-- Run against outputs/manufacturing.db after the Python pipeline.

-- 1. Direct HVM capacity constraints; variants are separate alternatives.
SELECT tool_group,area,tools,availability,demand_min_day,effective_min_day,
       ROUND(load_ratio*100,2) load_pct,
       MAX(0,required_tools_at_100pct-tools) additional_tools_for_direct_load
FROM v_capacity WHERE dataset='HVLM_E' ORDER BY load_ratio DESC LIMIT 15;

-- 2. Which routes/streams contribute demand to each tool group?
SELECT tool_group,stream,business,
       SUM(lots_per_day*expected_tool_min_per_lot) demand_min_day
FROM v_stream_step_load WHERE dataset='HVLM_E'
GROUP BY tool_group,stream,business ORDER BY demand_min_day DESC;

-- 3. Maintenance/breakdown sensitivity, independent of direct workload.
SELECT tool_group,area,tools,availability,
       tools*1440*(1-availability) modeled_capacity_loss_min_day
FROM tool_group WHERE dataset='HVLM_E' ORDER BY modeled_capacity_loss_min_day DESC;

-- 4. Simulated congestion versus direct planning load.
SELECT e.scenario,e.seed,e.tool_group,e.effective_occupancy,
       e.mean_queue_min_started,c.load_ratio direct_hvm_load
FROM v_equipment_kpis e JOIN v_capacity c USING(dataset,tool_group)
WHERE e.dataset='HVLM_E' AND e.scenario='shared_priority'
ORDER BY e.mean_queue_min_started DESC LIMIT 20;

-- 5. Scenario comparison. Three seeds are three replications, not additive output.
SELECT scenario,COUNT(*) replications,
       AVG(throughput_wafers_week) wafers_week,
       AVG(cycle_time_days) cycle_days,AVG(mean_daily_wip_lots) wip_lots
FROM v_run_kpis GROUP BY scenario ORDER BY wafers_week DESC;

-- 6. TD versus HVM tradeoffs; unfinished lots reveal cycle-time censoring.
SELECT r.scenario,r.seed,l.business,
 COUNT(CASE WHEN l.completion_min>r.warmup_min THEN 1 END) completed_lots,
 AVG(CASE WHEN l.completion_min>r.warmup_min THEN
     (l.completion_min-l.release_min)/1440 END) cycle_days,
 SUM(CASE WHEN l.completion_min IS NULL THEN 1 ELSE 0 END) unfinished_lots
FROM run r JOIN lot_result l USING(run_id)
GROUP BY r.scenario,r.seed,l.business;

-- 7. Conditional capacity forecast: same product mix, direct HVM demand +10%.
-- This is a planning sensitivity, not a simulated throughput forecast.
SELECT tool_group,tools,load_ratio current_load_ratio,
       load_ratio*1.10 forecast_load_ratio,
       MAX(0,demand_min_day*1.10-effective_min_day) shortage_min_day
FROM v_capacity WHERE dataset='HVLM_E' ORDER BY forecast_load_ratio DESC;
