-- Direct-visit planning approximation. Minutes, lots, wafers are explicit.
-- Batch tools assume full batches; setups charged every visited step.
-- Sampling is included; rework loops are excluded from this planning bound.
DROP VIEW IF EXISTS v_stream_step_load;
CREATE VIEW v_stream_step_load AS
SELECT r.dataset, r.stream, r.business, s.tool_group,
 r.lots_per_release * 1440.0 / r.interval_min AS lots_per_day,
 s.sampling * (
 CASE lower(s.processing_unit)
  WHEN 'wafer' THEN CASE WHEN s.cascade_min>0
    THEN s.mean_min + (r.wafers-1)*s.cascade_min ELSE s.mean_min*r.wafers END
  WHEN 'batch' THEN s.mean_min*r.wafers/s.batch_max
  ELSE s.mean_min END + s.setup_min + t.load_min + t.unload_min
 ) AS expected_tool_min_per_lot
FROM release_stream r JOIN route_step s ON r.dataset=s.dataset AND r.route=s.route
JOIN tool_group t ON s.dataset=t.dataset AND s.tool_group=t.tool_group;
DROP VIEW IF EXISTS v_capacity;
CREATE VIEW v_capacity AS
WITH demand AS (
 SELECT dataset,tool_group,SUM(lots_per_day*expected_tool_min_per_lot) demand_min_day
 FROM v_stream_step_load GROUP BY dataset,tool_group
)
SELECT t.*, COALESCE(d.demand_min_day,0) demand_min_day,
 t.tools*1440*t.availability effective_min_day,
 COALESCE(d.demand_min_day,0)/(t.tools*1440*t.availability) load_ratio,
 CAST(COALESCE(d.demand_min_day,0)/(1440*t.availability) AS INTEGER)
 + (COALESCE(d.demand_min_day,0)/(1440*t.availability) >
 CAST(COALESCE(d.demand_min_day,0)/(1440*t.availability) AS INTEGER)) required_tools_at_100pct
FROM tool_group t LEFT JOIN demand d USING(dataset,tool_group);
