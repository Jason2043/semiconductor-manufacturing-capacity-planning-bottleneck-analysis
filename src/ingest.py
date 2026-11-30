"""Import source workbooks to auditable raw rows and normalized SQLite tables."""
import hashlib
import json
import shutil
from pathlib import Path
from xlsx_reader import sheets, records

FACTORS = {'min':1, 'hr':60, 'hour':60, 'day':1440, 'sec':1/60}

def num(row, key, default=0):
    v = row.get(key)
    return default if v in (None,'') else float(v)

def minutes(value, unit):
    if not value:
        return 0.0
    if unit not in FACTORS:
        raise ValueError(f'Unsupported time unit: {unit!r}')
    return float(value)*FACTORS[unit]

def tm(r, value, unit):
    return minutes(num(r,value), r.get(unit,'min'))

def ingest(db, source, root):
    manifest = []
    for path in sorted(Path(source).rglob('*.xlsx')):
        dataset = path.stem.split('_-_')[-1]
        if db.execute('SELECT 1 FROM source_file WHERE dataset=?',(dataset,)).fetchone():
            raise ValueError(f'Duplicate dataset {dataset}; use a fresh output database')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        shutil.copy2(path, root/'data/raw'/path.name)
        db.execute('INSERT INTO source_file VALUES(?,?,?)',(dataset,path.name,digest))
        tables = {}
        for sheet, rows in sheets(path):
            data = list(records(rows))
            tables[sheet] = [r for _,r in data]
            db.executemany('INSERT INTO source_row VALUES(?,?,?,?)',
                ((dataset,sheet,n,json.dumps(r)) for n,r in data))
        origin = min(num(r,'START DATE') for r in tables['Lotrelease'] if num(r,'START DATE'))
        counter_pm = 0
        for r in tables['Toolgroups']:
            group = r.get('TOOLGROUP')
            if not group:
                continue
            area = r['AREA']
            avail = 1.0
            for down in tables['Breakdown']:
                if down.get('TYPE NAME') not in (area,group):
                    continue
                mttf = tm(down,'MTTF','MTTF UNITS')
                mttr = tm(down,'MTTR','MTTR UNITS')
                avail *= mttf/(mttf+mttr)
            for pm in tables['PM']:
                if pm.get('TYPE NAME') not in (area,group):
                    continue
                if pm.get('MTBPM UNITS') not in FACTORS:
                    counter_pm += 1
                    continue
                interval = tm(pm,'MTBeforePM','MTBPM UNITS')
                duration = tm(pm,'MEAN','TTR UNITS')
                avail *= max(0.01,1-duration/interval)
            db.execute('INSERT INTO tool_group VALUES(?,?,?,?,?,?,?)',
                (dataset,group,area,int(num(r,'NUMBER OF TOOLS')),
                 tm(r,'LOADINGTIME','LT UNITS'),tm(r,'UNLOADINGTIME','ULT UNITS'),avail))
        for sheet, rows in tables.items():
            if not sheet.startswith('Route_Product_'):
                continue
            for r in rows:
                if not r.get('TOOLGROUP'):
                    continue
                db.execute('INSERT INTO route_step VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (dataset,r['ROUTE'],int(num(r,'STEP')),r['TOOLGROUP'],r['PROCESSING UNIT'],
                     tm(r,'MEAN','PT UNITS'),tm(r,'OFFSET','PT UNITS'),
                     tm(r,'CASCADING INTERVAL','C Units'),num(r,'BATCH MINIMUM'),
                     num(r,'BATCH MAXIMUM',1),tm(r,'SETUP TIME','ST UNITS'),
                     num(r,'PROCESSING PROBABILITY in % (Sampling)',100)/100))
        for r in tables['Lotrelease']:
            if not num(r,'RELEASE INTERVAL'):
                continue  # Engineering lot templates are not release streams.
            if r.get('RELEASE DISTRIBUTION') != 'constant':
                raise ValueError('Only constant release streams are supported')
            db.execute('INSERT INTO release_stream VALUES(?,?,?,?,?,?,?,?,?)',
                (dataset,r['LOT NAME/TYPE'],r['ROUTE NAME'],int(num(r,'PRIORITY')),
                 int(num(r,'WAFERS PER LOT')),(num(r,'START DATE')-origin)*1440,
                 tm(r,'RELEASE INTERVAL','R UNITS'),int(num(r,'LOTS PER RELEASE',1)),'HVM'))
        eng_count = 0
        for sheet in ('Lotrelease Engineering','Lotrelease - Engineering'):
            for r in tables.get(sheet,[]):
                if not r.get('ROUTE NAME') or not num(r,'START DATE'):
                    continue
                db.execute('INSERT INTO engineering_release VALUES(?,?,?,?,?,?)',
                    (dataset,r['LOT NAME/TYPE'],r['ROUTE NAME'],int(num(r,'PRIORITY')),
                     int(num(r,'WAFERS PER LOT')),(num(r,'START DATE')-origin)*1440))
                eng_count += 1
        manifest.append({'dataset':dataset,'file':path.name,'sha256':digest,
                         'source_rows':sum(len(x) for x in tables.values()),
                         'engineering_releases':eng_count,'counter_pm_events_omitted':counter_pm,
                         'origin_excel_serial':origin})
        db.commit()
    (root/'outputs/source_manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
