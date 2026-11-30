PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS source_file(dataset TEXT PRIMARY KEY, filename TEXT, sha256 TEXT);
CREATE TABLE IF NOT EXISTS source_row(dataset TEXT, sheet TEXT, row_number INTEGER, payload TEXT,
 PRIMARY KEY(dataset,sheet,row_number));
CREATE TABLE IF NOT EXISTS tool_group(
 dataset TEXT, tool_group TEXT, area TEXT, tools INTEGER CHECK(tools>0),
 load_min REAL, unload_min REAL, availability REAL CHECK(availability>0 AND availability<=1),
 PRIMARY KEY(dataset,tool_group));
CREATE TABLE IF NOT EXISTS route_step(
 dataset TEXT, route TEXT, step INTEGER, tool_group TEXT, processing_unit TEXT,
 mean_min REAL, offset_min REAL, cascade_min REAL, batch_min REAL, batch_max REAL,
 setup_min REAL, sampling REAL CHECK(sampling BETWEEN 0 AND 1),
 PRIMARY KEY(dataset,route,step),
 FOREIGN KEY(dataset,tool_group) REFERENCES tool_group(dataset,tool_group));
CREATE TABLE IF NOT EXISTS release_stream(
 dataset TEXT, stream TEXT, route TEXT, priority INTEGER, wafers INTEGER,
 start_min REAL, interval_min REAL, lots_per_release INTEGER, business TEXT,
 PRIMARY KEY(dataset,stream));
CREATE TABLE IF NOT EXISTS engineering_release(
 dataset TEXT, lot_id TEXT, route TEXT, priority INTEGER, wafers INTEGER,
 release_min REAL, PRIMARY KEY(dataset,lot_id));
CREATE TABLE IF NOT EXISTS run(
 run_id TEXT PRIMARY KEY, dataset TEXT, scenario TEXT, seed INTEGER,
 horizon_min REAL, warmup_min REAL, tools_added INTEGER, configuration TEXT);
CREATE TABLE IF NOT EXISTS lot_result(
 run_id TEXT REFERENCES run(run_id), lot_id INTEGER, route TEXT, business TEXT,
 wafers INTEGER, release_min REAL, completion_min REAL,
 PRIMARY KEY(run_id,lot_id));
CREATE TABLE IF NOT EXISTS resource_result(
 run_id TEXT REFERENCES run(run_id), tool_group TEXT, tools INTEGER,
 busy_min REAL, starts INTEGER, wait_min REAL, PRIMARY KEY(run_id,tool_group));
CREATE TABLE IF NOT EXISTS wip_snapshot(
 run_id TEXT REFERENCES run(run_id), day INTEGER, business TEXT, lots INTEGER,
 PRIMARY KEY(run_id,day,business));
