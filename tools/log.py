"""Add rows to the private Health Tracker.xlsx on OneDrive (not part of this repo).

    .venv/bin/python tools/log.py weigh 233.4 "first Thursday weigh-in"
    .venv/bin/python tools/log.py bp 122/80 "morning, before coffee"
    .venv/bin/python tools/log.py food 2026-11-30 1600 145 31 12 "tuna bowl, burrito, yogurt bowl"
    .venv/bin/python tools/log.py food 2026-12-01 fast "Tuesday fast, broke with burrito"
    .venv/bin/python tools/log.py note back "no pain on walks this week"

Dates default to today. A row for a date that already exists is replaced.
"""
import sys
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook


def tracker():
    hits = sorted(Path.home().glob('Library/CloudStorage/OneDrive-*/Personal/Health/Health Tracker.xlsx'))
    if not hits:
        sys.exit('Health Tracker.xlsx not found in OneDrive Personal/Health')
    return hits[0]


def as_date(s):
    return datetime.strptime(s, '%Y-%m-%d').date() if s and s[:4].isdigit() and '-' in s else None


def upsert(ws, d, values):
    """Replace the row for date d, or append; keep rows sorted by date."""
    for row in ws.iter_rows(min_row=2):
        v = row[0].value
        if v is not None and (v.date() if isinstance(v, datetime) else v) == d:
            for c, val in zip(row, [d] + values):
                c.value = val
            break
    else:
        ws.append([d] + values)
    rows = sorted((list(r) for r in ws.iter_rows(min_row=2, values_only=True) if r[0] is not None),
                  key=lambda r: r[0].date() if isinstance(r[0], datetime) else r[0])
    ws.delete_rows(2, ws.max_row)
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2, max_col=1):
        row[0].number_format = 'ddd m/d/yyyy'


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    kind, args = argv[1], argv[2:]
    d = as_date(args[0]) if args else None
    if d:
        args = args[1:]
    d = d or date.today()
    path = tracker()
    wb = load_workbook(path)

    if kind == 'weigh':
        ws = wb['Weigh-ins']
        w = float(args[0])
        prev = [r[1] for r in ws.iter_rows(min_row=2, values_only=True)
                if r[0] is not None and r[1] is not None
                and (r[0].date() if isinstance(r[0], datetime) else r[0]) < d]
        upsert(ws, d, [w, round(w - prev[-1], 1) if prev else None, ' '.join(args[1:])])
    elif kind == 'bp':
        sys_, dia = (int(x) for x in args[0].split('/'))
        upsert(wb['BP'], d, [sys_, dia, ' '.join(args[1:])])
    elif kind == 'food':
        ws = wb['Food Log']
        if args and args[0] == 'fast':
            upsert(ws, d, [0, None, None, None, None, None, 'Y', ' '.join(args[1:])])
        else:
            cal, protein, fiber, satfat = (float(x) for x in args[:4])
            upsert(ws, d, [cal, None, None, protein, fiber, satfat, '', ' '.join(args[4:])])
    elif kind == 'note':
        wb['Notes'].append([d, args[0], ' '.join(args[1:])])
        wb['Notes'].cell(wb['Notes'].max_row, 1).number_format = 'ddd m/d/yyyy'
    else:
        sys.exit(f'unknown kind {kind!r}\n{__doc__}')

    wb.save(path)
    print(f'{kind} logged for {d:%a %m/%d} -> {path.name}')


if __name__ == '__main__':
    main(sys.argv)
