DROP VIEW IF EXISTS v_run_kpis;
CREATE VIEW v_run_kpis AS
WITH completions AS (
 SELECT r.run_id, COUNT(l.lot_id) completed_lots, COALESCE(SUM(l.wafers),0) completed_wafers,
 AVG((l.completion_min-l.release_min)/1440.0) cycle_time_days
 FROM run r LEFT JOIN lot_result l ON r.run_id=l.run_id
 AND l.completion_min>r.warmup_min AND l.completion_min<=r.horizon_min
 GROUP BY r.run_id
), wip AS (
 SELECT w.run_id, SUM(w.lots)*1.0/COUNT(DISTINCT w.day) mean_daily_wip_lots
 FROM wip_snapshot w JOIN run r USING(run_id)
 WHERE w.day*1440>r.warmup_min GROUP BY w.run_id
)
SELECT r.*, c.completed_lots,c.completed_wafers,c.cycle_time_days,
 c.completed_wafers*10080.0/(r.horizon_min-r.warmup_min) throughput_wafers_week,
 w.mean_daily_wip_lots
FROM run r JOIN completions c USING(run_id) LEFT JOIN wip w USING(run_id);
DROP VIEW IF EXISTS v_equipment_kpis;
CREATE VIEW v_equipment_kpis AS
SELECT e.*,r.dataset,r.scenario,r.seed,
 e.busy_min/(e.tools*(r.horizon_min-r.warmup_min)) effective_occupancy,
 e.wait_min/NULLIF(e.starts,0) mean_queue_min_started
FROM resource_result e JOIN run r USING(run_id);
-- Occupancy includes availability derating; it is not measured productive utilization.
-- Cycle time covers completions in the window, including pre-window releases.
