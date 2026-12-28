"""Refresh local Country of the Day pages with Python 3."""
import argparse
import re
from html import escape, unescape
import json
from pathlib import Path
from urllib.parse import quote

HOME = 'https://sethhyatt8.github.io/country-of-the-day/'
BRIEF = 'https://tiny-darkgoldenrod-caribou-43.hostingersite.com/'
APPS = [
    ('Briefings', BRIEF), ('Usage', BRIEF + 'usage.php'),
    ('Country of the Day', HOME), ('Country archive', HOME + '#archiveList'),
    ('Zog Questions', 'https://astute-limegreen-locust-64.hostingersite.com/'),
    ('Lists', 'https://lofty-sienna-wombat-16.hostingersite.com/'),
    ('My Rounds', 'https://middle-orange-jellyfish-61.hostingersite.com/'),
]
CSS = """<style>
.sh-apps{box-sizing:border-box;display:flex;flex:0 0 auto;align-items:center;gap:4px;overflow-x:auto;overscroll-behavior-x:contain;background:#17301f;color:white;padding:calc(5px + env(safe-area-inset-top,0px)) max(10px,env(safe-area-inset-right)) 5px max(10px,env(safe-area-inset-left));scrollbar-width:thin;box-shadow:inset 0 -1px #ffffff26}
.sh-apps a{flex:none;white-space:nowrap;font:600 14px/20px system-ui,sans-serif;letter-spacing:normal;text-decoration:none;color:#eff6ef;padding:12px;border-radius:999px}
.sh-apps a:first-child{margin-left:auto}
.sh-apps a:last-child{margin-right:auto}
.sh-apps a:hover{background:#ffffff20}
.sh-apps a[aria-current]{background:#e0f3cd;color:#17301f}
.sh-apps a:focus-visible{outline:2px solid #ffcf72;outline-offset:-2px}
#archiveList{background:#f8f4e7;color:#0b2239;font:15px/1.4 system-ui,sans-serif}
#archiveList summary{cursor:pointer;padding:14px 16px;font:bold 19px Georgia,serif;border-bottom:2px solid #0b2239}
#archiveList nav{padding:8px;overflow:auto;max-height:38vh}
#archiveList a{display:block;padding:10px 12px;color:inherit;text-decoration:none;border-radius:5px;font-weight:650}
#archiveList small{display:block;font-size:12px;font-weight:400;margin-top:3px}
#archiveList a:hover{background:#e9dfc6}
#archiveList a[aria-current]{background:#0b2239;color:#fff4d7}
@media screen and (min-width:1320px){
 body:not(.sheetonly){padding-left:264px}
 body:not(.sheetonly) .sh-apps{margin-left:-264px}
 #archiveList{position:absolute;left:12px;width:240px;border-radius:6px;margin-top:12px}
 #archiveList nav{max-height:min(744px,75vh)}
}
body.sheetonly .sh-apps,body.sheetonly #archiveList{display:none !important}
@media print{.sh-apps,#archiveList,#cotdMaptap,body .cotd-maptap{display:none !important}}
body.sheetonly .cotd-maptap{display:none !important}
.cotd-maptap .cotd-maptap-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:0 0 10px}
.cotd-maptap .cotd-maptap-head h2{margin:0}
.cotd-maptap .cotd-maptap-head a{font:600 13px/1.4 system-ui,sans-serif;color:#17301f;text-decoration:none;border-bottom:1px solid #17301f66;white-space:nowrap}
.cotd-maptap .cotd-maptap-head a:hover{border-bottom-color:#17301f}
.cotd-maptap iframe{display:block;width:100%;height:520px;border:0;border-radius:6px;background:#fff}
@media print{.cotd-pol{display:none !important}}
body.sheetonly .cotd-pol{display:none !important}
.cotd-pol{color:#142530;font:15px/1.5 "Segoe UI",system-ui,sans-serif}
.cotd-pol .pol-top{display:flex;justify-content:space-between;align-items:baseline;gap:4px 16px;flex-wrap:wrap;margin-bottom:12px}
.cotd-pol .pol-top span,.cotd-pol .pol-sub{font-size:13px;color:#4A5B62}
.cotd-pol .pol-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.cotd-pol .pol-box{background:#FFFCF0;border:1px solid #D8CCAA;border-top:3px solid #17616B;padding:12px 14px}
.cotd-pol .pol-box.ties{border-top-color:#C77B29}
.cotd-pol .pol-box.vote{border-top-color:#B3382E}
.cotd-pol h3{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#17616B;margin:0 0 6px}
.cotd-pol .ties h3{color:#8A5210}
.cotd-pol .vote h3{color:#B3382E}
.cotd-pol .pol-lead{font:700 19px/1.3 Georgia,serif;color:#0B2239;margin-bottom:4px}
.cotd-pol .pol-box p+p,.cotd-pol .pol-box dl{margin-top:7px}
.cotd-pol dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px}
.cotd-pol dt{color:#4A5B62}
.cotd-pol dd{margin:0;font-weight:600;color:#0B2239}
.cotd-pol dd small{font-size:13px;font-weight:400;color:#4A5B62}
.cotd-pol .pol-chips{display:flex;flex-wrap:wrap;gap:6px;list-style:none;margin:0 0 8px;padding:0}
.cotd-pol .pol-chips li{background:#DDEBE8;color:#0B3B42;border-radius:4px;padding:3px 9px;font-size:14px}
.cotd-pol .pol-chips small,.cotd-pol .pol-list small{font-size:12.5px;color:#3D4F57}
.cotd-pol dd small{white-space:nowrap}
.cotd-pol .pol-list{list-style:none;margin:0;padding:0}
.cotd-pol .pol-list li{padding:6px 0;border-top:1px solid #E6DCC0}
.cotd-pol .pol-list li:first-child{border-top:0}
.cotd-pol .pol-tag{display:inline-block;border:1px solid currentColor;border-radius:4px;padding:0 6px;margin-left:5px;font-size:12px;font-weight:600;color:#6B4310}
.cotd-pol .pol-tag.strong{background:#8A5210;border-color:#8A5210;color:#fff}
.cotd-pol .pol-tag.disputed{border-style:dashed}
.cotd-pol details{margin-top:12px;font-size:13px}
.cotd-pol summary{cursor:pointer;padding:6px 0;font-weight:600;color:#0B2239}
.cotd-pol details ul{columns:2;column-gap:24px;padding-left:18px;margin:4px 0 0}
.cotd-pol details li{break-inside:avoid;margin-bottom:4px;overflow-wrap:anywhere}
.cotd-pol details a{color:#17616B}
@media screen and (max-width:760px){
 .cotd-pol .pol-grid{grid-template-columns:minmax(0,1fr)}
 .cotd-pol details ul{columns:1}
}
/* The sheet has no phone layout, so a phone shows the page zoomed out. Enlarge this card to stay readable. */
@media screen and (max-device-width:760px){
 .cotd-pol{zoom:2.2;width:5in;padding:14px 14px 18px}
 .cotd-pol .pol-grid{grid-template-columns:minmax(0,1fr)}
 .cotd-pol details ul{columns:1}
}
</style>"""

MAP = r"""<style>
@media screen {
 body:not(.sheetonly) .sheet {height:auto; min-height:8.5in}
 .mapwrap {--layer-height:calc(52px + env(safe-area-inset-bottom,0px))}
 body:not(.sheetonly) #mapViewport.expanded {
   position:fixed; inset:0 0 var(--layer-height); width:100%; height:auto; z-index:40;
   background:#10283c; touch-action:none;
 }
 body:not(.sheetonly):has(#mapViewport.expanded){overflow:hidden}
 body:not(.sheetonly) .expanded #mapInner,
 body:not(.sheetonly) .expanded #mapInner svg {width:100%; height:100%}
 body:not(.sheetonly) #mapInner .layerOff {display:none}
 body:not(.sheetonly) #mapInner .mapSymbol {
   transform-origin:var(--anchor); scale:var(--symbolScale,1);
 }
}
#mapViewport .mapctl {align-items:flex-end}
.layerBar .expandButton {margin-left:auto; flex:none; width:auto; height:30px; padding:0 10px; font:bold 12px Arial; border-radius:6px; border:1px solid #0B2239; background:rgba(255,252,240,.94); color:#0B2239; box-shadow:0 1px 3px rgba(0,0,0,.3); cursor:pointer}
.layerBar .expandButton:hover {background:#fff}
.layerBar .expandButton:focus-visible {outline:2px solid #ffcf72; outline-offset:1px}
.mapwrap .layerBar {position:static; flex-wrap:wrap; margin-top:4px; padding:3px 8px; gap:0 12px; border-radius:8px; cursor:default}
@media screen {
 #mapViewport.expanded + .layerBar {
   position:fixed; inset:auto 0 0; z-index:40; height:var(--layer-height); box-sizing:border-box;
   padding-bottom:env(safe-area-inset-bottom,0px); flex-wrap:nowrap; overflow-x:auto;
   border-radius:0; background:#fffcf0; scrollbar-width:thin;
 }
}
.layerBar label {flex:none; white-space:nowrap}
.layerBar label {display:flex; align-items:center; gap:4px; min-height:28px; cursor:pointer}
</style>
<script>
(() => {
  const panel = document.getElementById('mapViewport');
  const map = document.getElementById('mapInner');
  if (!panel || !map || document.body.classList.contains('sheetonly')) return;
  const all = selector => [...map.querySelectorAll(selector)];
  const controls = panel.querySelector('.mapctl');
  const terrain = panel.querySelector('.terrainctl');
  const bar = document.createElement('div');
  bar.className = 'terrainctl layerBar';
  panel.after(bar);
  terrain.classList.remove('terrainctl');
  bar.append(terrain);

  function layer(name, nodes) {
    if (!nodes.length) return;
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.checked = true;
    input.onchange = () => nodes.forEach(n => n.classList.toggle('layerOff', !input.checked));
    label.append(input, name);
    bar.append(label);
  }

  // Keep rotated river names in their original SVG coordinate system.
  function symbol(node, x, y) {
    if (node.hasAttribute('transform')) {
      const group = document.createElementNS(node.namespaceURI, 'g');
      node.replaceWith(group);
      group.append(node);
      node = group;
    }
    node.style.setProperty('--anchor', x + 'px ' + y + 'px');
    node.classList.add('mapSymbol');
  }
  const cities = all('g.cityhit[data-city]');
  const sites = all('g.sitehit[data-site]');
  for (const group of [...cities, ...sites]) {
    const marker = group.querySelector('circle,path,rect,polygon');
    if (!marker) continue;
    const box = marker.getBBox();
    symbol(group, box.x + box.width/2, box.y + box.height/2);
  }
  const rivers = all('text.river,path[stroke="#0066CC" i],path[stroke="rgba(255,255,255,.65)"]');
  const regions = all('text.province,path[stroke-dasharray][stroke="#8A5A24" i],path[stroke="rgba(255,252,240,.60)"]');
  const peaks = all('path[fill="#0B2239" i][stroke="#fff" i]').filter(p => !p.closest('.cityhit,.sitehit'));
  for (const marker of peaks) {
    const box = marker.getBBox();
    symbol(marker, box.x + box.width/2, box.y + box.height/2);
  }
  for (const text of all('text.province,text.river,text.neighbour,text.peak')) {
    if (text.matches('.peak')) {
      if (text.textContent.trim() === 'N') continue;
      peaks.push(text);
    }
    let x = +text.getAttribute('x'), y = +text.getAttribute('y');
    // The generator draws a leader and its halo immediately before the name.
    let line = text.previousElementSibling;
    while (line?.matches('line') && +line.getAttribute('x2') === +text.getAttribute('x')
           && +line.getAttribute('y2') === +text.getAttribute('y')) {
      x = +line.getAttribute('x1');
      y = +line.getAttribute('y1');
      symbol(line, x, y);
      if (text.matches('.province')) regions.push(line);
      if (text.matches('.river')) rivers.push(line);
      if (text.matches('.peak')) peaks.push(line);
      line = line.previousElementSibling;
    }
    symbol(text, x, y);
  }
  layer('Cities', cities);
  layer('Rivers', rivers);
  layer('Provinces/Regions', regions);
  layer('Sites', sites);
  layer('Peaks', peaks);
  // Country border: dark halo, white core and yellow edge (the generator draws all three).
  layer('Country border', all('path[stroke="rgba(8,20,35,.92)"],path[stroke="#FFFFFF" i][stroke-width="4.4"],path[stroke="#FFD23F" i]'));

  // Follow mapApply without changing its translation, scale or reset logic.
  let lastZoom = 1;
  function resizeSymbols() {
    const zoom = Number(/scale\(([^)]+)\)/.exec(map.style.transform)?.[1] || 1);
    if (zoom === lastZoom) return;
    lastZoom = zoom;
    panel.style.setProperty('--symbolScale', String(zoom ** -0.55));
  }
  new MutationObserver(resizeSymbols).observe(map, {attributeFilter:['style']});
  resizeSymbols();

  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'expandButton';
  bar.append(button);
  const root = document.documentElement;
  let native = false;
  function expand(on) {
    panel.classList.toggle('expanded', on);
    button.textContent = on ? 'Exit full screen' : 'Full screen';
    button.setAttribute('aria-pressed', String(on));
  }
  expand(false);
  function leave() {
    expand(false);
    if (native && document.fullscreenElement === root) document.exitFullscreen().catch(() => {});
    native = false;
  }
  button.onclick = async () => {
    if (panel.classList.contains('expanded')) return leave();
    expand(true);
    // Keep sibling dialogs available above the fixed map.
    if (!document.fullscreenElement && root.requestFullscreen) {
      try {
        await root.requestFullscreen();
        native = document.fullscreenElement === root;
        if (!panel.classList.contains('expanded')) leave();
      } catch { /* Fixed layout remains active when fullscreen is denied. */ }
    }
  };
  document.addEventListener('fullscreenchange', () => {
    if (native && document.fullscreenElement !== root) leave();
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || e.repeat || !panel.classList.contains('expanded')) return;
    if (document.querySelector('.modal.open')) {
      e.preventDefault();
      return;
    }
    leave();
  }, true); // Check before the sheet's bubbling listener dismisses the dialog.
})();
</script>"""


def marked(name, content):
    return f'<!-- BEGIN COTD {name} -->{content}<!-- END COTD {name} -->'

def clean(page):
    page = re.sub(r'<!-- BEGIN COTD (STYLE|NAV|MAP|MAPTAP|POLITICS) -->.*?<!-- END COTD \1 -->', '', page, flags=re.S)
    page = re.sub(r"""<nav\b[^>]*\bid=["']archiveList["'][^>]*>.*?</nav>""", '', page, flags=re.S|re.I)
    return re.sub(r'<style>\s*@media\s+print\s*\{\s*#archiveList\s*\{[^{}]*\}\s*\}\s*body\.sheetonly\s+#archiveList\s*\{[^{}]*\}\s*</style>', '', page, flags=re.I)

def metadata(page, path):
    title = re.search(r'<title>\s*([^<]+?)\s+—\s+Country of the Day\s+#(\d+)\s*</title>', page)
    kicker = re.search(r'Country of the Day\s*·\s*Sheet #(\d+)\s*·\s*([^<]+)', page)
    if not title or not kicker or title[2] != kicker[1]:
        raise ValueError(f'Check title and kicker in {path}')
    return title[2], unescape(title[1]), unescape(kicker[2].strip())

def navigation(entries, current, home):
    active = HOME if home else HOME + '#archiveList'
    lines = ['<nav class="sh-apps" aria-label="Personal apps">']
    selected = ' aria-current="page"'
    for label, url in APPS:
        lines.append(f'<a href="{url}"{selected if url == active else ""}>{label}</a>')
    lines.extend(['</nav>', '<details id="archiveList" open><summary>Country archive</summary>',
                  '<nav aria-label="Published sheets">'])
    for (number, country, date), path in entries:
        state = selected if path == current else ''
        lines.append(f'<a href="{quote(path.name)}"{state}>#{number} · {escape(country)}<small>{escape(date)}</small></a>')
    lines.append("""</nav></details>
<script>
(() => {
  const archive = document.getElementById('archiveList');
  const layout = matchMedia('(min-width:1320px)');
  const sync = () => { archive.open = layout.matches || location.hash === '#archiveList'; };
  sync();
  layout.addEventListener('change', sync);
  window.addEventListener('hashchange', sync);
  document.querySelector('.sh-apps a[href$="#archiveList"]').addEventListener('click', () => {
    archive.open = true;
  });
})();
</script>""")
    return marked('NAV', '\n'.join(lines))

DRILLS_FILE = Path(__file__).resolve().with_name('maptap_drills.json')

def load_drills():
    """Country slug -> MapTap drill code. Edit maptap_drills.json to add future countries."""
    if not DRILLS_FILE.exists():
        return {}
    data = json.loads(DRILLS_FILE.read_text(encoding='utf-8'))
    return {str(k).lower(): str(v).strip() for k, v in data.items() if str(v).strip()}

def maptap_card(country, code):
    title = f'{country} Major Cities'
    code = quote(code, safe='')
    card = (f'<section class="extras quiz cotd-maptap" id="cotdMaptap" aria-label="{escape(title)}">'
            f'<div class="cotd-maptap-head"><h2>PRACTICE ON MAPTAP \u2014 MAJOR CITIES</h2>'
            f'<a href="https://maptap.gg/d/{code}" target="_blank" rel="noopener">Open in MapTap \u2197</a></div>'
            f'<iframe src="https://maptap.gg/embed/d/{code}" width="100%" height="520" style="border:0" '
            f'title="{escape(title)}" loading="lazy" allowfullscreen></iframe></section>')
    return marked('MAPTAP', card)

def add_maptap(page, country, code, path):
    """Put the drill card right after the photo gallery (outside .sheet). Skip if the page already has a MapTap drill."""
    if not code or 'maptap.gg/embed/' in page:
        return page
    galleries = list(re.finditer(r'<section class="extras">\s*<h2>Beautiful\b.*?</section>', page, flags=re.S))
    if len(galleries) != 1:
        raise ValueError(f'Expected one photo gallery in {path}, found {len(galleries)}')
    end = galleries[0].end()
    sheet_open = page.find('<div class="sheet">')
    if sheet_open != -1 and end < sheet_open:
        raise ValueError(f'Photo gallery is not after the sheet in {path}')
    return page[:end] + maptap_card(country, code) + page[end:]

POLITICS_FILE = Path(__file__).resolve().with_name('politics.json')

def load_politics():
    """Country slug -> political climate facts. Add a country to politics.json and its page gets the card."""
    if not POLITICS_FILE.exists():
        return {}
    facts = json.loads(POLITICS_FILE.read_text(encoding='utf-8'))
    # "aka" lists other page names the same country might get, such as cape-verde for cabo-verde.
    other_names = {name: entry for entry in facts.values() for name in entry.get('aka', [])}
    return {**other_names, **facts}

MONTHS = ('January February March April May June July August September October November December').split()

def nice_date(value):
    """2026-07-02 -> 2 July 2026, 2027-08 -> August 2027. Anything else stays as written."""
    m = re.fullmatch(r'(\d{4})-(\d\d)(?:-(\d\d))?', value or '')
    if not m:
        return value or ''
    return ' '.join(filter(None, [m[3] and str(int(m[3])), MONTHS[int(m[2]) - 1], m[1]]))

def politics_card(p):
    def para(text, label=''):
        return f'<p>{f"<b>{label}</b> " if label else ""}{escape(text)}</p>' if text else ''
    def group(g):
        full = f' <small>{escape(g["name"])}</small>' if g['name'] != g['short'] else ''
        return f'<b>{escape(g["short"])}</b>{full}'
    leaders = ''.join(f'<dt>{escape(x["role"])}</dt><dd>{escape(x["name"])} <small>since {escape(nice_date(x["since"]))}</small></dd>'
                      for x in p['leaders'])
    members = [g for g in p['groups'] if g['status'] == 'member']
    others = [g for g in p['groups'] if g['status'] != 'member']
    chips = ''.join(f'<li>{group(g)}</li>' for g in members)
    notes = ''.join(f'<li>{group(g)}<span class="pol-tag">{escape(g["status"])}</span><br>'
                    f'{escape(g["note"] or "")}</li>' for g in others)
    ties = ''.join(f'<li><b>{escape(t["with"])}</b><span class="pol-tag {escape(t["strength"])}">{escape(t["strength"])}</span>'
                   f'{"<span class=pol-tag>treaty</span>" if t["treaty"] else ""}<br>{escape(t["reason"])}</li>' for t in p['ties'])
    e = p['election']
    lead = e['trend'] or e['whyNoTrend'] or 'No clear trend.'
    voted = f'<p class="pol-sub">{escape(e["type"])}, {escape(nice_date(e["date"]))}</p>' if e['date'] else ''
    after = p['next']
    coming = f'{nice_date(after["date"])}: {after["what"]}' if after['date'] else after['what']
    sources = ''.join(f'<li><a href="{escape(s["url"])}" target="_blank" rel="noopener">{escape(s["title"])}</a></li>'
                      for s in p['sources'] if s['url'].startswith('https://'))
    return marked('POLITICS', f"""<section class="extras cotd-pol" id="cotdPolitics" aria-label="Political climate">
<div class="pol-top"><h2>Political climate</h2><span>Checked {escape(nice_date(p['checked']))}</span></div>
<div class="pol-grid">
<div class="pol-box"><h3>Political system</h3><p class="pol-lead">{escape(p['system'])}</p>{para(p['inPractice'])}<dl>{leaders}<dt>In power</dt><dd>{escape(p['ruling'])}</dd></dl></div>
<div class="pol-box vote"><h3>Last election and trend</h3><p class="pol-lead">{escape(lead)}</p>{voted}{para(e['result'])}{para(e['previous'], 'Before:')}{para(e['observers'], 'Observers:')}{para(coming, 'Next:')}</div>
<div class="pol-box"><h3>Official groups</h3>{f'<ul class="pol-chips" aria-label="Member of">{chips}</ul>' if chips else ''}{f'<ul class="pol-list">{notes}</ul>' if notes else ''}</div>
<div class="pol-box ties"><h3>Unofficial ties and influence</h3><p class="pol-sub">Known alignments outside those groups. How strong they are is a judgment.</p>{f'<ul class="pol-list">{ties}</ul>' if ties else '<p>None that stand out.</p>'}</div>
</div>
<details><summary>Sources ({sources.count('<li>')})</summary><ul>{sources}</ul></details>
</section>""")

def add_politics(page, facts, path):
    """Put the card between the printed sheet and the photo gallery."""
    if not facts:
        return page
    galleries = list(re.finditer(r'<section class="extras">\s*<h2>Beautiful\b', page))
    if len(galleries) != 1 or galleries[0].start() < page.find('<div class="sheet">'):
        raise ValueError(f'Expected one photo gallery after the sheet in {path}')
    at = galleries[0].start()
    return page[:at] + politics_card(facts) + page[at:]

def read(path):
    return path.read_bytes().decode('utf-8')

def main(root):
    index = root / 'index.html'
    entries = [(metadata(read(p), p), p) for p in sorted(root.glob('country-*.html'))]
    entries.sort(key=lambda item: int(item[0][0]), reverse=True)
    today = metadata(read(index), index)
    matches = [p for info, p in entries if info == today]
    if len(matches) != 1:
        raise ValueError('Expected one country file matching index.html')
    drills = load_drills()
    politics = load_politics()
    slug_of = {p: p.stem[len('country-'):].lower() for _, p in entries}
    info_of = {p: info for info, p in entries}
    changed = []
    for path in [index] + [p for _, p in entries]:
        original = read(path)
        page = clean(original)
        body = re.search(r'<body\b[^>]*>', page, re.I)
        if not body or '</head>' not in page or 'id="archiveList"' in page:
            raise ValueError(f'Unexpected layout in {path}')
        nav = navigation(entries, matches[0] if path == index else path, path == index)
        page = page[:body.end()] + nav + page[body.end():]
        page = page.replace('</head>', marked('STYLE', CSS) + '</head>', 1)
        if '</body>' not in page:
            raise ValueError(f'Missing closing body in {path}')
        page = page.replace('</body>', marked('MAP', MAP) + '</body>', 1)
        sheet_path = matches[0] if path == index else path
        page = add_politics(page, politics.get(slug_of[sheet_path]), path)
        page = add_maptap(page, info_of[sheet_path][1], drills.get(slug_of[sheet_path]), path)
        if page != original:
            path.write_bytes(page.encode('utf-8'))
            changed.append(path.name)
    print(f'{len(entries)} sheets, {len(changed)} pages updated', ', '.join(changed[:5]))
    missing = sorted(set(slug_of.values()) - set(politics))
    if missing:
        print('No political climate facts in politics.json for:', ', '.join(missing))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo_dir', type=Path)
    main(parser.parse_args().repo_dir)
