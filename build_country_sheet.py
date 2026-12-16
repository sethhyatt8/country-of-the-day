#!/usr/bin/env python3
"""Country of the Day - one-sheet map generator (stdlib only).

Usage:
  python build_country_sheet.py --facts data/afghanistan_facts.json --data-dir data --out country-afghanistan.html

Expects in --data-dir (prefix = country slug, e.g. 'afghanistan'):
  <slug>_country_boundary.geojson, <slug>_admin1_provinces.geojson,
  <slug>_admin0_countries_view.geojson, populated_places_view.geojson,
  rivers_view.geojson, lakes_view.geojson,
  <slug>_sentinel2_satellite_z7.jpg + _georef.json (preferred map surface;
  falls back to _z8, then <slug>_shaded_relief_hires.png),
  flag PNGs named in the facts file (flag.files, .png sibling of each file).
Optional, used when present:
  <slug>_languages.json          official-language script samples
  cities/<city>_close_z14.jpg    unlabeled satellite close-up (~10 km)
  cities/<city>_area_z11.jpg     unlabeled satellite area view (~30 km)
  photos/CREDITS.json            credited photos: groups 'beauty',
                                  'sign' and 'city:<City Name>'
See README.md.
"""
import argparse, base64, html, json, math, os, sys

EOX_ATTR = "EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2025)"
ACCENT = "#0057FF"  # one bold cobalt for cities, rivers and sites: pops on warm terrain

def load_json(p):
    with open(p, encoding='utf-8') as f: return json.load(f)

def load_json_opt(p):
    return load_json(p) if os.path.exists(p) else None

def b64_file(p):
    with open(p, 'rb') as f: return base64.b64encode(f.read()).decode()

def mime(p):
    return 'image/png' if p.lower().endswith('.png') else 'image/jpeg'

def data_uri(p):
    return f'data:{mime(p)};base64,' + b64_file(p)

def fmt_pop(n):
    if n >= 1_000_000: return f"{n/1_000_000:.1f}M".replace('.0M','M')
    if n >= 1_000: return f"{round(n/1000)}k"
    return str(n)

def city_slug(name):
    return name.lower().replace(' ', '-')

# manual label tweaks: slug -> {province: (dx, dy, anchor, leader)}
LABEL_TWEAKS = {
 'afghanistan': {
  'Kapisa': (26,-14,'start',True), 'Panjshir': (22,-20,'start',True),
  'Laghman': (30,4,'start',True), 'Kabul': (16,16,'start',True),
  'Logar': (6,20,'start',True), 'Parwan': (-8,-12,'middle',False),
  'Wardak': (-16,4,'middle',False), 'Kunar': (12,-6,'start',False),
  'Nuristan': (8,-8,'middle',False), 'Nangarhar': (10,16,'middle',False),
  'Khost': (14,10,'start',False), 'Paktya': (-18,14,'middle',False),
  'Takhar': (0,4,'middle',False), 'Kunduz': (0,-8,'middle',False),
  'Hirat': (0,6,'middle',False), 'Balkh': (-28,20,'middle',False),
  'Kandahar': (-40,30,'middle',False), 'Hilmand': (-6,-16,'middle',False),
  'Badakhshan': (-18,-4,'middle',False), 'Bamyan': (-32,16,'middle',False),
 }
}
CITY_TWEAKS = {  # name -> (dx, dy, anchor)
 'Kabul': (9,-7,'start'), 'Kandahar': (9,4,'start'), 'Herat': (9,-6,'start'),
 'Mazar-i-Sharif': (9,-7,'start'), 'Jalalabad': (9,12,'start'),
 'Kunduz': (9,-7,'start'), 'Lashkar Gah': (-9,4,'end'),
}
SITE_TWEAKS = { # (dx, dy)
 'Minaret of Jam': (-4,-8), 'Buddhas of Bamiyan (Bamiyan Valley)': (-6,-10),
 'Band-e Amir National Park': (-16,4), 'Blue Mosque (Mausoleum of Imam Ali)': (-8,14),
 'Citadel of Herat': (-10,12), 'Gardens of Babur': (12,10),
}
FLAG_CAPTIONS = {  # slug -> list of (main_caption, alt_caption)
 'afghanistan': ('Flag in de facto use since 2021 (Islamic Emirate)', 'Republic flag, 2013\u20132021'),
}
RIVER_LABELS = {  # slug -> [(name, lon, lat, rotation)]
 'afghanistan': [('Amu Darya', 67.6, 37.15, -8), ('Panj', 72.6, 37.0, -12), ('Helmand', 64.9, 31.15, 18), ('Hari Rud', 63.6, 35.55, -18)],
}
NEIGHBOUR_LABELS = {  # slug -> {name: (lon, lat)}
 'afghanistan': {'Iran': (61.6, 30.55), 'Turkmenistan': (63.2, 38.15), 'Uzbekistan': (66.8, 38.5), 'Tajikistan': (70.0, 38.85), 'China': (74.9, 37.9), 'Pakistan': (69.8, 29.9)},
}
VIEWPORTS = {  # slug -> (west, east, north, south)
 'afghanistan': (59.55, 75.95, 39.30, 28.95),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--facts', required=True)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out', required=True)
    ap.add_argument('--date-label', default='16 December 2026')
    ap.add_argument('--sheet-no', default='001')
    args = ap.parse_args()

    facts_doc = load_json(args.facts)
    country = facts_doc['country']; slug = country.lower().replace(' ', '-')
    F = facts_doc['facts']; D = args.data_dir
    def dp(name): return os.path.join(D, name)

    boundary = load_json(dp(f'{slug}_country_boundary.geojson'))
    provinces = load_json(dp(f'{slug}_admin1_provinces.geojson'))
    neighbors = load_json(dp(f'{slug}_admin0_countries_view.geojson'))
    rivers = load_json(dp('rivers_view.geojson'))
    lakes = load_json(dp('lakes_view.geojson'))

    # --- map surface: Sentinel-2 satellite if supplied, else shaded relief
    surface = None; surface_attr = ''
    for cand in (f'{slug}_sentinel2_satellite_z7.jpg', f'{slug}_sentinel2_satellite_z8.jpg'):
        if os.path.exists(dp(cand)) and os.path.exists(dp(cand.replace('.jpg', '_georef.json'))):
            surface = cand; georef = load_json(dp(cand.replace('.jpg', '_georef.json')))
            surface_attr = georef.get('attribution', EOX_ATTR); break
    if surface is None:
        surface = f'{slug}_shaded_relief_hires.png'
        georef = load_json(dp(f'{slug}_shaded_relief_hires_georef.json'))
        surface_attr = 'Natural Earth shaded relief (public domain)'

    gwest, geast, gnorth, gsouth = georef['west'], georef['east'], georef['north'], georef['south']
    west, east, north, south = VIEWPORTS.get(slug, (gwest, geast, gnorth, gsouth))
    MW, MH = 740, 425  # map svg size (compact landscape)
    def X(lon): return (lon - west) / (east - west) * MW
    def Y(lat): return (north - lat) / (north - south) * MH

    def ring_path(ring):
        return 'M' + 'L'.join(f"{X(lon):.1f},{Y(lat):.1f}" for lon, lat in ring) + 'Z'
    def geom_path(geom):
        polys = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']] if geom['type'] == 'Polygon' else []
        return ''.join(ring_path(r) for poly in polys for r in poly)
    def lines_path(geom):
        lines = geom['coordinates'] if geom['type'] == 'MultiLineString' else [geom['coordinates']] if geom['type'] == 'LineString' else []
        return ''.join('M' + 'L'.join(f"{X(lon):.1f},{Y(lat):.1f}" for lon, lat in line) for line in lines)
    def centroid(feat):
        polys = feat['geometry']['coordinates'] if feat['geometry']['type'] == 'MultiPolygon' else [feat['geometry']['coordinates']]
        best = None
        for poly in polys:
            ring = poly[0]; xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
            a = (max(xs)-min(xs)) * (max(ys)-min(ys))
            if best is None or a > best[0]: best = (a, sum(xs)/len(xs), sum(ys)/len(ys))
        return best[1], best[2]

    tweaks = LABEL_TWEAKS.get(slug, {})
    cities = facts_doc['major_cities']['cities']
    city_names = {c['name'] for c in cities}

    # --- photos (optional)
    credits = load_json_opt(dp('photos/CREDITS.json')) or []
    def rel(p):  # path relative to the output HTML (same folder tree)
        return p.replace(os.sep, '/')
    def photo_rec(rec):
        return {'src': rel(dp(f"photos/{rec['file']}")),
                'thumb': rel(dp(f"photos/{rec.get('thumb', rec['file'])}")),
                'caption': rec.get('caption', ''), 'credit': rec.get('credit_line', ''),
                'short_credit': f"Photo: {rec.get('author','')}, {rec.get('license','')}, via Wikimedia Commons",
                'commons': rec.get('commons_page', '')}
    beauty = [photo_rec(r) for r in credits if r.get('group') == 'beauty']
    sign_recs = [photo_rec(r) for r in credits if r.get('group') == 'sign']
    sign = sign_recs[0] if sign_recs else None
    city_photo = {}
    for r in credits:
        g = r.get('group', '')
        if g.startswith('city:') and g[5:] in city_names and g[5:] not in city_photo:
            city_photo[g[5:]] = photo_rec(r)

    # --- per-city click data (optional close-ups)
    city_views = {}
    for c in cities:
        cs = city_slug(c['name'])
        close = dp(f'cities/{cs}_close_z14.jpg'); area = dp(f'cities/{cs}_area_z11.jpg')
        if os.path.exists(close):
            city_views[c['name']] = {
                'close': rel(close), 'area': rel(area) if os.path.exists(area) else rel(close),
                'photo': city_photo.get(c['name']), 'province': c.get('province', '').split(' (')[0],
                'pop': fmt_pop(c['pop_max']), 'capital': c.get('role') == 'Capital'}

    # --- languages (optional)
    lang_doc = load_json_opt(dp(f'{slug}_languages.json'))
    lang_html = ''
    if lang_doc:
        rows = []
        for s in lang_doc.get('samples', []):
            rows.append(
                f'<div class="langrow"><div class="langmeta"><b>{html.escape(s["language"])}</b>'
                f'<span>{html.escape(s.get("script",""))}</span></div>'
                f'<div class="sample" dir="rtl" lang="und">{html.escape(s.get("country_name",""))}</div>'
                f'<div class="welcome"><span dir="rtl" lang="und">{html.escape(s.get("welcome",""))}</span>'
                f'<i> \u201cwelcome\u201d \u00b7 {html.escape(s.get("welcome_transliteration",""))}</i></div></div>')
        lang_html = (f'<section class="card strip-card"><h2>Official languages \u00b7 script samples</h2>'
                     + ''.join(rows) +
                     '<p class="tiny">Country name (same in both) and \u201cwelcome\u201d \u2014 sources in footer.</p></section>')

    # --- SVG map
    svg = []
    svg.append(f'<svg viewBox="0 0 {MW} {MH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Map of {html.escape(country)}">')
    afg_clip = geom_path(boundary['features'][0]['geometry'])
    surf_uri = data_uri(dp(surface))
    rx, ry = X(gwest), Y(gnorth); rw, rh = X(geast)-rx, Y(gsouth)-ry
    svg.append(f'<defs><clipPath id="afgClip"><path d="{afg_clip}"/></clipPath><image id="surfImg" href="{surf_uri}" x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" preserveAspectRatio="none"/></defs>')
    svg.append(f'<rect width="{MW}" height="{MH}" fill="#C8B28A"/>')
    # satellite over the whole view (neighbours too, MapTap-style), a touch muted outside the country
    svg.append('<use href="#surfImg" style="filter:saturate(1.12) contrast(1.04)"/>')
    svg.append('<g clip-path="url(#afgClip)"><use href="#surfImg" style="filter:saturate(1.22) contrast(1.06) brightness(1.03)"/></g>')
    svg.append(f'<rect width="{MW}" height="{MH}" fill="#3A2E1C" opacity="0.14"/>')
    svg.append(f'<g clip-path="url(#afgClip)"><rect width="{MW}" height="{MH}" fill="#fff" opacity="0.05"/></g>')
    # neighbour outlines only (no grey fill)
    for f in neighbors['features']:
        if f['properties'].get('is_target'): continue
        svg.append(f'<path d="{geom_path(f["geometry"])}" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="0.8"/>')
        svg.append(f'<path d="{geom_path(f["geometry"])}" fill="none" stroke="rgba(15,35,55,.45)" stroke-width="0.35"/>')
    # lakes: very dark navy, as in the satellite imagery
    for f in lakes['features']:
        svg.append(f'<path d="{geom_path(f["geometry"])}" fill="#0A2450" stroke="rgba(255,255,255,.5)" stroke-width="0.4"/>')
    # rivers in the one bold accent, with a light halo so they read on any terrain
    for f in rivers['features']:
        if f['geometry']['type'] not in ('LineString','MultiLineString'): continue
        wdt = 1.7 if (f['properties'].get('scalerank') or 9) <= 5 else 1.0
        p = lines_path(f['geometry'])
        svg.append(f'<path d="{p}" fill="none" stroke="rgba(255,255,255,.65)" stroke-width="{wdt+1.3:.1f}" stroke-linecap="round"/>')
        svg.append(f'<path d="{p}" fill="none" stroke="{ACCENT}" stroke-width="{wdt}" opacity="0.95" stroke-linecap="round"/>')
    # provinces: bright thin lines, no fill, so the surface never turns grey
    for f in provinces['features']:
        p = geom_path(f['geometry'])
        svg.append(f'<path d="{p}" fill="rgba(255,255,255,0.02)" stroke="rgba(10,25,40,.50)" stroke-width="1.5"/>')
        svg.append(f'<path d="{p}" fill="none" stroke="rgba(255,255,255,.78)" stroke-width="0.65"/>')
    svg.append(f'<path d="{afg_clip}" fill="none" stroke="rgba(255,255,255,.85)" stroke-width="3.6"/>')
    svg.append(f'<path d="{afg_clip}" fill="none" stroke="#0B2239" stroke-width="1.9"/>')
    for name, lon, lat, rot in RIVER_LABELS.get(slug, []):
        svg.append(f'<text x="{X(lon):.0f}" y="{Y(lat):.0f}" transform="rotate({rot} {X(lon):.0f} {Y(lat):.0f})" class="river">{name}</text>')
    for name, (lon, lat) in NEIGHBOUR_LABELS.get(slug, {}).items():
        svg.append(f'<text x="{X(lon):.0f}" y="{Y(lat):.0f}" class="neighbour">{name.upper()}</text>')
    for f in provinces['features']:
        name = f['properties']['name']; cx, cy = centroid(f); x, y = X(cx), Y(cy)
        dx, dy, anchor, leader = tweaks.get(name, (0, 0, 'middle', False))
        disp = 'Herat' if name == 'Hirat' else name
        if leader:
            svg.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x+dx:.0f}" y2="{y+dy:.0f}" stroke="rgba(255,255,255,.8)" stroke-width="1.4"/><line x1="{x:.0f}" y1="{y:.0f}" x2="{x+dx:.0f}" y2="{y+dy:.0f}" stroke="#0B2239" stroke-width="0.6"/>')
        svg.append(f'<text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" class="province">{html.escape(disp)}</text>')
    hp = F['highest_point']; hx, hy = X(hp['lon']), Y(hp['lat'])
    svg.append(f'<path d="M{hx:.0f},{hy-6:.0f} L{hx+5:.0f},{hy+3:.0f} L{hx-5:.0f},{hy+3:.0f} Z" fill="#0B2239" stroke="#fff" stroke-width="0.9"/>')
    svg.append(f'<text x="{hx-8:.0f}" y="{hy-9:.0f}" text-anchor="end" class="peak">{html.escape(hp["name"])} \u00b7 {hp["elevation_m"]:,} m</text>')
    clickable = ' class="cityhit" data-city="%s" style="cursor:pointer"' if city_views else ''
    for c in cities:
        x, y = X(c['lon']), Y(c['lat']); capital = c['role'] == 'Capital'
        dx, dy, anchor = CITY_TWEAKS.get(c['name'], (8, -6, 'start'))
        attr = clickable % html.escape(c['name'], quote=True) if c['name'] in city_views else ''
        svg.append(f'<g{attr}><title>{html.escape(c["name"])} \u2014 click for an unlabeled satellite close-up</title>')
        if capital:
            svg.append(f'<path d="M{x:.0f},{y-7:.0f} L{x+2:.0f},{y-2:.0f} L{x+7:.0f},{y:.0f} L{x+2:.0f},{y+2:.0f} L{x:.0f},{y+7:.0f} L{x-2:.0f},{y+2:.0f} L{x-7:.0f},{y:.0f} L{x-2:.0f},{y-2:.0f} Z" fill="{ACCENT}" stroke="#fff" stroke-width="1.1"/>')
            svg.append(f'<text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" class="city capital">{html.escape(c["name"])}</text>')
        else:
            svg.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="3.6" fill="{ACCENT}" stroke="#fff" stroke-width="1.3"/>')
            svg.append(f'<text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" class="city">{html.escape(c["name"])}</text>')
        svg.append('</g>')
    for i, s in enumerate(facts_doc['important_sites']['sites'], 1):
        x, y = X(s['lon']), Y(s['lat'])
        svg.append(f'<g><rect x="{x-6:.0f}" y="{y-6:.0f}" width="12" height="12" transform="rotate(45 {x:.0f} {y:.0f})" fill="{ACCENT}" stroke="#fff" stroke-width="1.1"/><text x="{x:.0f}" y="{y+3.5:.0f}" text-anchor="middle" class="sitenum">{i}</text></g>')
    km_deg = 100 / (111.32 * math.cos(math.radians(34.5)))
    sx = X(west + km_deg) - X(west); bx, by = 18, MH - 20
    svg.append(f'<g class="scaleg"><rect x="{bx-6}" y="{by-16}" width="{sx+12:.0f}" height="26" fill="rgba(255,252,240,.88)" stroke="rgba(11,34,57,.35)"/><rect x="{bx}" y="{by}" width="{sx/2:.0f}" height="5" fill="#0B2239"/><rect x="{bx+sx/2:.0f}" y="{by}" width="{sx/2:.0f}" height="5" fill="#fff" stroke="#0B2239" stroke-width="0.7"/><text x="{bx}" y="{by-5}">0</text><text x="{bx+sx/2:.0f}" y="{by-5}" text-anchor="middle">50</text><text x="{bx+sx:.0f}" y="{by-5}" text-anchor="middle">100 km</text></g>')
    svg.append(f'<g transform="translate({MW-26},{30})"><circle r="13" fill="rgba(255,252,240,.9)" stroke="#0B2239" stroke-width="0.7"/><path d="M0,-9 L3,3 L0,0 L-3,3 Z" fill="{ACCENT}"/><text y="-17" text-anchor="middle" class="peak">N</text></g>')
    svg.append('</svg>')
    svg_str = ''.join(svg)

    pop = F['population']
    def city_link(c):
        n = html.escape(c['name'])
        star = ' \u2605' if c['role'] == 'Capital' else ''
        if c['name'] in city_views:
            return f'<a class="citylink" data-city="{html.escape(c["name"], quote=True)}" title="Click: unlabeled satellite close-up of {n}">{n}{star}</a>'
        return f'{n}{star}'
    cities_rows = ''.join(
        f'<tr><td>{city_link(c)}</td><td>{html.escape(c["province"].split(" (")[0])}</td><td class="r">~{fmt_pop(c["pop_max"])}</td></tr>' for c in cities)
    exports_rows = ''.join(
        f'<tr><td>{html.escape(e["name"])}</td><td class="r">${html.escape(e["value_usd"])}</td></tr>' for e in facts_doc['main_exports']['items'])
    dests = ' \u00b7 '.join(f'{html.escape(d["name"])} ${html.escape(d["value_usd"])}' for d in facts_doc['main_exports']['top_destinations'])
    def short_blurb(b):
        first = b.split(';')[0].split('. ')[0].rstrip('.') + '.'
        if len(first) > 88:
            first = first[:88].rsplit(' ', 1)[0].rstrip(',') + '\u2026'
        return first
    site_items = ''.join(
        f'<li><b>{i}. {html.escape(s["name"])}</b> <span class="kind">{html.escape(s["kind"].split(" (")[0])} \u2014 {html.escape(s["province"])}</span> \u00b7 {html.escape(short_blurb(s["blurb"]))}</li>'
        for i, s in enumerate(facts_doc['important_sites']['sites'], 1))

    # flags: first file in facts flag.files is the main (current) flag, the rest smaller
    flag_html = ''
    flag_files = list(facts_doc.get('flag', {}).get('files', {}).values())
    caps = FLAG_CAPTIONS.get(slug, ('Current flag', 'Earlier flag'))
    figs = []
    for idx, fe in enumerate(flag_files[:2]):
        png = fe['file'].rsplit('.', 1)[0] + '.png'
        if not os.path.exists(dp(png)): continue
        cls = 'main' if idx == 0 else 'alt'
        cap = caps[0] if idx == 0 else caps[1]
        figs.append(f'<figure><img class="{cls}" src="{data_uri(dp(png))}" alt="{html.escape(cap)}"><figcaption class="{cls}">{html.escape(cap)}</figcaption></figure>')
    flag_html = ''.join(figs)

    # street sign + beauty strip (printed sheet, compact)
    sign_html = ''
    if sign:
        sign_html = (f'<section class="card strip-card signcard"><h2>What a road sign looks like</h2>'
                     f'<a class="photo-link" data-photo="sign"><img src="{sign["thumb"]}" alt="{html.escape(sign["caption"])}"></a>'
                     f'<p class="cap">{html.escape(sign["caption"])}</p><p class="tiny">{html.escape(sign["short_credit"])}</p></section>')
    beauty_sheet = beauty[:4]
    beauty_html = ''
    if beauty_sheet:
        thumbs = ''.join(
            f'<figure><a class="photo-link" data-photo="beauty-{i}"><img src="{b["thumb"]}" alt="{html.escape(b["caption"])}"></a>'
            f'<figcaption>{html.escape(b["caption"].split(":")[0])}<span>{html.escape(b["short_credit"])}</span></figcaption></figure>'
            for i, b in enumerate(beauty_sheet))
        beauty_html = f'<section class="card strip-card beauty"><h2>Beautiful places \u00b7 click to enlarge (HTML)</h2><div class="thumbs">{thumbs}</div></section>'

    # screen-only gallery: every beauty photo, full captions and credits
    gallery_html = ''
    if beauty:
        cards = ''.join(
            f'<figure class="gcard"><a class="photo-link" data-photo="beauty-{i}"><img src="{b["thumb"]}" alt="{html.escape(b["caption"])}"></a>'
            f'<figcaption><b>{html.escape(b["caption"])}</b><span>{html.escape(b["short_credit"])}</span></figcaption></figure>'
            for i, b in enumerate(beauty))
        gallery_html = (f'<section class="extras"><h2>Beautiful {html.escape(country)} \u2014 click any photo to enlarge</h2>'
                        f'<p class="extras-note">Free-licensed photos from Wikimedia Commons. Clicking a city on the map above also opens its unlabeled satellite close-up, and for Kabul, Kandahar, Herat and Mazar-i-Sharif a city photo too.</p>'
                        f'<div class="gallery">{cards}</div></section>')

    # data for the interactive views
    photo_js = {}
    for i, b in enumerate(beauty): photo_js[f'beauty-{i}'] = b
    if sign: photo_js['sign'] = sign
    city_js = {name: v for name, v in city_views.items()}

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{country} \u2014 Country of the Day #{args.sheet_no}</title>
<style>
@page {{ size: 11in 8.5in; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: "Segoe UI", Tahoma, Calibri, Arial, sans-serif; background:#3A3428; color:#142530; }}
.sheet {{ width:11in; height:8.5in; overflow:hidden; margin:0 auto; background:#F8F4E7; padding:.22in .30in .16in; display:flex; flex-direction:column; }}
header {{ display:flex; justify-content:space-between; align-items:flex-start; border-bottom:2.5px solid #0B2239; padding-bottom:7px; }}
.kicker {{ font-size:8.5px; letter-spacing:.22em; text-transform:uppercase; color:#8A6D2F; font-weight:700; }}
h1 {{ font-family: Georgia, "Times New Roman", serif; font-size:34px; letter-spacing:.06em; line-height:1; color:#0B2239; }}
.sub {{ font-size:10px; color:#4A5B62; margin-top:4px; }}
.flags {{ display:flex; gap:10px; align-items:flex-start; text-align:center; }}
.flags img.main {{ width:88px; border:1px solid #B9AC8E; box-shadow:0 1px 3px rgba(0,0,0,.25); }}
.flags img.alt {{ width:54px; border:1px solid #B9AC8E; }}
.flags figcaption {{ font-size:6.8px; color:#5F6E74; max-width:112px; margin-top:3px; line-height:1.25; }}
.flags figcaption.alt {{ max-width:56px; }}
main {{ display:flex; gap:12px; margin-top:8px; }}
.mapwrap {{ flex:0 0 740px; position:relative; }}
.mapwrap svg {{ width:740px; height:425px; display:block; border:1px solid #0B2239; }}
.mapnote {{ font-size:7px; color:#5F6E74; margin-top:3px; line-height:1.3; }}
aside {{ flex:1; display:flex; flex-direction:column; gap:5px; min-width:0; }}
.card {{ background:#FFFCF0; border:1px solid #D8CCAA; border-top:3px solid #17616B; padding:4px 7px 5px; }}
.card.orange {{ border-top-color:#C77B29; }} .card.red {{ border-top-color:#B3382E; }}
h2 {{ font-size:8.5px; letter-spacing:.15em; text-transform:uppercase; color:#17616B; margin-bottom:4px; }}
.card.orange h2 {{ color:#9A5E15; }} .card.red h2 {{ color:#B3382E; }}
.glance {{ display:grid; grid-template-columns:1fr 1fr; gap:3px 10px; font-size:9.5px; }}
.glance b {{ color:#0B2239; }} .glance span {{ color:#5A6B72; font-size:7.5px; display:block; letter-spacing:.05em; text-transform:uppercase; }}
table {{ width:100%; border-collapse:collapse; font-size:9px; }}
td {{ padding:0.9px 0; border-bottom:1px dotted #D8CCAA; }} td.r {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
p.small, .dests {{ font-size:8.3px; color:#3D4F57; line-height:1.35; }}
ol.sites {{ font-size:7.0px; line-height:1.15; list-style:none; }} ol.sites li {{ margin-bottom:1.4px; }}
.kind {{ color:#66767E; }}
.citylink {{ color:#0047B8; font-weight:700; text-decoration:underline dotted; text-underline-offset:2px; cursor:pointer; }}
.strip {{ display:flex; gap:10px; margin-top:7px; height:110px; }} .strip .card {{ overflow:hidden; }}
.strip-card {{ flex:1; min-width:0; }}
.langrow {{ display:flex; align-items:baseline; gap:8px; padding:2.5px 0; border-bottom:1px dotted #D8CCAA; }}
.langmeta {{ flex:0 0 108px; }} .langmeta b {{ font-size:9px; color:#0B2239; }} .langmeta span {{ display:block; font-size:6.8px; color:#66767E; line-height:1.2; }}
.sample {{ font-family:"Segoe UI", Tahoma, Arial, sans-serif; font-size:19px; line-height:1.15; color:#0B2239; }}
.welcome {{ font-size:9px; color:#3D4F57; }} .welcome span {{ font-family:"Segoe UI", Tahoma, Arial, sans-serif; font-size:13px; color:#0B2239; }} .welcome i {{ font-size:7.5px; }}
.signcard {{ flex:0 0 218px !important; }} .signcard img {{ width:100%; height:40px; object-fit:cover; display:block; border:1px solid #B9AC8E; }}
.cap {{ font-size:7.3px; line-height:1.25; color:#3D4F57; margin-top:3px; }}
.tiny {{ font-size:6.5px; color:#7A8790; line-height:1.25; margin-top:2px; }}
.beauty .thumbs {{ display:flex; gap:7px; }} .beauty figure {{ flex:1; min-width:0; }}
.beauty img {{ width:100%; height:40px; object-fit:cover; display:block; border:1px solid #B9AC8E; }}
.beauty figcaption {{ font-size:6.8px; font-weight:700; color:#0B2239; line-height:1.2; margin-top:2px; }}
.beauty figcaption span {{ display:block; font-weight:400; font-size:6.2px; color:#7A8790; }}
.photo-link {{ cursor:zoom-in; display:block; }}
.legend {{ display:flex; gap:12px; flex-wrap:wrap; font-size:8px; color:#3D4F57; margin-top:6px; }}
footer {{ border-top:1px solid #D8CCAA; margin-top:5px; padding-top:5px; font-size:6.7px; color:#66767E; line-height:1.45; display:flex; justify-content:space-between; gap:24px; }}
.province {{ font-size:7.6px; fill:#0E2436; font-weight:700; letter-spacing:.02em; paint-order:stroke; stroke:rgba(255,252,240,.92); stroke-width:3px; }}
.city {{ font-size:9.5px; fill:#081C30; font-weight:800; paint-order:stroke; stroke:rgba(255,252,240,.95); stroke-width:3.2px; }}
.city.capital {{ font-size:12.5px; }}
.river {{ font-size:7.5px; fill:#004E9E; font-weight:700; font-style:italic; paint-order:stroke; stroke:rgba(255,252,240,.92); stroke-width:2.6px; }}
.neighbour {{ font-size:9px; fill:#FFFFFF; font-weight:800; letter-spacing:.14em; text-anchor:middle; paint-order:stroke; stroke:rgba(10,25,40,.75); stroke-width:3.4px; }}
.peak {{ font-size:8px; fill:#081C30; font-weight:800; paint-order:stroke; stroke:rgba(255,252,240,.95); stroke-width:2.8px; }}
.sitenum {{ font-size:8px; fill:#fff; font-weight:800; }}
.scaleg text {{ font-size:7px; fill:#0B2239; font-weight:700; }}
.extras {{ width:11in; margin:14px auto 30px; background:#F8F4E7; padding:18px 24px 22px; }}
.extras h2 {{ font-size:15px; letter-spacing:.08em; color:#0B2239; }}
.extras-note {{ font-size:11px; color:#4A5B62; line-height:1.5; margin:6px 0 12px; max-width:900px; }}
.gallery {{ display:grid; grid-template-columns:repeat(3,1fr); gap:14px; }}
.gcard img {{ width:100%; height:190px; object-fit:cover; display:block; }}
.gcard figcaption {{ font-size:10px; line-height:1.4; color:#3D4F57; margin-top:5px; }}
.gcard figcaption span {{ display:block; font-size:8.5px; color:#7A8790; margin-top:2px; }}
.modal {{ position:fixed; inset:0; background:#0A1826; display:none; z-index:50; padding:18px; }}
.modal.open {{ display:flex; flex-direction:column; }}
.modal-head {{ display:flex; justify-content:space-between; align-items:center; color:#fff; max-width:1180px; width:100%; margin:0 auto 10px; }}
.modal-head h3 {{ font-family:Georgia,serif; font-size:24px; letter-spacing:.04em; }}
.modal-head p {{ font-size:11px; color:#C7D6E2; margin-top:2px; }}
button {{ font:inherit; font-size:11px; font-weight:700; padding:6px 12px; border-radius:999px; border:1px solid #fff; background:transparent; color:#fff; cursor:pointer; }}
button.on {{ background:{ACCENT}; border-color:{ACCENT}; }}
.modal-body {{ display:flex; gap:14px; max-width:1180px; width:100%; margin:0 auto; flex:1; min-height:0; }}
.zoomview {{ flex:1; overflow:hidden; background:#000; position:relative; cursor:grab; min-height:300px; }}
.zoomview:active {{ cursor:grabbing; }}
.zoomview img {{ position:absolute; left:50%; top:50%; max-width:none; user-select:none; -webkit-user-drag:none; }}
.zoombar {{ display:flex; gap:6px; margin-top:8px; align-items:center; color:#C7D6E2; font-size:11px; }}
.cityphoto {{ flex:0 0 330px; color:#E8EEF2; }} .cityphoto img {{ width:100%; max-height:52vh; object-fit:cover; display:block; }}
.cityphoto p {{ font-size:11px; line-height:1.45; margin-top:6px; }} .cityphoto .tiny {{ color:#9FB2BF; font-size:9px; }}
.lightbox-img {{ max-width:1180px; width:100%; margin:0 auto; flex:1; min-height:0; object-fit:contain; background:#000; }}
.lb-cap {{ max-width:1180px; width:100%; margin:8px auto 0; color:#E8EEF2; font-size:12px; line-height:1.5; }}
.lb-cap .tiny {{ color:#9FB2BF; }}
@media print {{ body {{ background:#fff; }} .sheet {{ margin:0; }} .extras, .modal {{ display:none !important; }} .citylink {{ color:#081C30; text-decoration:none; }} }}
</style></head><body><div class="sheet">
<header><div><div class="kicker">Country of the Day \u00b7 Sheet #{args.sheet_no} \u00b7 {html.escape(args.date_label)}</div>
<h1>{country.upper()}</h1><div class="sub">{html.escape(F['region']['value'])} \u00b7 First alphabetically among UN member states \u00b7 Capital \u2605 Kabul</div></div>
<div class="flags">{flag_html}</div></header>
<main><div class="mapwrap">{svg_str}<div class="mapnote">Satellite surface (Sentinel-2, EOX) \u2014 natural colour like MapTap: tan deserts, green valleys, snow on high peaks, dark-navy lakes. Provinces are thin white lines so the ground stays visible. Bold cobalt = cities, rivers and numbered sites. In the HTML, click a city for its unlabeled close-up.</div></div>
<aside>
<section class="card"><h2>At a glance</h2><div class="glance">
<div><span>Capital</span><b>{html.escape(F['capital']['value'])}</b></div>
<div><span>Population (2025)</span><b>{pop['value']:,}</b></div>
<div><span>Area</span><b>{F['area_km2']['label']}</b></div>
<div><span>Languages</span><b>{', '.join(F['official_languages']['value'])}</b></div>
<div><span>Provinces</span><b>{F['provinces']['label']}</b></div>
<div><span>Highest point</span><b>{html.escape(hp['name'])} \u00b7 {hp['elevation_m']:,} m</b></div></div></section>
<section class="card orange"><h2>Main exports \u00b7 2024 (OEC)</h2><table>{exports_rows}</table><p class="dests" style="margin-top:4px"><b>Top buyers:</b> {dests}</p></section>
<section class="card"><h2>Major cities</h2><table>{cities_rows}</table><p class="small">\u2605 capital. Populations are Natural Earth estimates (~, mixed years). <span class="screen-hint">Blue dotted names are clickable in HTML.</span></p></section>
<section class="card red"><h2>Important sites</h2><ol class="sites">{site_items}</ol></section>
</aside></main>
<div class="strip">{lang_html}{sign_html}{beauty_html}</div>
<div class="legend"><span><b style="color:{ACCENT}">\u2605</b> National capital</span><span><b style="color:{ACCENT}">\u25cf</b> Provincial capital / major city</span><span><b style="color:{ACCENT}">\u25c6</b> Numbered site</span><span>\u25b2 Highest point</span><span>\u2014 Province boundary (thin white)</span><span style="color:#004E9E"><b>\u301c</b> River (cobalt)</span></div>
<footer><div>Sources: Natural Earth 1:10m (boundaries, provinces, cities, rivers \u2014 public domain); World Bank 2025 (population) &amp; 2024 (area); OEC 2024 (exports); Wikipedia (capital, languages, highest point, site details). Flags &amp; photos: Wikimedia Commons (credit by each photo). Map surface &amp; city close-ups: {html.escape(surface_attr)}. Language samples: Pashto/Persian Wikipedia (country name), Wiktionary (welcome). City populations are approximate Natural Earth estimates.</div><div style="white-space:nowrap;text-align:right">Sheet #{args.sheet_no} \u00b7 {html.escape(args.date_label)}<br>Projection: equirectangular (lon/lat)</div></footer>
</div>
{gallery_html}
<div class="modal" id="cityModal" role="dialog" aria-label="City satellite close-up"><div class="modal-head"><div><h3 id="cmTitle"></h3><p id="cmSub"></p></div><button id="cmClose">\u2715 Close</button></div><div class="modal-body"><div style="flex:1;display:flex;flex-direction:column;min-width:0"><div class="zoomview" id="zoomview"><img id="cmImg" alt="Unlabeled satellite close-up"></div><div class="zoombar"><button data-view="close" class="on" id="btnCloseView">Close-up \u00b7 ~10 km</button><button data-view="area" id="btnAreaView">Wider area \u00b7 ~30 km</button><button id="zoomOut">\u2212</button><button id="zoomIn">+</button><button id="zoomReset">Reset</button><span>Drag to pan \u00b7 scroll to zoom \u00b7 no borders, no labels \u2014 practice recognising it. Satellite: EOX Sentinel-2, CC BY 4.0.</span></div></div><div class="cityphoto" id="cmPhoto"></div></div></div>
<div class="modal" id="photoModal" role="dialog" aria-label="Photo viewer"><div class="modal-head"><div><h3 id="pmTitle">Photo</h3><p>Click \u2715 or press Esc to return to the sheet</p></div><button id="pmClose">\u2715 Close</button></div><img class="lightbox-img" id="pmImg" alt="Enlarged photo"><div class="lb-cap" id="pmCap"></div></div>
<script>
const CITIES = {json.dumps(city_js)};
const PHOTOS = {json.dumps(photo_js)};
const modal = document.getElementById('cityModal'), pm = document.getElementById('photoModal');
const img = document.getElementById('cmImg'), zv = document.getElementById('zoomview');
let cur = null, view = 'close', scale = 1, tx = 0, ty = 0, drag = null;
function apply() {{ img.style.transform = `translate(calc(-50% + ${{tx}}px), calc(-50% + ${{ty}}px)) scale(${{scale}})`; }}
function fit() {{ const r = zv.getBoundingClientRect(); const iw = img.naturalWidth || 1200, ih = img.naturalHeight || 800; scale = Math.max(r.width/iw, r.height/ih); tx = 0; ty = 0; apply(); }}
function setView(v) {{ view = v; document.getElementById('btnCloseView').classList.toggle('on', v==='close'); document.getElementById('btnAreaView').classList.toggle('on', v==='area'); img.src = cur[v]; img.onload = fit; if (img.complete && img.naturalWidth) fit(); }}
function openCity(name) {{ cur = CITIES[name]; if (!cur) return; document.getElementById('cmTitle').textContent = name; document.getElementById('cmSub').textContent = (cur.capital ? 'Capital \u00b7 ' : '') + cur.province + ' province \u00b7 pop. ~' + cur.pop + ' (Natural Earth estimate)'; const ph = document.getElementById('cmPhoto'); if (cur.photo) {{ ph.innerHTML = '<img src="' + cur.photo.src + '" alt=""><p><b>' + cur.photo.caption + '</b></p><p class="tiny">' + cur.photo.short_credit + '</p>'; ph.style.display='block'; }} else {{ ph.innerHTML=''; ph.style.display='none'; }} modal.classList.add('open'); setView('close'); }}
function openPhoto(key) {{ const p = PHOTOS[key]; if (!p) return; document.getElementById('pmImg').src = p.src; document.getElementById('pmTitle').textContent = p.caption.split(':')[0]; document.getElementById('pmCap').innerHTML = '<b></b><span class="tiny"></span>'; document.getElementById('pmCap').firstChild.textContent = p.caption + ' '; document.getElementById('pmCap').lastChild.textContent = p.short_credit; pm.classList.add('open'); }}
document.querySelectorAll('[data-city]').forEach(el => el.addEventListener('click', () => openCity(el.getAttribute('data-city'))));
document.querySelectorAll('[data-photo]').forEach(el => el.addEventListener('click', () => openPhoto(el.getAttribute('data-photo'))));
document.getElementById('btnCloseView').onclick = () => setView('close');
document.getElementById('btnAreaView').onclick = () => setView('area');
document.getElementById('zoomIn').onclick = () => {{ scale *= 1.3; apply(); }};
document.getElementById('zoomOut').onclick = () => {{ scale /= 1.3; apply(); }};
document.getElementById('zoomReset').onclick = fit;
document.getElementById('cmClose').onclick = () => modal.classList.remove('open');
document.getElementById('pmClose').onclick = () => pm.classList.remove('open');
zv.addEventListener('pointerdown', e => {{ drag = [e.clientX - tx, e.clientY - ty]; zv.setPointerCapture(e.pointerId); }});
zv.addEventListener('pointermove', e => {{ if (drag) {{ tx = e.clientX - drag[0]; ty = e.clientY - drag[1]; apply(); }} }});
zv.addEventListener('pointerup', () => drag = null);
zv.addEventListener('wheel', e => {{ e.preventDefault(); scale *= (e.deltaY < 0 ? 1.12 : 0.89); apply(); }}, {{passive:false}});
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') {{ modal.classList.remove('open'); pm.classList.remove('open'); }} }});
window.addEventListener('resize', () => {{ if (modal.classList.contains('open')) fit(); }});
if (location.hash.startsWith('#city=')) openCity(decodeURIComponent(location.hash.slice(6)));
if (location.hash.startsWith('#photo=')) openPhoto(location.hash.slice(7));
</script>
</body></html>"""
    with open(args.out, 'w', encoding='utf-8') as f: f.write(doc)
    print(f"Wrote {args.out} ({len(doc):,} bytes)")

if __name__ == '__main__':
    main()

