"""Finite-horizon, empty-start, capacity-equivalent discrete-event model.

Full reentrant routes, multiserver queues, sampling, uniform service variation,
engineering releases, and dispatch priorities. Not an AutoSched reproduction.
"""
import heapq
import itertools
import json
import random
from collections import defaultdict

def service(step, wafers, rng):
    mean = step['mean_min']
    base = max(0, rng.uniform(mean-step['offset_min'],mean+step['offset_min']))
    unit = step['processing_unit'].lower()
    if unit == 'wafer':
        base = base+(wafers-1)*step['cascade_min'] if step['cascade_min'] else base*wafers
    elif unit == 'batch':
        base *= wafers/step['batch_max']
    return base + step['setup_min']

def simulate(db, dataset, scenario, seed, days, warmup, additions=None,
             dispatch='priority', dedicated=False, release_factor=1.0):
    if not 0<=warmup<days:
        raise ValueError('Require 0 <= warmup < days')
    additions = additions or {}
    run_id = f'{dataset}_{scenario}_{seed}'
    horizon, window_start = days*1440.,warmup*1440.
    rng = random.Random(seed)
    counter = itertools.count()
    tools = {r['tool_group']:dict(r) for r in db.execute('SELECT * FROM tool_group WHERE dataset=?',(dataset,))}
    routes = defaultdict(list)
    for r in db.execute('SELECT * FROM route_step WHERE dataset=? ORDER BY route,step',(dataset,)):
        routes[r['route']].append(dict(r))
    eng_groups = {s['tool_group'] for route, steps in routes.items() if '_E' in route for s in steps}
    queues, active, capacity = {}, {}, {}
    stats = {g:[0.,0,0.] for g in tools}
    for g,t in tools.items():
        n = t['tools']+additions.get(g,0)
        reserved = 1 if dedicated and g in eng_groups and n>1 else 0
        for pool,size in ([('HVM',n-reserved),('TD',reserved)] if reserved else [('shared',n)]):
            capacity[g,pool]=size
            queues[g,pool]=[]
            active[g,pool]=0
    lots, events = {}, []
    def event(time, kind, payload):
        # Endpoint snapshots observe completions and arrivals at the same instant.
        order={'finish':0,'release':1,'arrive':2,'snapshot':3}
        heapq.heappush(events,(time,order[kind],next(counter),kind,payload))
    def pool_for(g,business):
        return (g,business) if (g,business) in capacity else (g,'shared')
    # Release generator schedules one future event at a time, bounding memory.
    streams = [dict(r) for r in db.execute('SELECT * FROM release_stream WHERE dataset=? ORDER BY stream',(dataset,))]
    for s in streams:
        event(s['start_min'],'release',s)
    for r in db.execute('SELECT * FROM engineering_release WHERE dataset=? AND release_min<? ORDER BY release_min,lot_id',(dataset,horizon)):
        s = dict(r)
        s.update(business='TD',lots_per_release=1,interval_min=None)
        event(s['release_min'],'release',s)
    for day in range(1,int(days)+1):
        event(day*1440.,'snapshot',day)
    snapshots = []
    def advance(lot,t):
        steps = routes[lot['route']]
        while lot['index']<len(steps):
            step = steps[lot['index']]
            if rng.random()<step['sampling']:
                event(t+7.5,'arrive',lot['id']) # mean source transport time
                return
            lot['index']+=1
        lot['completion']=t
    def start(key,t):
        g,_ = key
        while queues[key] and active[key]<capacity[key]:
            _,_,arrival,lid = heapq.heappop(queues[key])
            lot = lots[lid]
            step = routes[lot['route']][lot['index']]
            duration = (service(step,lot['wafers'],rng)+tools[g]['load_min']+tools[g]['unload_min'])/tools[g]['availability']
            active[key]+=1
            stats[g][0]+=max(0,min(t+duration,horizon)-max(t,window_start))
            if t>=window_start:
                stats[g][1]+=1
                stats[g][2]+=t-arrival
            event(t+duration,'finish',(key,lid))
    while events:
        t,_,_,kind,payload = heapq.heappop(events)
        if t>horizon:
            break
        if kind=='release':
            s=payload
            for _ in range(s['lots_per_release']):
                lid=len(lots)+1
                lot={'id':lid,'route':s['route'],'business':s['business'],'wafers':s['wafers'],
                     'priority':s['priority'],'release':t,'completion':None,'index':0}
                lots[lid]=lot
                advance(lot,t)
            if s['interval_min'] is not None:
                next_t=t+s['interval_min']/release_factor
                if next_t<horizon:
                    event(next_t,'release',s)
        elif kind=='arrive':
            lot=lots[payload]
            g=routes[lot['route']][lot['index']]['tool_group']
            key=pool_for(g,lot['business'])
            priority=-lot['priority'] if dispatch=='priority' else 0
            heapq.heappush(queues[key],(priority,next(counter),t,payload))
            start(key,t)
        elif kind=='finish':
            key,lid=payload
            active[key]-=1
            lots[lid]['index']+=1
            advance(lots[lid],t)
            start(key,t)
        else:
            counts={'HVM':0,'TD':0}
            for lot in lots.values():
                if lot['completion'] is None:
                    counts[lot['business']]+=1
            snapshots.extend((run_id,payload,b,n) for b,n in counts.items())
    db.execute('INSERT INTO run VALUES(?,?,?,?,?,?,?,?)',
        (run_id,dataset,scenario,seed,horizon,window_start,sum(additions.values()),
         json.dumps(dict(additions=additions,dispatch=dispatch,dedicated=dedicated,release_factor=release_factor))))
    db.executemany('INSERT INTO lot_result VALUES(?,?,?,?,?,?,?)',
        ((run_id,l['id'],l['route'],l['business'],l['wafers'],l['release'],l['completion']) for l in lots.values()))
    db.executemany('INSERT INTO resource_result VALUES(?,?,?,?,?,?)',
        ((run_id,g,t['tools']+additions.get(g,0),*stats[g]) for g,t in tools.items()))
    db.executemany('INSERT INTO wip_snapshot VALUES(?,?,?,?)',snapshots)
    db.commit()
    return run_id
