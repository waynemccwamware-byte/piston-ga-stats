# One-off diagnostic (Wayne, 08-Dec-2026): which US Part 91 piston-airplane accidents in avall.mdb does
# build_all.py drop, and why? Run after build_all.py (reads ~/data/all_rows.json). Writes diag/report.md.
import csv, collections, json, os, re, sys
sys.path.insert(0, os.path.expanduser('~/scripts'))
from families import family, brand
H = os.path.expanduser('~/data/'); P = H + 'ntsb/csv/'
rd = lambda p: csv.DictReader(open(p, encoding='latin-1'))
byN = json.load(open(H + 'byN.json'))
kept = {(r['id'], r['k']) for r in json.load(open(H + 'all_rows.json'))}
sn = lambda s: re.sub(r'[^0-9A-Z]', '', s.upper()).lstrip('0')
def mdlser(m, ser):
    m = m.strip().upper(); ser = ser.strip().upper()
    return m if not ser or ser in m else (m + ' ' + ser)
ev = {r['ev_id']: r for r in rd(P + 'events.csv')}
en = collections.defaultdict(set)
for e in rd(P + 'engines.csv'): en[(e['ev_id'], e['Aircraft_Key'])].add(e['eng_type'].strip())
Y0, Y1 = 2019, 2025
tot = collections.defaultdict(collections.Counter)      # year -> reason -> fatal accidents
alltot = collections.defaultdict(collections.Counter)   # year -> reason -> all accidents
lst = []
om = collections.defaultdict(collections.Counter)
for a in rd(P + 'aircraft.csv'):
    e = ev.get(a['ev_id'])
    if not e or not e['ev_year'].isdigit(): continue
    y = int(e['ev_year'])
    if not (Y0 <= y <= Y1) or e['ev_type'].strip() != 'ACC': continue
    if (e.get('ev_country') or 'USA').strip() not in ('USA', ''): continue
    if a['acft_category'].strip() not in ('AIR', ''): continue
    et = en.get((a['ev_id'], a['Aircraft_Key']), set())
    if et and 'REC' not in et: continue
    if a['far_part'].strip() not in ('091', '091K', '091F', ''): continue
    fatal = int(e['inj_tot_f'] or 0) > 0
    if (a['ev_id'], a['Aircraft_Key']) in kept: why = 'kept'
    else:
        mdl = mdlser(a['acft_model'], a.get('acft_series') or '')
        b0, f0 = family(a['acft_make'], mdl, a['acft_serial_no'], (a.get('acft_year') or '').strip(), 'TP' in et)
        N = re.sub(r'^N', '', a['regis_no'].upper().strip())
        cand = byN.get(N, []); s = sn(a['acft_serial_no'])
        hit = [c for c in cand if c[0] == s] if s else []
        if not hit and s: hit = [c for c in cand if c[0] and (c[0].endswith(s) or s.endswith(c[0]))]
        f1 = hit[0][1] if hit else None
        fam = f1 or f0
        if a['homebuilt'] == 'Y': why = 'homebuilt'
        elif not fam: why = 'listed make, model not matched' if brand(a['acft_make']) else 'other make'
        elif not (hit or N[:1].isdigit()): why = 'listed type, no US registration match'
        else: why = 'listed type, dropped for another reason'
        if fatal and why == 'other make' and y >= 2022: om[y][a['acft_make'].strip().upper()] += 1
        if fatal and why.startswith('listed') and y >= 2022:
            lst.append((y, a['ntsb_no'].strip(), 'N' + N, a['acft_make'].strip(), mdl, a['acft_serial_no'].strip(), why, f0 or '', f1 or '', len(cand)))
    alltot[y][why] += 1
    if fatal: tot[y][why] += 1
reasons = ['kept', 'listed make, model not matched', 'listed type, no US registration match', 'listed type, dropped for another reason', 'other make', 'homebuilt']
o = ['# Dropped accidents: US, Part 91 (or blank), piston airplanes, avall.mdb', '',
     'Fatal accidents by year (one row per aircraft):', '', '| Year | ' + ' | '.join(reasons) + ' | total |', '|' + '---|' * (len(reasons) + 2)]
for y in range(Y0, Y1 + 1): o.append(f'| {y} | ' + ' | '.join(str(tot[y][r]) for r in reasons) + f' | {sum(tot[y].values())} |')
o += ['', 'All accidents by year:', '', '| Year | ' + ' | '.join(reasons) + ' | total |', '|' + '---|' * (len(reasons) + 2)]
for y in range(Y0, Y1 + 1): o.append(f'| {y} | ' + ' | '.join(str(alltot[y][r]) for r in reasons) + f' | {sum(alltot[y].values())} |')
o += ['', 'Fatal accidents of listed makes/types dropped, 2022 on:', '', '| Year | NTSB | Reg | Make | Model+series | Serial | Why | name family | registry family | registry rows for N |', '|---|---|---|---|---|---|---|---|---|---|']
for r in sorted(lst): o.append('| ' + ' | '.join(str(x) for x in r) + ' |')
o += ['', 'Fatal accidents dropped as other make, by NTSB make text:', '']
for y in sorted(om): o.append(f'- {y}: ' + '; '.join(f'{k} {v}' for k, v in om[y].most_common()))
os.makedirs('diag', exist_ok=True)
open('diag/report.md', 'w').write('\n'.join(o) + '\n')
print('\n'.join(o[:30]))
