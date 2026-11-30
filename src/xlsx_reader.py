"""Streaming, read-only XLSX extraction using Python's standard library.

Ignore formatting-only rows (some source sheets contain >1M such rows).
Preserve duplicate headers with a suffix rather than silently overwriting them.
"""
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}

def sheets(path):
    with ZipFile(path) as z:
        ss = []
        if 'xl/sharedStrings.xml' in z.namelist():
            for item in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si', NS):
                ss.append(''.join(t.text or '' for t in item.findall('.//s:t', NS)))
        rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet', NS):
            target = rels[sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
            target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            def rows(target=target):
                with z.open(target) as f:
                    context = ET.iterparse(f, events=('start','end'))
                    _, root = next(context)
                    for event, row in context:
                        if event != 'end' or row.tag != '{'+NS['s']+'}row':
                            continue
                        values = {}
                        for cell in row:
                            v = cell.find('s:v', NS)
                            if cell.get('t') == 'inlineStr':
                                value = ''.join(t.text or '' for t in cell.findall('.//s:t', NS))
                            elif v is not None:
                                value = ss[int(v.text)] if cell.get('t') == 's' else v.text
                            else:
                                continue
                            if value != '':
                                col = re.match('[A-Z]+',cell.get('r')).group()
                                values[col] = value
                        number = int(row.get('r'))
                        row.clear()
                        root.clear()
                        if values:
                            yield number, values
            yield sheet.get('name'), rows()

def records(rows):
    header = None
    for number, vals in rows:
        if header is None:
            header, seen = {}, {}
            for col, value in vals.items():
                seen[value] = seen.get(value, 0)+1
                header[col] = value if seen[value] == 1 else value+'_'+str(seen[value])
        else:
            yield number, {header.get(c,c): v for c,v in vals.items()}
