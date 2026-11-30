"""Accounting checks on generated results; raises on any failed invariant."""
import csv
import hashlib
import json
import math

def validate(db, root, dataset, seeds):
    checks = {}
    checks['foreign_keys'] = not db.execute('PRAGMA foreign_key_check').fetchall()
    checks['sqlite_integrity'] = db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    checks['four_source_variants'] = db.execute('SELECT COUNT(*) FROM source_file').fetchone()[0] == 4
    checks['positive_batch_capacities'] = db.execute("SELECT COUNT(*) FROM route_step WHERE lower(processing_unit)='batch' AND batch_max<=0").fetchone()[0] == 0
    checks['valid_recurring_releases'] = db.execute('SELECT COUNT(*) FROM release_stream WHERE wafers<=0 OR interval_min<=0 OR lots_per_release<=0 OR start_min<0').fetchone()[0] == 0
    checks['valid_engineering_releases'] = db.execute('SELECT COUNT(*) FROM engineering_release WHERE wafers<=0 OR release_min<0').fetchone()[0] == 0
    checks['source_hashes'] = all(hashlib.sha256((root/'data/raw'/r['filename']).read_bytes()).hexdigest()==r['sha256'] for r in db.execute('SELECT * FROM source_file'))
    checks['expected_experiment_count'] = db.execute('SELECT COUNT(*) FROM run').fetchone()[0] == 5*len(seeds)
    checks['occupancy_bounds'] = db.execute('SELECT COUNT(*) FROM v_equipment_kpis WHERE effective_occupancy < -1e-9 OR effective_occupancy>1.000000001').fetchone()[0] == 0
    checks['completion_bounds'] = db.execute('''SELECT COUNT(*) FROM lot_result l JOIN run r USING(run_id)
        WHERE l.completion_min<l.release_min OR l.completion_min>r.horizon_min''').fetchone()[0] == 0
    checks['all_runs_have_kpis'] = db.execute('SELECT COUNT(*) FROM v_run_kpis').fetchone()[0] == 5*len(seeds)
    counts=[]
    for r in db.execute('SELECT * FROM run'):
        config=json.loads(r['configuration'])
        expected=0
        for s in db.execute('SELECT * FROM release_stream WHERE dataset=?',(dataset,)):
            expected+=max(0,math.ceil((r['horizon_min']-s['start_min'])/(s['interval_min']/config['release_factor'])))*s['lots_per_release']
        expected+=db.execute('SELECT COUNT(*) FROM engineering_release WHERE dataset=? AND release_min<?',(dataset,r['horizon_min'])).fetchone()[0]
        actual=db.execute('SELECT COUNT(*) FROM lot_result WHERE run_id=?',(r['run_id'],)).fetchone()[0]
        counts.append(expected==actual)
    checks['release_count_reconciliation']=all(counts)
    checks['end_wip_reconciliation']=not db.execute('''
      SELECT w.run_id FROM wip_snapshot w JOIN run r USING(run_id)
      WHERE w.day*1440=r.horizon_min AND w.lots !=
      (SELECT COUNT(*) FROM lot_result l WHERE l.run_id=w.run_id AND l.business=w.business AND l.completion_min IS NULL)
      LIMIT 1''').fetchall()
    csv_tables={'capacity.csv':'v_capacity','run_kpis.csv':'v_run_kpis',
                'equipment_kpis.csv':'v_equipment_kpis','lots.csv':'lot_result',
                'runs.csv':'run','wip_daily.csv':'wip_snapshot'}
    for file,table in csv_tables.items():
        with (root/'outputs'/file).open(newline='') as f:
            n=sum(1 for _ in csv.DictReader(f))
        checks['csv_rows_'+file]=n==db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
    result={'passed':all(checks.values()),'checks':checks,
            'counts':{table:db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                      for table in ['source_row','tool_group','route_step','engineering_release','run','lot_result']}}
    (root/'outputs/validation.json').write_text(json.dumps(result,indent=2))
    if not result['passed']:
        raise AssertionError(f'Validation failures: {[k for k,v in checks.items() if not v]}')
    return result
