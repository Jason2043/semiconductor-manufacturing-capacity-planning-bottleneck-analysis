"""Run: python3 src/project.py --source '/path/to/SMT_2020 - Final'"""
import argparse
import csv
import html
import itertools
import json
import math
import sqlite3
import statistics
from pathlib import Path
from ingest import ingest
from simulation import simulate
from validate import validate

ROOT = Path(__file__).resolve().parents[1]

def export(db, query, filename):
    cur=db.execute(query)
    with (ROOT/'outputs'/filename).open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow([c[0] for c in cur.description])
        writer.writerows(cur)

def optimize(db,dataset,budget=2,candidates=6):
    """Enumerate integer allocations to minimize max HVM direct-load ratio.

    Exact within the shortlist; not a global or simulated throughput optimum.
    Equal tool cost; unchanged qualification and availability assumed.
    """
    rows=[dict(r) for r in db.execute('SELECT * FROM v_capacity WHERE dataset=? ORDER BY load_ratio DESC',(dataset,))]
    names=[r['tool_group'] for r in rows[:candidates]]
    best=None
    scores=[]
    for picks in itertools.combinations_with_replacement(names,budget):
        allocation={g:picks.count(g) for g in set(picks)}
        score=max(r['demand_min_day']/((r['tools']+allocation.get(r['tool_group'],0))*1440*r['availability']) for r in rows)
        scores.append({'allocation':json.dumps(allocation,sort_keys=True),'max_hvm_load_ratio':score})
        if best is None or score<best[0]:
            best=score,allocation
    with (ROOT/'outputs/allocation_search.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['allocation','max_hvm_load_ratio']);w.writeheader();w.writerows(sorted(scores,key=lambda x:x['max_hvm_load_ratio']))
    return best[1]

def summarize(db):
    groups={}
    for r in db.execute('SELECT * FROM v_run_kpis ORDER BY scenario,seed'):
        groups.setdefault(r['scenario'],[]).append(dict(r))
    summary=[]
    for scenario,rows in groups.items():
        values=[r['throughput_wafers_week'] for r in rows]
        n=len(values)
        # Student-t for supported default replication counts; no normal CI for n=1.
        tcrit={2:12.706,3:4.303,4:3.182,5:2.776,6:2.571,7:2.447,8:2.365,9:2.306,10:2.262}
        se=statistics.stdev(values)/math.sqrt(n) if n>1 else None
        half=tcrit[n]*se if n in tcrit else None
        summary.append(dict(scenario=scenario,replications=n,
            throughput_wafers_week=statistics.mean(values),
            throughput_ci95_halfwidth=half,
            cycle_time_days=statistics.mean([r['cycle_time_days'] for r in rows if r['cycle_time_days'] is not None]) if any(r['cycle_time_days'] is not None for r in rows) else None,
            mean_daily_wip_lots=statistics.mean([r['mean_daily_wip_lots'] for r in rows])))
    with (ROOT/'outputs/scenario_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    return summary

def report(db,dataset,summary,allocation):
    bottlenecks=[dict(r) for r in db.execute('SELECT * FROM v_capacity WHERE dataset=? ORDER BY load_ratio DESC LIMIT 10',(dataset,))]
    text=f'''# Analysis results — {dataset}

These are model-derived estimates and simulated outcomes, not historical fab performance.

## Capacity screen

The highest HVM direct-load tool group is **{bottlenecks[0]['tool_group']}**, at **{bottlenecks[0]['load_ratio']:.1%}** of estimated effective capacity. This full-batch planning screen excludes engineering demand and rework. A ratio over 100% indicates a direct-load capacity deficit under these assumptions.

The integer allocation search selected **{json.dumps(allocation,sort_keys=True)}** from the six highest-load groups, with a two-tool budget. Its objective minimizes the maximum HVM load ratio. It does not guarantee the highest simulated throughput or a global optimum.

## Simulation comparison

| Scenario | Wafers/week | 95% CI half-width | Cycle days | Daily WIP lots |
|---|---:|---:|---:|---:|
'''
    for r in summary:
        ci=f"{r['throughput_ci95_halfwidth']:.1f}" if r['throughput_ci95_halfwidth'] is not None else 'unavailable'
        ct=f"{r['cycle_time_days']:.2f}" if r['cycle_time_days'] is not None else 'no completions'
        text+=f"| {r['scenario']} | {r['throughput_wafers_week']:.1f} | {ci} | {ct} | {r['mean_daily_wip_lots']:.1f} |\n"
    baseline=next(r for r in summary if r['scenario']=='shared_priority')
    expanded=next(r for r in summary if r['scenario']=='add_two_tools')
    gain=expanded['throughput_wafers_week']/baseline['throughput_wafers_week']-1 if baseline['throughput_wafers_week'] else 0
    congested=db.execute('''SELECT tool_group,AVG(effective_occupancy) occupancy,
      SUM(wait_min)/SUM(starts) queue_min FROM v_equipment_kpis
      WHERE scenario='shared_priority' AND starts>0 GROUP BY tool_group
      ORDER BY queue_min DESC LIMIT 1''').fetchone()
    text+=f"\nThe selected two-tool scenario changes mean simulated throughput by **{gain:+.1%}** versus shared priority. This is a conditional model result, not a realized manufacturing gain.\n"
    text+=f"\nThe baseline's highest mean queue delay is **{congested['tool_group']}**, at **{congested['queue_min']:.1f} minutes** for operations starting in the observation window, with **{congested['occupancy']:.1%}** modeled occupancy. Compare this observed simulation congestion with the direct HVM capacity ranking; engineering demand and reentrant arrivals can change the constraint.\n"
    text+='''
Cycle time is completion-conditioned: long unfinished lots are censored and remain in WIP. The model starts empty; the configured warmup is not proof of steady state. Confidence intervals reflect random service/sampling variation across independent seeds, not uncertainty in model assumptions.

## Root-cause interpretation

Use `capacity.csv` to distinguish direct demand from installed capacity and maintenance/breakdown derating. Use `equipment_kpis.csv` to compare modeled occupancy and queue delay. High queue delay with high occupancy supports a congestion hypothesis; high load alone does not prove the observed throughput constraint. Reentrant flows can shift congestion after capacity is added.

Compare shared versus TD reservation using `business_kpis.csv`: aggregate throughput can hide harm to engineering lots or HVM. TD reservation removes one server from HVM at each engineering-used group with at least two tools. Single-tool groups remain shared. Lower release rates are applied to HVM only; TD schedules remain fixed.

## Limits before operational use

The simulator uses fractional full-batch capacity rather than physical batch formation, availability-stretched service rather than explicit failure/PM calendars, fixed mean transport, and per-visit setup means rather than sequence-dependent setup matrices. Rework, lot-to-lens dedication, critical queue-time constraints, superhot tool reservation, counter-based PM and variable due-date sheets are not modeled. These simplifications can materially change bottleneck rankings and cycle times. Validate against a qualified fab simulator before using results for production decisions.
'''
    (ROOT/'outputs/analysis.md').write_text(text)
    maxload=max(r['load_ratio'] for r in bottlenecks)
    bars=''.join(f'<div class="barrow"><span>{html.escape(r["tool_group"])}</span><div><i style="width:{100*r["load_ratio"]/maxload:.1f}%"></i></div><b>{r["load_ratio"]:.0%}</b></div>' for r in bottlenecks)
    rows=''.join('<tr>'+''.join(f'<td>{html.escape(str(r[k])) if isinstance(r[k],str) else (f"{r[k]:,.1f}" if r[k] is not None else "—")}</td>' for k in ['scenario','throughput_wafers_week','cycle_time_days','mean_daily_wip_lots'])+'</tr>' for r in summary)
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Semiconductor capacity analysis</title><style>
body{font:16px system-ui;background:#eef3f8;color:#152a43;margin:0}main{max-width:1120px;margin:auto;padding:36px}h1{font-size:32px;max-width:850px}h2{font-size:22px}.tag{color:#0c7180;font-weight:700;letter-spacing:2px}section{background:white;border-radius:16px;padding:26px;margin:24px 0;box-shadow:0 4px 20px #1231}p{line-height:1.6}.barrow{display:grid;grid-template-columns:190px 1fr 60px;gap:18px;align-items:center;margin:14px 0}.barrow div{background:#eaf0f5;height:18px;border-radius:4px}i{display:block;background:#168c9b;height:18px;border-radius:4px}table{border-collapse:collapse;width:100%}td,th{padding:14px;text-align:left;border-bottom:1px solid #dce4ec}.note{color:#53677a;font-size:14px}.scroll{overflow:auto}@media(max-width:640px){main{padding:18px}.barrow{grid-template-columns:130px 1fr 45px;font-size:12px;gap:8px}section{padding:18px}}</style><main>
<div class="tag">SMT2020 / CAPACITY INTELLIGENCE</div><h1>Semiconductor Manufacturing Capacity Planning &amp; Bottleneck Analysis</h1>
<p>SQL capacity screening · Python discrete-event simulation · HVM and technology development</p>
<section><h2>Direct HVM capacity pressure</h2><p class="note">Demand / effective capacity. Engineering demand is excluded from this planning screen. Full-batch approximation.</p>'''+bars+'''</section><section><h2>Scenario comparison</h2><p class="note">Simulated results; replication means. Cycle time includes completed lots only. See analysis.md for intervals and model limitations.</p><div class="scroll"><table><thead><tr><th>Scenario</th><th>Wafers / week</th><th>Cycle days</th><th>WIP lots</th></tr></thead><tbody>'''+rows+'''</tbody></table></div></section><p class="note">This local HTML report is a companion preview. Power BI import queries, DAX and report specifications are in the powerbi folder.</p></main></html>'''
    (ROOT/'outputs/dashboard.html').write_text(page)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--dataset',default='HVLM_E',choices=['HVLM','HVLM_E','LVHM','LVHM_E'])
    p.add_argument('--days',type=int,default=120)
    p.add_argument('--warmup',type=int,default=40)
    p.add_argument('--seeds',type=int,nargs='+',default=[11,22,33])
    p.add_argument('--rebuild',action='store_true',help='Replace the generated project database')
    args=p.parse_args()
    if not 0<=args.warmup<args.days or len(set(args.seeds))!=len(args.seeds):
        p.error('Require 0 <= warmup < days and distinct seeds')
    output=ROOT/'outputs';output.mkdir(exist_ok=True)
    path=output/'manufacturing.db'
    if path.exists():
        if not args.rebuild:
            p.error('Database exists. Use --rebuild to replace generated results.')
        path.unlink()
    db=sqlite3.connect(path);db.row_factory=sqlite3.Row
    for name in ['01_schema.sql','02_capacity.sql','03_kpis.sql']:
        db.executescript((ROOT/'sql'/name).read_text())
    print('Importing four source variants...',flush=True)
    ingest(db,args.source,ROOT)
    check=db.execute('PRAGMA foreign_key_check').fetchall()
    if check:
        raise ValueError(f'Broken source relationships: {check[:5]}')
    allocation=optimize(db,args.dataset)
    scenarios=[('shared_priority',{}),('shared_fifo',{'dispatch':'fifo'}),
               ('td_reserved',{'dedicated':True}),('add_two_tools',{'additions':allocation}),
               ('hvm_release_90pct',{'release_factor':.9})]
    for name,options in scenarios:
        for seed in args.seeds:
            print(f'Simulating {name}, seed {seed}...',flush=True)
            simulate(db,args.dataset,name,seed,args.days,args.warmup,**options)
    exports={
      'capacity.csv':'SELECT * FROM v_capacity',
      'run_kpis.csv':'SELECT * FROM v_run_kpis',
      'equipment_kpis.csv':'SELECT * FROM v_equipment_kpis',
      'wip_daily.csv':'SELECT * FROM wip_snapshot',
      'lots.csv':'SELECT * FROM lot_result',
      'runs.csv':'SELECT * FROM run',
      'business_kpis.csv':'''SELECT r.run_id,b.business,
        COUNT(CASE WHEN b.completion_min>r.warmup_min THEN 1 END) completed_lots,
        COALESCE(SUM(CASE WHEN b.completion_min>r.warmup_min THEN b.wafers ELSE 0 END),0)*10080.0/(r.horizon_min-r.warmup_min) throughput_wafers_week,
        AVG(CASE WHEN b.completion_min>r.warmup_min THEN (b.completion_min-b.release_min)/1440.0 END) cycle_time_days,
        SUM(CASE WHEN b.completion_min IS NULL THEN 1 ELSE 0 END) unfinished_lots
        FROM run r JOIN lot_result b USING(run_id) GROUP BY r.run_id,b.business'''}
    for filename,q in exports.items():
        export(db,q,filename)
    summary=summarize(db)
    report(db,args.dataset,summary,allocation)
    validate(db,ROOT,args.dataset,args.seeds)
    (output/'run_configuration.json').write_text(json.dumps(vars(args),default=str,indent=2))
    db.close()
    print('Complete: outputs/analysis.md and outputs/dashboard.html',flush=True)

if __name__=='__main__':
    main()
