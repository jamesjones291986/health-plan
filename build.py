"""Build the phone page (index.html) from the markdown in this repo.

    .venv/bin/python build.py

Run it after changing any plan, week, workout, recipe, or grocery file, then commit
index.html with the rest. GitHub Pages serves the repo root from main.
"""
import html
import json
import re
from datetime import datetime
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
DOCS = ROOT   # GitHub Pages serves the repo root
MD_EXT = ['tables', 'sane_lists']


def md(text):
    out = markdown.markdown(text, extensions=MD_EXT)
    out = re.sub(r'<table>', '<div class="tw"><table>', out)
    out = re.sub(r'</table>', '</table></div>', out)
    # task lists: "- [ ] item" -> a checkbox that remembers its state
    def box(m):
        checked, label = m.group(1).strip().lower() == 'x', m.group(2)
        key = re.sub(r'<[^>]+>', '', label).strip()
        return (f'<li class="task"><label><input type="checkbox" data-key="g:{html.escape(key, quote=True)}"'
                f'{" checked" if checked else ""}> <span>{label}</span></label>')
    return re.sub(r'<li>\[([ xX])\]\s*(.*?)(?=</li>|<ul>|<ol>)', box, out, flags=re.S)


def inline(text):
    out = markdown.markdown(text or '', extensions=MD_EXT)
    return re.sub(r'^<p>(.*)</p>$', r'\1', out.strip(), flags=re.S)


def section(text, title_re):
    """Return the '## ...' section whose heading matches title_re (heading line included)."""
    parts = re.split(r'(?m)^(?=## )', text)
    for p in parts:
        if re.match(rf'## .*{title_re}', p, flags=re.I):
            return p
    return ''


def table_rows(block):
    lines = [l for l in block.splitlines() if l.startswith('|')]
    if len(lines) < 3:
        return [], []
    cells = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    return cells(lines[0]), [cells(l) for l in lines[2:]]


def latest(folder, pattern='*.md'):
    files = sorted((ROOT / folder).glob(pattern))
    return files[-1] if files else None


def week_days(path):
    """Parse the 'Day by day' table into one dict per day."""
    text = path.read_text()
    year = int(path.stem[:4])
    hdr, rows = table_rows(section(text, 'Day by day'))
    days = []
    for r in rows:
        m = re.search(r'(\d{1,2})/(\d{1,2})', r[0])
        if not m:
            continue
        get = lambda k: r[k] if k < len(r) else ''
        plain = lambda s: re.sub(r'\*', '', s)
        days.append({
            'date': f'{year}-{int(m[1]):02d}-{int(m[2]):02d}',
            'label': plain(r[0]),
            'meal1': inline(get(1)), 'dinner': inline(get(2)), 'snack': inline(get(3)), 'move': inline(get(4)),
            'fast': 'fast' in get(1).lower(),
            'strength': 'strength' in get(4).lower(),
            'eatout': 'eating out' in get(2).lower(),
            'date_night': 'date night' in get(2).lower(),
        })
    rest = re.sub(r'(?ms)^## Day by day.*?(?=^## |\Z)', '', text)
    title = re.search(r'(?m)^# (.+)$', rest)
    rest = re.sub(r'(?m)^# .+$', '', rest, count=1)
    return days, rest, (title.group(1) if title else path.stem)


def build():
    plan = (ROOT / 'plan.md').read_text()
    workout = (ROOT / 'workouts/plan.md').read_text()
    weeks = sorted((ROOT / 'weeks').glob('*.md'))[-2:]
    all_days, week_html = [], []
    for w in weeks:
        days, rest, title = week_days(w)
        all_days += days
        week_html.append({'file': w.stem, 'title': title, 'days': days, 'rest': md(rest)})
    groceries = latest('groceries')
    recipes = load_recipes()

    data = {
        'days': all_days,
        'session': md(section(workout, 'The session')),
        'recipes': [{k: r[k] for k in ('id', 'title', 'macros', 'match', 'cats')} for r in recipes],
        'built': datetime.now().strftime('%a %b %-d, %-I:%M %p'),
    }

    week_tab = ''
    for w in reversed(week_html):
        cards = ''.join(
            f'<div class="day" data-date="{d["date"]}"><h3>{html.escape(d["label"])}</h3>'
            f'<p><b>Meal 1:</b> {d["meal1"]}</p><p><b>Dinner:</b> {d["dinner"]}</p>'
            f'<p><b>Snack:</b> {d["snack"]}</p><p><b>Move:</b> {d["move"]}</p></div>'
            for d in w['days'])
        week_tab += f'<section><h2>{html.escape(w["title"])}</h2>{cards}{w["rest"]}</section>'

    tabs = {
        'today': '<div id="today"></div>',
        'week': week_tab,
        'workout': md(workout) + md((ROOT / 'workouts/baseball-warmup.md').read_text()),
        'groceries': md(groceries.read_text()) + '<button id="clear-g">Uncheck all</button>' if groceries else '<p>No list yet.</p>',
        'plan': md(plan),
        'recipes': recipes_tab(recipes)
                   + '<h2>Food</h2>' + ''.join(f'<details><summary>{n}</summary>{md((ROOT / "food" / f).read_text())}</details>'
                                               for n, f in [('Preferences', 'preferences.md'), ('Restaurants', 'restaurants.md')]),
    }
    names = {'today': 'Today', 'week': 'Week', 'workout': 'Workout', 'groceries': 'Groceries',
             'plan': 'Plan', 'recipes': 'Recipes'}
    nav = ''.join(f'<button data-tab="{k}">{v}</button>' for k, v in names.items())
    panes = ''.join(f'<main id="tab-{k}" class="pane">{v}</main>' for k, v in tabs.items())

    page = TEMPLATE.replace('{{NAV}}', nav).replace('{{PANES}}', panes) \
                   .replace('{{DATA}}', json.dumps(data).replace('</', '<\\/'))
    (DOCS / 'index.html').write_text(page)
    (DOCS / '.nojekyll').write_text('')
    (DOCS / 'manifest.webmanifest').write_text(json.dumps({
        'name': 'Health Plan', 'short_name': 'Health', 'start_url': './', 'display': 'standalone',
        'background_color': '#0f172a', 'theme_color': '#0f172a'}))
    print(f'built index.html: {len(all_days)} days from {", ".join(w.name for w in weeks)}')


CATS = [('lunch', 'Meal 1 (lunch)'), ('snack', 'Snacks'), ('dinner', 'Dinners')]


def load_recipes():
    """recipes/<category>/<name>.md -> dicts. Line 2 may hold <!-- match: regex | also: cat -->."""
    out = []
    for cat, _ in CATS:
        for p in sorted((ROOT / 'recipes' / cat).glob('*.md')):
            text = p.read_text()
            title = re.search(r'(?m)^# (.+)$', text).group(1).strip()
            meta = re.search(r'<!--\s*(.*?)\s*-->', text)
            opts = dict(kv.split(':', 1) for kv in (meta.group(1).split(' | ') if meta else []) if ':' in kv)
            macros = re.search(r'(?m)^\*\*(.+?)\*\*\s*$', text)
            info = re.search(r'(?m)^\*\*.+?\*\*\s*\n(.+)$', text)
            body = re.sub(r'(?m)^# .+$|<!--.*?-->|^\*\*.+?\*\*\s*$', '', text, count=0)
            body = body.replace(info.group(1), '', 1) if info else body
            cats = [cat] + [c.strip() for c in opts.get('also', '').split(',') if c.strip()]
            out.append({'id': p.stem, 'title': title, 'macros': macros.group(1) if macros else '',
                        'info': info.group(1).strip() if info else '', 'match': opts.get('match', '').strip(),
                        'cats': cats, 'html': md(body)})
    return out


def recipes_tab(recipes):
    jump = ''
    groups = ''
    for cat, label in CATS:
        items = [r for r in recipes if cat in r['cats']]
        jump += (f'<div class="jump"><b>{label}</b>'
                 + ''.join(f'<a href="#" data-r="{r["id"]}">{html.escape(r["title"])}</a>' for r in items) + '</div>')
        groups += f'<h2 id="cat-{cat}">{label}</h2>'
        for r in items:
            rid = r['id'] if r['cats'][0] == cat else f"{r['id']}--{cat}"
            groups += (f'<details class="recipe" id="r-{rid}"><summary>{html.escape(r["title"])}'
                       f'<span class="macros">{html.escape(r["macros"])}</span>'
                       f'<span class="mute">{html.escape(r["info"])}</span></summary>{r["html"]}</details>')
    return f'<h1>Recipes</h1><div class="jumps">{jump}</div>{groups}'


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
:root{--bg:#0f172a;--card:#1e293b;--ink:#e2e8f0;--mute:#94a3b8;--acc:#38bdf8;--ok:#22c55e;--warn:#f59e0b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 -apple-system,system-ui,sans-serif;
     padding:0 0 calc(70px + env(safe-area-inset-bottom))}
nav{position:fixed;bottom:0;left:0;right:0;display:flex;background:#020617;border-top:1px solid #334155;
    padding-bottom:env(safe-area-inset-bottom);z-index:9}
nav button{flex:1;background:none;border:0;color:var(--mute);font-size:12px;padding:12px 2px}
nav button.on{color:var(--acc);font-weight:600}
.pane{display:none;padding:14px 14px 20px;max-width:720px;margin:0 auto}
.pane.on{display:block}
h1{font-size:22px;margin:6px 0 2px} h2{font-size:18px;margin:22px 0 8px;color:var(--acc)} h3{font-size:16px;margin:14px 0 6px}
a{color:var(--acc)}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0}
table{border-collapse:collapse;font-size:14px;min-width:100%}
th,td{border-bottom:1px solid #334155;padding:6px 8px;text-align:left;vertical-align:top}
th{color:var(--mute);font-weight:600}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 12px}
.tag{background:#334155;border-radius:999px;padding:3px 10px;font-size:13px}
.tag.fast{background:var(--warn);color:#000}.tag.weigh{background:var(--acc);color:#000}
.items{list-style:none;padding:0;margin:0}
.items li{background:var(--card);border-radius:12px;margin:8px 0;padding:12px}
.items label{display:flex;gap:12px;align-items:flex-start}
.items .t{color:var(--mute);font-size:13px;min-width:62px}
.items .w{flex:1}
input[type=checkbox]{width:22px;height:22px;flex:none;accent-color:var(--ok);margin:1px 0 0}
li.done .w{opacity:.5;text-decoration:line-through}
li.task{list-style:none;margin-left:-22px;padding:4px 0} li.task label{display:flex;gap:10px}
details{background:var(--card);border-radius:12px;margin:8px 0;padding:10px 12px}
summary{font-weight:600;cursor:pointer}
.day{background:var(--card);border-radius:12px;padding:4px 12px 8px;margin:10px 0}
.day.today{outline:2px solid var(--acc)}
.day p{margin:6px 0}
.mute{color:var(--mute);font-size:13px}
.daynav{display:flex;justify-content:space-between;align-items:center}
.daynav button,#clear-g{background:var(--card);color:var(--ink);border:0;border-radius:10px;padding:8px 14px;font-size:15px}
.progress{height:6px;background:#334155;border-radius:3px;overflow:hidden;margin:4px 0 6px}
.progress div{height:100%;background:var(--ok);width:0}
.jumps{display:grid;gap:10px;margin:10px 0 4px}
.jump{background:var(--card);border-radius:12px;padding:10px 12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.jump b{width:100%;font-size:14px;color:var(--mute)}
.jump a{background:#334155;color:var(--ink);text-decoration:none;border-radius:999px;padding:5px 11px;font-size:14px}
details.recipe summary{display:flex;flex-direction:column;gap:2px;list-style:none}
details.recipe summary::-webkit-details-marker{display:none}
details.recipe h2{font-size:15px;color:var(--ink);margin:14px 0 4px}
details.recipe[open]{outline:2px solid var(--acc)}
.macros{display:block;color:var(--ok);font-size:13px;font-weight:500}
.rlist{list-style:none;padding:0;margin:0}
.rlist li{background:var(--card);border-radius:12px;margin:8px 0;padding:10px 12px;display:flex;gap:12px}
.rlist .t{color:var(--mute);font-size:13px;min-width:62px;padding-top:2px}
.rlist .w{flex:1} .rlist .w > a:not(.other){font-weight:600;text-decoration:none}
.rlist .other{display:block;font-size:13px;margin-top:4px}
</style></head>
<body>
{{PANES}}
<nav>{{NAV}}</nav>
<script>
const D = {{DATA}};
const $ = s => document.querySelector(s);
const iso = d => d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
let offset = 0;
{ const m = location.hash.match(/(\d{4}-\d{2}-\d{2})/);   // #2026-12-02 opens that day
  if (m) { const t = new Date(m[1]+'T12:00'), n = new Date(); n.setHours(12,0,0,0); offset = Math.round((t-n)/864e5); } }

function show(tab){
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === 'tab-'+tab));
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
  window.scrollTo(0,0);
}
document.querySelectorAll('nav button').forEach(b => b.onclick = () => show(b.dataset.tab));

function itemsFor(day, dow){
  const it = [];
  it.push(['7:00', 'Wake up, water. BP reading before coffee.']);
  if (dow === 4) it.push(['7:15', '<b>Weigh-in</b> (after bathroom, before coffee). Log it in the tracker.']);
  it.push(['8:30', day.fast ? 'Coffee - <b>black</b> (fast day)' : 'Coffee. Last caffeine by 3:30.']);
  it.push(['Late AM', day.move + (day.strength ? ' <span class="mute">(session below)</span>' : '')]);
  it.push(['12:00', day.fast ? '<b>Fast</b> - water + black coffee until dinner' : '<b>Meal 1:</b> ' + day.meal1]);
  it.push(['3:30-5', '<b>Dinner:</b> ' + day.dinner]);
  it.push(['By 7:00', '<b>Snack:</b> ' + day.snack + '. Window closes at 7.']);
  it.push(['Night', 'Log today in Cronometer. Metamucil before bed.']);
  if (dow === 2) it.push(['Night', 'Grocery list for tomorrow + ask what she is cooking']);
  return it;
}

function renderToday(){
  const d = new Date(); d.setDate(d.getDate() + offset);
  const key = iso(d), dow = d.getDay();
  const day = D.days.find(x => x.date === key);
  const title = d.toLocaleDateString(undefined, {weekday:'long', month:'short', day:'numeric'});
  let h = `<div class="daynav"><button id="prev">&lsaquo;</button><div><h1>${offset===0?'Today':title}</h1>
           <div class="mute">${offset===0?title:''}</div></div><button id="next">&rsaquo;</button></div>`;
  if (!day){
    h += `<p>No plan for this day yet.</p><p class="mute">The newest week file covers ${D.days.length ? D.days[0].label+' to '+D.days[D.days.length-1].label : 'nothing'}.</p>`;
  } else {
    const tags = [];
    if (day.fast) tags.push('<span class="tag fast">Fast day</span>');
    if (dow === 4) tags.push('<span class="tag weigh">Weigh-in</span>');
    if (dow === 3) tags.push('<span class="tag">Groceries</span>');
    if (day.eatout) tags.push('<span class="tag">Eating out</span>');
    if (day.date_night) tags.push('<span class="tag">Date night</span>');
    if (day.strength) tags.push('<span class="tag">Strength</span>');
    h += `<div class="tags">${tags.join('')}</div><div class="progress"><div id="bar"></div></div><ul class="items">`;
    itemsFor(day, dow).forEach(([t, w], i) => {
      h += `<li><label><input type="checkbox" data-key="d:${key}:${i}"><span class="t">${t}</span><span class="w">${w}</span></label></li>`;
    });
    h += '</ul>';
    if (day.strength) h += `<details open><summary>Today's session</summary>${D.session}</details>`;
    const strip = s => s.replace(/<[^>]+>/g, '');
    const find = text => D.recipes.filter(r => r.match && new RegExp(r.match, 'i').test(strip(text)));
    const slots = day.fast ? [['Dinner', day.dinner, 'dinner'], ['Snack', day.snack, 'snack']]
                           : [['Meal 1', day.meal1, 'lunch'], ['Dinner', day.dinner, 'dinner'], ['Snack', day.snack, 'snack']];
    h += '<h2>Recipes for today</h2><ul class="rlist">';
    slots.forEach(([slot, text, cat]) => {
      const hits = find(text);
      h += `<li><span class="t">${slot}</span><span class="w">` +
           (hits.length ? hits.map(r => `<a href="#" data-r="${r.id}">${r.title}</a><span class="macros">${r.macros}</span>`).join('')
                        : `<span class="mute">${strip(text)} - no recipe</span>`) +
           ` <a href="#" class="other" data-cat="${cat}">Other ${cat === 'lunch' ? 'lunch' : cat} recipes &rsaquo;</a></span></li>`;
    });
    h += '</ul>';
  }
  h += `<p class="mute">Updated ${D.built}</p>`;
  $('#today').innerHTML = h;
  $('#prev').onclick = () => { offset--; renderToday(); };
  $('#next').onclick = () => { offset++; renderToday(); };
  wire($('#today'));
}

function wire(root){
  root.querySelectorAll('input[type=checkbox][data-key]').forEach(cb => {
    const k = 'hp:' + cb.dataset.key, saved = localStorage.getItem(k);
    if (saved !== null) cb.checked = saved === '1';
    const mark = () => { const li = cb.closest('li'); if (li) li.classList.toggle('done', cb.checked); progress(); };
    cb.onchange = () => { localStorage.setItem(k, cb.checked ? '1' : '0'); mark(); };
    mark();
  });
}
function progress(){
  const bar = $('#bar'); if (!bar) return;
  const all = document.querySelectorAll('#today .items input'), done = [...all].filter(c => c.checked).length;
  bar.style.width = (all.length ? 100*done/all.length : 0) + '%';
}

const todayKey = iso(new Date());
document.querySelectorAll('.day').forEach(el => el.classList.toggle('today', el.dataset.date === todayKey));
wire($('#tab-groceries'));
const clr = $('#clear-g');
if (clr) clr.onclick = () => { document.querySelectorAll('#tab-groceries input').forEach(cb => { cb.checked = false; localStorage.setItem('hp:'+cb.dataset.key, '0'); cb.closest('li').classList.remove('done'); }); };
renderToday();
document.addEventListener('click', e => {
  const a = e.target.closest('[data-r],[data-cat]'); if (!a) return;
  e.preventDefault();
  show('recipes');
  if (a.dataset.r) {
    document.querySelectorAll('#tab-recipes details.recipe').forEach(d => d.open = false);
    const el = document.getElementById('r-' + a.dataset.r);
    if (el) { el.open = true; el.scrollIntoView({block: 'start'}); window.scrollBy(0, -8); }
  } else {
    const el = document.getElementById('cat-' + a.dataset.cat); if (el) el.scrollIntoView({block: 'start'});
  }
});
show((location.hash.match(/tab=(\w+)/) || [])[1] || 'today');
{ const m = location.hash.match(/r=([\w-]+)/); if (m) { const a = document.createElement('a'); a.dataset.r = m[1]; document.body.appendChild(a); a.click(); a.remove(); } }
document.addEventListener('visibilitychange', () => { if (!document.hidden && offset === 0) renderToday(); });
</script>
</body></html>
'''

if __name__ == '__main__':
    build()
