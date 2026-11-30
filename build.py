"""Build the phone page (index.html) from the markdown in this repo.

    .venv/bin/python build.py

Run it after changing any plan, week, workout, recipe, or grocery file, then commit
index.html with the rest. GitHub Pages serves the repo root from main.

Pages (links at the top, plain #hash URLs so the phone's back button works):
  #today                      daily checklist, with links to the planned recipes and workout
  #today/2026-12-02           a specific day
  #recipes                    Breakfast/Lunch, Snacks, Dinners
  #recipes/lunch              every recipe in that group
  #recipes/lunch/overnight-oats   one recipe
  #workout  #week  #groceries  #plan
"""
import html
import json
import re
from datetime import datetime
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
MD_EXT = ['tables', 'sane_lists']
CATS = [('lunch', 'Breakfast / Lunch', 'Meal 1 at noon'),
        ('snack', 'Snacks', 'By 7 PM'),
        ('dinner', 'Dinners', 'When you cook')]
CAT_NAME = {c: n for c, n, _ in CATS}


# ---------- markdown helpers

def md(text, key='g'):
    out = markdown.markdown(text, extensions=MD_EXT)
    out = out.replace('<table>', '<div class="tw"><table>').replace('</table>', '</table></div>')

    prefix = key

    def box(m):  # "- [ ] item" -> a checkbox that remembers its state
        checked, label = m.group(1).strip().lower() == 'x', m.group(2)
        label_key = re.sub(r'<[^>]+>', '', label).strip()
        return (f'<li class="task"><label><input type="checkbox" data-key="{prefix}:{html.escape(label_key, quote=True)}"'
                f'{" checked" if checked else ""}> <span>{label}</span></label>')
    return re.sub(r'<li>\[([ xX])\]\s*(.*?)(?=</li>|<ul>|<ol>)', box, out, flags=re.S)


def inline(text):
    out = markdown.markdown(text or '', extensions=MD_EXT)
    return re.sub(r'^<p>(.*)</p>$', r'\1', out.strip(), flags=re.S)


def section(text, title_re):
    """The '## ...' section whose heading matches title_re (heading line included)."""
    for p in re.split(r'(?m)^(?=## )', text):
        if re.match(rf'## .*{title_re}', p, flags=re.I):
            return p
    return ''


def table_rows(block):
    lines = [l for l in block.splitlines() if l.startswith('|')]
    if len(lines) < 3:
        return [], []
    cells = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    return cells(lines[0]), [cells(l) for l in lines[2:]]


def latest(folder):
    files = sorted((ROOT / folder).glob('[0-9]*.md'))     # dated files only
    return files[-1] if files else None


# ---------- content

def week_days(path):
    """The '## Day by day' table -> one dict per day; plus the rest of the file and its title."""
    text = path.read_text()
    year = int(path.stem[:4])
    _, rows = table_rows(section(text, 'Day by day'))
    days = []
    for r in rows:
        m = re.search(r'(\d{1,2})/(\d{1,2})', r[0])
        if not m:
            continue
        get = lambda k: r[k] if k < len(r) else ''
        days.append({
            'date': f'{year}-{int(m[1]):02d}-{int(m[2]):02d}',
            'label': re.sub(r'\*', '', r[0]),
            'meal1': inline(get(1)), 'dinner': inline(get(2)), 'snack': inline(get(3)), 'move': inline(get(4)),
            'prep': inline(get(5)),
            'fast': 'fast' in get(1).lower(),
            'strength': 'strength' in get(4).lower(),
            'eatout': 'eating out' in get(2).lower(),
            'date_night': 'date night' in get(2).lower(),
        })
    rest = re.sub(r'(?ms)^## Day by day.*?(?=^## |\Z)', '', text)
    title = re.search(r'(?m)^# (.+)$', rest)
    rest = re.sub(r'(?m)^# .+$', '', rest, count=1)
    return days, rest, (title.group(1) if title else path.stem)


def load_recipes():
    """recipes/<cat>/<name>.md. Line 2 may hold <!-- match: regex | also: cat -->."""
    out = []
    for cat, _, _ in CATS:
        for p in sorted((ROOT / 'recipes' / cat).glob('*.md')):
            text = p.read_text()
            title = re.search(r'(?m)^# (.+)$', text).group(1).strip()
            meta = re.search(r'<!--\s*(.*?)\s*-->', text)
            opts = dict(kv.split(':', 1) for kv in (meta.group(1).split(' | ') if meta else []) if ':' in kv)
            macros = re.search(r'(?m)^\*\*(.+?)\*\*\s*$', text)
            info = re.search(r'(?m)^\*\*.+?\*\*\s*\n(.+)$', text)
            body = re.sub(r'(?m)^# .+$|<!--.*?-->|^\*\*.+?\*\*\s*$', '', text)
            if info:
                body = body.replace(info.group(1), '', 1)
            out.append({'id': p.stem, 'cat': cat, 'title': title,
                        'macros': macros.group(1) if macros else '',
                        'info': info.group(1).strip() if info else '',
                        'match': opts.get('match', '').strip(),
                        'cats': [cat] + [c.strip() for c in opts.get('also', '').split(',') if c.strip()],
                        'html': md(body)})
    return out


def parse_macros(text):
    """'~500 cal · 48g protein · 14g fiber · 2.5g sat fat', optionally 'Lunch: ... / Snack: ...'."""
    def num(part, unit):
        m = re.search(r'~?([\d,.]+)(?:\s*-\s*([\d.]+))?\s*' + unit, part)
        if not m:
            return 0
        lo = float(m.group(1).replace(',', ''))
        return (lo + float(m.group(2))) / 2 if m.group(2) else lo
    out = []
    for part in text.split(' / '):
        size = re.match(r'\s*(\w+):', part)
        out.append({'size': size.group(1).lower() if size else None,
                    'cal': num(part, 'cal'), 'p': num(part, 'g protein'),
                    'f': num(part, 'g fiber'), 'sf': num(part, 'g sat fat')})
    return out


def load_foods(recipes):
    """Everything the 'what I ate' picker offers: recipes (by size) + food/common-meals.md."""
    foods = []
    for r in recipes:
        for o in parse_macros(r['macros']):
            size = o.pop('size')
            foods.append({'id': r['id'] + (f'-{size}' if size else ''),
                          'name': r['title'] + (f' ({size} size)' if size else ''),
                          'group': CAT_NAME[size if size in CAT_NAME else r['cat']],
                          'cats': [size] if size in CAT_NAME else r['cats'],
                          'match': r['match'], **o})
    path = ROOT / 'food/common-meals.md'
    if path.exists():
        hdr, rows = table_rows(path.read_text())
        for k, r in enumerate(rows):
            n = lambda i: float(re.sub(r'[^\d.]', '', r[i]) or 0)
            foods.append({'id': f'common-{k}', 'name': r[0], 'group': 'Common meals', 'cats': [],
                          'match': r[1], 'cal': n(2), 'p': n(3), 'f': n(4), 'sf': n(5)})
    return foods


# ---------- pages

def page(pid, body, back=None):
    b = f'<a class="back" href="#{back[0]}">&lsaquo; {html.escape(back[1])}</a>' if back else ''
    return f'<section class="page" id="p-{pid}">{b}{body}</section>'


def recipe_pages(recipes):
    out = [page('recipes',
                '<h1>Recipes</h1>' + ''.join(
                    f'<a class="big" href="#recipes/{c}"><span>{n}</span>'
                    f'<small>{sum(c in r["cats"] for r in recipes)} recipes · {sub}</small></a>'
                    for c, n, sub in CATS))]
    for c, n, _ in CATS:
        items = [r for r in recipes if c in r['cats']]
        out.append(page(f'recipes/{c}',
                        f'<h1>{n}</h1>' + ''.join(
                            f'<a class="big" href="#recipes/{r["cat"]}/{r["id"]}"><span>{html.escape(r["title"])}</span>'
                            f'<small class="macros">{html.escape(r["macros"])}</small></a>' for r in items),
                        back=('recipes', 'Recipes')))
    for r in recipes:
        out.append(page(f'recipes/{r["cat"]}/{r["id"]}',
                        f'<h1>{html.escape(r["title"])}</h1><p class="macros">{html.escape(r["macros"])}</p>'
                        f'<p class="mute">{html.escape(r["info"])}</p><div class="card">{r["html"]}</div>',
                        back=(f'recipes/{r["cat"]}', CAT_NAME[r['cat']])))
    return ''.join(out)


def build():
    plan = (ROOT / 'plan.md').read_text()
    workout = (ROOT / 'workouts/plan.md').read_text()
    weeks = sorted((ROOT / 'weeks').glob('*.md'))[-2:]
    all_days, week_html = [], ''
    for w in reversed(weeks):
        days, rest, title = week_days(w)
        all_days = days + all_days
        week_html += f'<h1>{html.escape(title)}</h1>' + ''.join(
            f'<a class="day" data-date="{d["date"]}" href="#today/{d["date"]}"><h3>{html.escape(d["label"])}</h3>'
            f'<p><b>Meal 1:</b> {d["meal1"]}</p><p><b>Dinner:</b> {d["dinner"]}</p>'
            f'<p><b>Snack:</b> {d["snack"]}</p><p><b>Move:</b> {d["move"]}</p>'
            + (f'<p><b>Prep:</b> {d["prep"]}</p>' if d['prep'] else '') + '</a>' for d in days) + md(rest)
    groceries = latest('groceries')
    recipes = load_recipes()

    data = {
        'days': all_days,
        'session': md(section(workout, 'The session')),
        'recipes': [{k: r[k] for k in ('id', 'cat', 'title', 'macros', 'match')} for r in recipes],
        'foods': load_foods(recipes),
        'groups': [n for _, n, _ in CATS] + ['Common meals'],
        'targets': {'cal': [1600, 1900], 'p': 140, 'f': 30, 'sf': 13},
        'built': datetime.now().strftime('%a %b %-d, %-I:%M %p'),
    }

    pages = ''.join([
        page('today', '<div id="today"></div>'),
        recipe_pages(recipes),
        page('workout', md(workout) + md((ROOT / 'workouts/baseball-warmup.md').read_text())),
        page('week', week_html),
        page('groceries',
             '<div class="grocery" data-group="week">'
             + (md(groceries.read_text(), key=f'g:{groceries.stem}') if groceries else '<p>No list yet.</p>')
             + '<button class="clear">Uncheck all</button></div>'
             '<div class="grocery" data-group="all" style="margin-top:34px">'
             + md((ROOT / 'groceries/staples.md').read_text(), key='a')
             + '<button class="clear">Uncheck all</button></div>'),
        page('plan', md(plan) + ''.join(
            f'<details class="card"><summary>{n}</summary>{md((ROOT / "food" / f).read_text())}</details>'
            for n, f in [('Food preferences', 'preferences.md'), ('Restaurant picks', 'restaurants.md')])),
    ])
    nav = ''.join(f'<a href="#{k}" data-nav="{k}">{v}</a>' for k, v in
                  [('today', 'Today'), ('recipes', 'Recipes'), ('workout', 'Workout'),
                   ('week', 'Week'), ('groceries', 'Groceries'), ('plan', 'Plan')])

    out = TEMPLATE.replace('{{NAV}}', nav).replace('{{PAGES}}', pages) \
                  .replace('{{DATA}}', json.dumps(data).replace('</', '<\\/'))
    (ROOT / 'index.html').write_text(out)
    (ROOT / '.nojekyll').write_text('')
    (ROOT / 'manifest.webmanifest').write_text(json.dumps({
        'name': 'Health Plan', 'short_name': 'Health', 'start_url': './', 'display': 'standalone',
        'background_color': '#0f172a', 'theme_color': '#0f172a'}))
    print(f'built index.html: {len(all_days)} days, {len(recipes)} recipes')


TEMPLATE = r'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Health">
<meta name="theme-color" content="#0f172a">
<meta name="robots" content="noindex, nofollow">
<link rel="manifest" href="manifest.webmanifest">
<title>Health Plan</title>
<style>
:root{--bg:#0f172a;--card:#1e293b;--line:#334155;--ink:#e2e8f0;--mute:#94a3b8;--acc:#38bdf8;--ok:#22c55e;--warn:#f59e0b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 -apple-system,system-ui,sans-serif}
nav{position:sticky;top:0;z-index:9;display:grid;grid-template-columns:repeat(3,1fr);gap:6px;background:#020617;
    border-bottom:1px solid var(--line);padding:calc(8px + env(safe-area-inset-top)) 10px 10px}
nav a{text-align:center;color:var(--ink);text-decoration:none;font-size:15px;font-weight:600;
      padding:9px 4px;border-radius:10px;background:var(--card);border:1px solid var(--line)}
nav a.on{background:var(--acc);border-color:var(--acc);color:#00111c}
@media (min-width:640px){nav{grid-template-columns:repeat(6,1fr)}}
.page{display:none;padding:12px 14px 40px;max-width:720px;margin:0 auto}
.page.on{display:block}
h1{font-size:22px;margin:8px 0 10px} h2{font-size:18px;margin:22px 0 8px;color:var(--acc)} h3{font-size:16px;margin:12px 0 6px}
a{color:var(--acc)}
.mute{color:var(--mute);font-size:13px}
.macros{color:var(--ok);font-size:13px;font-weight:500}
.card{background:var(--card);border-radius:12px;padding:4px 14px 10px;margin:10px 0}
.card h2{font-size:16px;color:var(--ink);margin:14px 0 4px}
.back{display:inline-block;margin:2px 0 4px;text-decoration:none;font-size:15px}
.big{display:flex;flex-direction:column;gap:3px;background:var(--card);border-radius:14px;padding:16px;
     margin:10px 0;text-decoration:none;color:var(--ink)}
.big span{font-size:18px;font-weight:600}
.big span::after{content:" \203A";color:var(--mute)}
.big small{color:var(--mute);font-size:13px} .big small.macros{color:var(--ok)}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0}
table{border-collapse:collapse;font-size:14px;min-width:100%}
th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{color:var(--mute);font-weight:600}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}
.tag{background:var(--line);border-radius:999px;padding:3px 10px;font-size:13px}
.tag.fast{background:var(--warn);color:#000}.tag.weigh{background:var(--acc);color:#000}
.items{list-style:none;padding:0;margin:0}
.items li{background:var(--card);border-radius:12px;margin:8px 0;padding:12px}
.items label{display:flex;gap:12px;align-items:flex-start}
.items .t{color:var(--mute);font-size:13px;min-width:62px;padding-top:2px}
.items .w{flex:1}
.go{display:inline-block;color:var(--acc);border:0;cursor:pointer;margin-top:6px;font-size:14px;font-weight:600;text-decoration:none;
           background:var(--line);border-radius:999px;padding:3px 11px;margin-right:6px}
input[type=checkbox]{width:22px;height:22px;flex:none;accent-color:var(--ok);margin:1px 0 0}
li.done .w{opacity:.5} li.done .w .go{opacity:1}
li.task{list-style:none;margin-left:-22px;padding:4px 0} li.task label{display:flex;gap:10px}
details.card summary{font-weight:600;cursor:pointer;padding:8px 0}
.day{display:block;background:var(--card);border-radius:12px;padding:4px 12px 8px;margin:10px 0;color:var(--ink);text-decoration:none}
.day.today{outline:2px solid var(--acc)}
.day p{margin:6px 0}
.daynav{display:flex;justify-content:space-between;align-items:center}
.daynav > a,.clear{background:var(--card);color:var(--ink);border:0;border-radius:10px;padding:8px 14px;font-size:15px;text-decoration:none}
.progress{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin:4px 0 6px}
.progress div{height:100%;background:var(--ok);width:0}
.tot{margin:8px 0}
.tl{display:flex;gap:8px;align-items:baseline} .tl span:first-child{min-width:70px} .tl b{flex:1}
.tb{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:3px}
.tb div{height:100%} .tb .ok{background:var(--ok)} .tb .lo{background:var(--acc)} .tb .bad{background:#ef4444}
.logged,.plan{display:flex;gap:10px;align-items:center;justify-content:space-between;margin:8px 0 0 34px;font-size:14px}
.chg,.save,.cancel,.remove,.rmx{background:var(--line);color:var(--ink);border:0;border-radius:8px;padding:6px 10px;font-size:14px;flex:none}
.save{background:var(--ok);color:#00170a;font-weight:600}
.ed{margin:10px 0 2px;display:grid;gap:8px}
.ed select,.ed input{width:100%;font-size:16px;padding:8px;border-radius:8px;border:1px solid var(--line);background:#0b1222;color:var(--ink)}
.nums{display:grid;grid-template-columns:1fr 1fr;gap:8px} .nums label{font-size:12px;color:var(--mute)}
.btns{display:flex;gap:8px}
.extras{list-style:none;padding:0;margin:0} .extras li{display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid var(--line);font-size:14px}
button.go{margin-top:10px}
td.cok{color:var(--ok)} td.cbad{color:var(--warn)} td.cover{color:#f87171} tr.avg td{font-weight:600;border-top:2px solid var(--line)}
</style></head>
<body>
<nav>{{NAV}}</nav>
{{PAGES}}
<script>
const D = {{DATA}};
const $ = s => document.querySelector(s);
const iso = d => d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
const strip = s => s.replace(/<[^>]+>/g, '');
const rx = s => { try { return s ? new RegExp(s, 'i') : null; } catch (e) { return null; } };
const findRecipe = text => D.recipes.find(r => rx(r.match) && rx(r.match).test(strip(text)));
const recipeLinks = (text, cat) => {
  const r = findRecipe(text);
  return (r ? `<br><a class="go" href="#recipes/${r.cat}/${r.id}">Recipe &rsaquo;</a>` : '<br>')
       + `<a class="go" href="#recipes/${cat}">${r ? 'Swap' : 'Recipes'} &rsaquo;</a>`;
};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const r0 = x => Math.round(+x || 0);
const r1 = x => { const v = Math.round((+x || 0) * 10) / 10; return Number.isInteger(v) ? v : v.toFixed(1); };
const fmt = e => `${r0(e.cal)} cal · ${r0(e.p)}g protein · ${r0(e.f)}g fiber · ${r1(e.sf)}g sat fat`;

// ---- food log (kept on this phone only)
const SLOT_CAT = {meal1: 'lunch', dinner: 'dinner', snack: 'snack'};
const SLOT_NAME = {meal1: 'Meal 1', dinner: 'Dinner', snack: 'Snack'};
const getLog = k => { try { return Object.assign({slots: {}, extras: []}, JSON.parse(localStorage.getItem('hp:log:' + k))); }
                      catch (e) { return {slots: {}, extras: []}; } };
const setLog = (k, v) => localStorage.setItem('hp:log:' + k, JSON.stringify(v));
const entryOf = f => ({name: f.name, cal: f.cal, p: f.p, f: f.f, sf: f.sf});
function candidates(text, slot){
  const t = strip(text || ''), cat = SLOT_CAT[slot];
  return D.foods.filter(f => rx(f.match) && rx(f.match).test(t) && (f.cats.includes(cat) || f.group === 'Common meals'));
}
const plannedFood = (day, slot) => { const c = candidates(day[slot], slot); return c.length === 1 ? c[0] : null; };
function totals(k){
  const L = getLog(k);
  return [...Object.values(L.slots), ...L.extras].filter(Boolean).reduce(
    (a, e) => ({cal: a.cal + (+e.cal || 0), p: a.p + (+e.p || 0), f: a.f + (+e.f || 0), sf: a.sf + (+e.sf || 0), n: a.n + 1}),
    {cal: 0, p: 0, f: 0, sf: 0, n: 0});
}

function itemsFor(day, dow){
  const it = [];
  it.push(['7:00', 'Wake up, water. BP reading before coffee.']);
  if (dow === 4) it.push(['7:15', '<b>Weigh-in</b> (after bathroom, before coffee). Log it in the tracker.']);
  it.push(['8:30', day.fast ? 'Coffee - <b>black</b> (fast day)' : 'Coffee. Last caffeine by 3:30.']);
  it.push(['Late AM', day.move + (day.strength ? '<br><a class="go" href="#" data-scroll="workout-today">Today\'s workout &rsaquo;</a>' : '')]);
  if (day.fast) it.push(['12:00', '<b>Fast</b> - water + black coffee until dinner']);
  else it.push(['12:00', '<b>Meal 1:</b> ' + day.meal1 + recipeLinks(day.meal1, 'lunch'), 'meal1']);
  it.push(['3:30-5', '<b>Dinner:</b> ' + day.dinner + (findRecipe(day.dinner) ? recipeLinks(day.dinner, 'dinner') : ''), 'dinner']);
  const skip = /^\s*skip/i.test(strip(day.snack));
  if (skip) it.push(['By 7:00', 'No snack planned. Window closes at 7.', 'snack']);
  else it.push(['By 7:00', '<b>Snack:</b> ' + day.snack + '. Window closes at 7.' + recipeLinks(day.snack, 'snack'), 'snack']);
  if (day.prep) { const r = findRecipe(day.prep);
    it.push(['Prep', '<b>Prep:</b> ' + day.prep + (r ? `<br><a class="go" href="#recipes/${r.cat}/${r.id}">Recipe &rsaquo;</a>` : '')]); }
  it.push(['Night', 'Check the day total below. Metamucil before bed.']);
  return it;
}

function editorHTML(slot, cur, cands){
  const opt = f => `<option value="${f.id}">${esc(f.name)} - ${r0(f.cal)} cal</option>`;
  let o = '<option value="">Pick what you ate...</option>';
  if (cands && cands.length > 1) o += `<optgroup label="Planned today">${cands.map(opt).join('')}</optgroup>`;
  D.groups.forEach(g => { const fs = D.foods.filter(f => f.group === g); if (fs.length) o += `<optgroup label="${g}">${fs.map(opt).join('')}</optgroup>`; });
  o += '<option value="__custom">Something else (type it in)</option>';
  const v = k => cur ? esc(cur[k]) : '';
  return `<div class="ed"><select class="pick">${o}</select>
    <input class="nm" placeholder="What was it?" value="${v('name')}">
    <div class="nums">
      <label>Calories<input class="n" data-k="cal" type="number" inputmode="decimal" value="${v('cal')}"></label>
      <label>Protein g<input class="n" data-k="p" type="number" inputmode="decimal" value="${v('p')}"></label>
      <label>Fiber g<input class="n" data-k="f" type="number" inputmode="decimal" value="${v('f')}"></label>
      <label>Sat fat g<input class="n" data-k="sf" type="number" inputmode="decimal" value="${v('sf')}"></label>
    </div>
    <div class="btns"><button class="save" data-slot="${slot}">Save</button><button class="cancel">Cancel</button>
    ${cur && slot !== 'extra' ? `<button class="remove" data-slot="${slot}">Remove</button>` : ''}</div></div>`;
}

function bar(label, val, target, unit, mode){
  // mode: 'range' (calories), 'min' (protein/fiber: reach it), 'max' (sat fat: stay under)
  const top = mode === 'range' ? target[1] : target, pct = Math.min(100, top ? 100 * val / top : 0);
  let cls = 'lo', tgt;
  if (mode === 'range') { cls = val > target[1] ? 'bad' : val >= target[0] ? 'ok' : 'lo'; tgt = `${target[0].toLocaleString()}-${target[1].toLocaleString()}`; }
  if (mode === 'min') { cls = val >= target ? 'ok' : 'lo'; tgt = `${target}${unit}+`; }
  if (mode === 'max') { cls = val > target ? 'bad' : 'ok'; tgt = `under ${target}${unit}`; }
  return `<div class="tot"><div class="tl"><span>${label}</span><b>${mode === 'max' ? r1(val) : r0(val).toLocaleString()}${unit}</b><span class="mute">${tgt}</span></div>
          <div class="tb"><div class="${cls}" style="width:${pct}%"></div></div></div>`;
}

function weekDates(key){
  const d = new Date(key + 'T12:00'), back = (d.getDay() - 3 + 7) % 7;   // weeks run Wed -> Tue
  return [...Array(7)].map((_, i) => { const x = new Date(d); x.setDate(d.getDate() - back + i); return iso(x); });
}
function weekHTML(key){
  const T = D.targets, rows = weekDates(key).map(k => [k, totals(k)]);
  const logged = rows.filter(([, t]) => t.n);
  const avg = k => logged.length ? logged.reduce((a, [, t]) => a + t[k], 0) / logged.length : 0;
  const hit = t => t.cal >= T.cal[0] && t.cal <= T.cal[1] && t.p >= T.p && t.f >= T.f && t.sf <= T.sf;
  const lbl = k => new Date(k + 'T12:00').toLocaleDateString(undefined, {weekday: 'short', month: 'numeric', day: 'numeric'});
  const cell = (v, ok, over) => `<td class="${over ? 'cover' : ok ? 'cok' : 'cbad'}">${v}</td>`;
  let h = '<div class="card"><h2>This week (Wed-Tue)</h2><div class="tw"><table><tr><th>Day</th><th>Cal</th><th>Protein</th><th>Fiber</th><th>Sat fat</th></tr>';
  rows.forEach(([k, t]) => {
    if (!t.n) { h += `<tr><td>${lbl(k)}</td><td colspan="4" class="mute">${k > iso(new Date()) ? '' : 'not logged'}</td></tr>`; return; }
    h += `<tr><td><a href="#today/${k}">${lbl(k)}</a>${hit(t) ? ' ✓' : ''}</td>` + cell(r0(t.cal), t.cal >= T.cal[0] && t.cal <= T.cal[1], t.cal > T.cal[1])
       + cell(r0(t.p) + 'g', t.p >= T.p) + cell(r0(t.f) + 'g', t.f >= T.f) + cell(r1(t.sf) + 'g', t.sf <= T.sf, t.sf > T.sf) + '</tr>';
  });
  if (logged.length) h += `<tr class="avg"><td>Average</td><td>${r0(avg('cal'))}</td><td>${r0(avg('p'))}g</td><td>${r0(avg('f'))}g</td><td>${r1(avg('sf'))}g</td></tr>`;
  h += `</table></div><p class="mute">${logged.length} day${logged.length === 1 ? '' : 's'} logged · ${logged.filter(([, t]) => hit(t)).length} hit every target (✓)</p>`
     + `<button class="go copy" data-week="${key}">Copy week for the tracker</button></div>`;
  return h;
}

let currentKey = null;
function renderToday(key){
  const now = new Date(); key = key || iso(now); currentKey = key;
  const d = new Date(key + 'T12:00'), dow = d.getDay();
  const prev = new Date(d); prev.setDate(d.getDate() - 1);
  const next = new Date(d); next.setDate(d.getDate() + 1);
  const isToday = key === iso(now);
  const day = D.days.find(x => x.date === key);
  const L = getLog(key), T = D.targets, tot = totals(key);
  const title = d.toLocaleDateString(undefined, {weekday:'long', month:'short', day:'numeric'});
  let h = `<div class="daynav"><a href="#today/${iso(prev)}">&lsaquo;</a><div style="text-align:center">
           <h1 style="margin:0">${isToday ? 'Today' : title}</h1><div class="mute">${isToday ? title : '<a href="#today">back to today</a>'}</div></div>
           <a href="#today/${iso(next)}">&rsaquo;</a></div>`;
  if (!day){
    h += `<p>No plan for this day yet.</p>`;
  } else {
    const tags = [];
    if (day.fast) tags.push('<span class="tag fast">Fast day</span>');
    if (dow === 4) tags.push('<span class="tag weigh">Weigh-in</span>');
    if (dow === 3) tags.push('<span class="tag">Groceries</span>');
    if (day.eatout) tags.push('<span class="tag">Eating out</span>');
    if (day.date_night) tags.push('<span class="tag">Date night</span>');
    if (day.strength) tags.push('<span class="tag">Strength</span>');
    h += `<div class="tags">${tags.join('')}</div><div class="progress"><div id="bar"></div></div><ul class="items">`;
    itemsFor(day, dow).forEach(([t, w, slot], i) => {
      if (!slot) {
        h += `<li><label><input type="checkbox" data-key="d:${key}:${i}"><span class="t">${t}</span><span class="w">${w}</span></label></li>`;
        return;
      }
      const e = L.slots[slot], plan = plannedFood(day, slot);
      const line = e ? `<div class="logged"><span>✓ <b>${esc(e.name)}</b><br><span class="macros">${fmt(e)}</span></span><button class="chg" data-slot="${slot}">Change</button></div>`
                 : `<div class="plan"><span class="mute">${plan ? 'Planned: ' + fmt(plan) : 'Check the box to log what you ate.'}</span>
                    <button class="chg" data-slot="${slot}">${plan ? 'Ate something else' : 'Log it'}</button></div>`;
      h += `<li class="meal ${e ? 'done' : ''}" data-slot="${slot}"><label><input type="checkbox" class="slotcb" data-slot="${slot}"${e ? ' checked' : ''}>
            <span class="t">${t}</span><span class="w">${w}</span></label>${line}<div class="edwrap"></div></li>`;
    });
    h += '</ul>';
  }
  // extras + totals
  h += `<div class="card"><h2>Day total</h2>
        ${bar('Calories', tot.cal, T.cal, '', 'range')}${bar('Protein', tot.p, T.p, 'g', 'min')}
        ${bar('Fiber', tot.f, T.f, 'g', 'min')}${bar('Sat fat', tot.sf, T.sf, 'g', 'max')}
        ${L.extras.length ? '<h3>Extras</h3><ul class="extras">' + L.extras.map((e, i) =>
          `<li><span><b>${esc(e.name)}</b><br><span class="macros">${fmt(e)}</span></span><button class="rmx" data-i="${i}">&times;</button></li>`).join('') + '</ul>' : ''}
        <div class="edwrap" id="extra-ed"></div>
        <button class="go addx">+ Add food or drink</button></div>`;
  h += weekHTML(key);
  if (day && day.strength) h += `<div class="card" id="workout-today"><h2>Today's workout</h2>${D.session}</div>`;
  h += `<p class="mute">Food you log is saved on this phone only. Updated ${D.built}</p>`;
  $('#today').innerHTML = h;
  wire($('#today'));
}

function openEditor(wrap, slot, cur, cands){
  document.querySelectorAll('#today .edwrap').forEach(w => { if (w !== wrap) w.innerHTML = ''; });
  wrap.innerHTML = editorHTML(slot, cur, cands);
  const ed = wrap.querySelector('.ed'), pick = ed.querySelector('.pick'), nm = ed.querySelector('.nm');
  nm.style.display = cur && !D.foods.some(f => f.name === cur.name) ? '' : 'none';
  pick.onchange = () => {
    const f = D.foods.find(x => x.id === pick.value);
    if (pick.value === '__custom') { nm.style.display = ''; nm.value = ''; ed.querySelectorAll('.n').forEach(i => i.value = ''); nm.focus(); return; }
    nm.style.display = 'none';
    if (f) { nm.value = f.name; ed.querySelectorAll('.n').forEach(i => i.value = f[i.dataset.k]); }
  };
  if (cur) { const f = D.foods.find(x => x.name === cur.name); if (f) pick.value = f.id; }
  ed.scrollIntoView({block: 'nearest', behavior: 'smooth'});
}

document.addEventListener('click', e => {
  const t = e.target, root = $('#today');
  if (!root.contains(t)) return;
  const day = D.days.find(x => x.date === currentKey);
  if (t.matches('.chg')) {
    const slot = t.dataset.slot, li = t.closest('li');
    openEditor(li.querySelector('.edwrap'), slot, getLog(currentKey).slots[slot], day ? candidates(day[slot], slot) : []);
  } else if (t.matches('.addx')) {
    openEditor($('#extra-ed'), 'extra', null, []);
  } else if (t.matches('.cancel')) {
    t.closest('.edwrap').innerHTML = '';
  } else if (t.matches('.save')) {
    const ed = t.closest('.ed'), slot = t.dataset.slot, L = getLog(currentKey);
    const f = D.foods.find(x => x.id === ed.querySelector('.pick').value);
    const entry = {name: (ed.querySelector('.nm').value || (f && f.name) || 'Food').trim()};
    ed.querySelectorAll('.n').forEach(i => entry[i.dataset.k] = +i.value || 0);
    if (slot === 'extra') L.extras.push(entry); else L.slots[slot] = entry;
    setLog(currentKey, L); renderToday(currentKey);
  } else if (t.matches('.remove')) {
    const L = getLog(currentKey); delete L.slots[t.dataset.slot]; setLog(currentKey, L); renderToday(currentKey);
  } else if (t.matches('.rmx')) {
    const L = getLog(currentKey); L.extras.splice(+t.dataset.i, 1); setLog(currentKey, L); renderToday(currentKey);
  } else if (t.matches('.copy')) {
    const lines = weekDates(t.dataset.week).map(k => [k, totals(k)]).filter(([, x]) => x.n)
      .map(([k, x]) => `${k}: ${r0(x.cal)} cal, ${r0(x.p)}g protein, ${r0(x.f)}g fiber, ${r1(x.sf)}g sat fat`);
    const txt = lines.join('\n') || 'Nothing logged this week yet.';
    (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(
      () => { t.textContent = 'Copied - paste it to Kiro'; }, () => { prompt('Copy this:', txt); });
  }
});
document.addEventListener('change', e => {
  const cb = e.target; if (!cb.matches('#today .slotcb')) return;
  const slot = cb.dataset.slot, L = getLog(currentKey), day = D.days.find(x => x.date === currentKey);
  if (cb.checked) {
    const plan = day && plannedFood(day, slot);
    if (plan) { L.slots[slot] = entryOf(plan); setLog(currentKey, L); renderToday(currentKey); }
    else { cb.checked = false; openEditor(cb.closest('li').querySelector('.edwrap'), slot, null, day ? candidates(day[slot], slot) : []); }
  } else {
    delete L.slots[slot]; setLog(currentKey, L); renderToday(currentKey);
  }
});

function wire(root){
  root.querySelectorAll('input[type=checkbox][data-key]').forEach(cb => {
    const k = 'hp:' + cb.dataset.key, saved = localStorage.getItem(k);
    if (saved !== null) cb.checked = saved === '1';
    const mark = () => { const li = cb.closest('li'); if (li) li.classList.toggle('done', cb.checked); progress(); };
    cb.onchange = () => { localStorage.setItem(k, cb.checked ? '1' : '0'); mark(); };
    mark();
  });
  progress();
}
function progress(){
  const bar = $('#bar'); if (!bar) return;
  const all = document.querySelectorAll('#today .items input[type=checkbox]'), done = [...all].filter(c => c.checked).length;
  bar.style.width = (all.length ? 100*done/all.length : 0) + '%';
}

function route(){
  let h = location.hash.replace(/^#/, '') || 'today';
  route.go(h);
}
route.go = h => {
  let id = h, dayKey = null;
  const m = h.match(/^today\/(\d{4}-\d{2}-\d{2})$/);
  if (m) { id = 'today'; dayKey = m[1]; }
  if (!document.getElementById('p-' + id)) id = 'today';
  if (id === 'today') renderToday(dayKey);
  document.querySelectorAll('.page').forEach(p => p.classList.toggle('on', p.id === 'p-' + id));
  const top = id.split('/')[0];
  document.querySelectorAll('nav a').forEach(a => a.classList.toggle('on', a.dataset.nav === top));
  window.scrollTo(0, 0);
};
window.addEventListener('hashchange', route);
document.addEventListener('click', e => {
  const a = e.target.closest('[data-scroll]'); if (!a) return;
  e.preventDefault(); const el = document.getElementById(a.dataset.scroll); if (el) el.scrollIntoView({behavior: 'smooth'});
});

const todayKey = iso(new Date());
document.querySelectorAll('.day').forEach(el => el.classList.toggle('today', el.dataset.date === todayKey));
wire($('#p-groceries'));
document.querySelectorAll('.grocery .clear').forEach(btn => btn.onclick = () =>
  btn.closest('.grocery').querySelectorAll('input').forEach(cb => {
    cb.checked = false; localStorage.setItem('hp:' + cb.dataset.key, '0'); cb.closest('li').classList.remove('done'); }));
route();
document.addEventListener('visibilitychange', () => { if (!document.hidden && /^#?(today)?$/.test(location.hash)) route(); });
</script>
</body></html>
'''

if __name__ == '__main__':
    build()
