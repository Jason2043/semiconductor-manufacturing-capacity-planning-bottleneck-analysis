// Create SEPARATE blank queries with the names below.
// Each expression calls the LoadProjectCsv function in load_csv.pq.

// Runs
LoadProjectCsv("runs.csv", {{"seed",Int64.Type},{"horizon_min",type number},{"warmup_min",type number},{"tools_added",Int64.Type}})

// RunKpis
LoadProjectCsv("run_kpis.csv", {{"seed",Int64.Type},{"horizon_min",type number},{"warmup_min",type number},{"tools_added",Int64.Type},{"completed_lots",Int64.Type},{"completed_wafers",Int64.Type},{"cycle_time_days",type number},{"throughput_wafers_week",type number},{"mean_daily_wip_lots",type number}})

// Equipment
LoadProjectCsv("equipment_kpis.csv", {{"tools",Int64.Type},{"busy_min",type number},{"starts",Int64.Type},{"wait_min",type number},{"seed",Int64.Type},{"effective_occupancy",type number},{"mean_queue_min_started",type number}})

// Wip
LoadProjectCsv("wip_daily.csv", {{"day",Int64.Type},{"lots",Int64.Type}})

// Business
LoadProjectCsv("business_kpis.csv", {{"completed_lots",Int64.Type},{"throughput_wafers_week",type number},{"cycle_time_days",type number},{"unfinished_lots",Int64.Type}})

// Capacity
LoadProjectCsv("capacity.csv", {{"tools",Int64.Type},{"load_min",type number},{"unload_min",type number},{"availability",type number},{"demand_min_day",type number},{"effective_min_day",type number},{"load_ratio",type number},{"required_tools_at_100pct",Int64.Type}})

// Scenarios
LoadProjectCsv("scenario_summary.csv", {{"replications",Int64.Type},{"throughput_wafers_week",type number},{"throughput_ci95_halfwidth",type number},{"cycle_time_days",type number},{"mean_daily_wip_lots",type number}})
