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
  rivers_supplement.geojson      important rivers missing from the 1:10m
                                  set; merged into the river layer and
                                  labelled on their own lines like the rest
  <slug>_languages.json          official-language script samples
  <slug>_site_photos.json        one photo per important site (order matches
                                  facts important_sites; photo.file/thumb,
                                  caption, credit_line, author, license,
                                  commons_page)
  cities/<city>_wide_160km.jpg + .json  unlabeled satellite, ~160 km wide,
                                  1200x1200, city exactly at image centre
                                  (city_fraction_x/y in the .json); opens first
  cities/<city>_mid_50km.jpg + .json    same, ~50 km wide
  cities/<city>_close_z14.jpg    unlabeled satellite close-up (~10 km)
  cities/<city>_area_z11.jpg     unlabeled satellite area view (~30 km)
  photos/CREDITS.json            credited photos: groups 'beauty',
                                  'sign' and 'city:<City Name>'
See README.md.
"""
import argparse, base64, html, json, math, os, sys

EOX_ATTR = "EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2025)"
ACCENT = "#0066CC"  # UI accent (also the river blue)
# Deliberately unrelated colours so the four kinds read apart at a glance:
RIVER_BLUE = "#0066CC"    # rivers only: blue lines + blue italic labels (water)
CITY_INK = "#0B2239"      # cities only: near-black navy dots/star + bold labels
SITE_ORANGE = "#E4572E"   # numbered sites only: orange diamonds, white numbers
PROVINCE_BROWN = "#8A5A24"  # provinces only: warm brown dashed borders + labels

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
  'Laghman': (30,4,'start',True), 'Kabul': (30,30,'start',True),
  'Logar': (6,20,'start',True), 'Parwan': (-8,-12,'middle',False),
  'Wardak': (-16,4,'middle',False), 'Kunar': (12,-6,'start',False),
  'Nuristan': (8,-8,'middle',False), 'Nangarhar': (10,16,'middle',False),
  'Khost': (14,10,'start',False), 'Paktya': (-18,14,'middle',False),
  'Takhar': (0,4,'middle',False), 'Kunduz': (-42,22,'middle',False),
  'Hirat': (-24,24,'middle',False), 'Balkh': (-28,20,'middle',False),
  'Kandahar': (-52,38,'middle',False), 'Hilmand': (-6,-16,'middle',False),
  'Badakhshan': (-18,-4,'middle',False), 'Bamyan': (-32,16,'middle',False),
  'Baghlan': (-36,28,'middle',False),
 }
}
CITY_TWEAKS = {  # name -> (dx, dy, anchor)
 'Kabul': (9,-7,'start'), 'Kandahar': (9,4,'start'), 'Herat': (9,-6,'start'),
 'Mazar-i-Sharif': (9,-7,'start'), 'Jalalabad': (10,-9,'start'),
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
# River labels are placed automatically on the river geometry (see
# river_label() below): the label point and angle come from the line
# itself, so a label cannot drift off its river and it moves with the
# line when the HTML map is zoomed/panned. Only display names and an
# optional position along the river (fraction of arc length, 0=head,
# 1=mouth) are listed here. Rivers whose line never enters the country
# are not labelled.
RIVER_DISPLAY = {  # river feature name -> printed name
 'Harirud': 'Hari Rud', 'Kabul': 'Kabul River',
 'Arghandab': 'Arghandab', 'Kunduz': 'Kunduz River',
}
RIVER_LABEL_FRAC = {  # slug -> {feature name: fraction along the river}
 'afghanistan': {'Amu Darya': 0.30, 'Panj': 0.70, 'Helmand': 0.45,
                 'Harirud': 0.30, 'Kabul': 0.88, 'Arghandab': 0.78,
                 'Kunduz': 0.45},
}
# Rivers too short / minor to label at country scale.
RIVER_NO_LABEL = {'Pamir'}
# optional MapTap quiz embed per country (screen only, below the sheet): slug -> (heading, drill code)
MAPTAP_DRILLS = {
 'afghanistan': ('Map quiz \u00b7 Afghanistan Major Cities', 'CGPVGS82'),
}
NEIGHBOUR_LABELS = {  # slug -> {name: (lon, lat)}
 'afghanistan': {'Iran': (61.6, 30.55), 'Turkmenistan': (63.2, 38.15), 'Uzbekistan': (66.8, 38.5), 'Tajikistan': (70.0, 38.85), 'China': (74.9, 37.9), 'Pakistan': (69.8, 29.9)},
}
VIEWPORTS = {  # slug -> (west, east, north, south)
 'afghanistan': (59.55, 75.95, 39.30, 28.95),
}

MW, MH = 740, 425


def fit_viewport(polygons):
    points = [point for poly in polygons for point in poly[0]]
    xs, ys = zip(*points)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    # Equal horizontal and vertical ground scale at the central parallel.
    ratio = MW / MH / math.cos(math.radians(cy))
    height = 1.14 * max(max(ys) - min(ys), (max(xs) - min(xs)) / ratio)
    width = height * ratio
    return cx - width/2, cx + width/2, cy + height/2, cy - height/2


def scale_distance(span_km):
    target = span_km * 90 / MW
    unit = 10 ** math.floor(math.log10(target))
    return min((n * unit for n in (1, 2, 2.5, 5, 10)),
               key=lambda km: abs(math.log(km / target)))


# Keep the original edition's editorial choices separate from new sheets.
SHEET_DEFAULTS = {
    'afghanistan': {
        'subtitle': 'First alphabetically among UN member states',
        'admin_plural': 'Provinces', 'admin_singular': 'Province',
        'admin_display': {'Hirat': 'Herat', 'Hilmand': 'Helmand'},
        'city_tweaks': CITY_TWEAKS, 'site_tweaks': SITE_TWEAKS,
        'river_display': RIVER_DISPLAY, 'river_no_label': RIVER_NO_LABEL,
        'scale_lat': 34.5, 'scale_km': 100,
        'language_dir': 'rtl',
        'language_note': 'Country name (same in both) and “welcome” — sources in footer.',
        'map_note': "Satellite surface (Sentinel-2, EOX) \u2014 natural colour like MapTap: tan deserts, green valleys, snow on high peaks, dark-navy lakes. Afghanistan\u2019s border is the bright white line with a dark halo and yellow centre; land outside is dimmed. Provinces are dashed warm-brown lines with small brown capital names. Cities are dark dots (star for Kabul) with bold dark names, rivers are blue with blue italic names on the lines, and numbered sites are orange diamonds. Untick Satellite terrain (top-left of the map, HTML only) for a flat clean look. In the HTML, zoom/pan this map, click a city for its 160 km satellite view and photo, or click a numbered site for its photo.",
        'sources': "Natural Earth 1:10m (boundaries, provinces, cities, rivers \u2014 public domain); supplementary Kabul, Arghandab and Kunduz river courses in data/rivers_supplement.geojson traced from Wikipedia river geography; World Bank 2025 (population) & 2024 (area); OEC 2024 (exports); Wikipedia (capital, languages, highest point, site details). Flags & photos: Wikimedia Commons (credit by each photo).",
        'language_sources': 'Pashto/Persian Wikipedia (country name), Wiktionary (welcome)',
    }
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--facts', required=True)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out', required=True)
    ap.add_argument('--date-label', default='17 December 2026')
    ap.add_argument('--sheet-no', default='001')
    args = ap.parse_args()

    facts_doc = load_json(args.facts)
    country = facts_doc['country']; slug = facts_doc.get('slug') or country.lower().replace(' ', '-')
    opts = {**SHEET_DEFAULTS.get(slug, {}), **facts_doc.get('sheet', {})}
    # Pixel layout calibrated to this sheet's fitted overview.
    split = opts.get('antigua_detail', slug == 'antigua-and-barbuda')
    if split:
        opts = {
            'site_leaders': True,
            'site_tweaks': {"Nelson's Dockyard": (-10, 25), "Shirley Heights": (19, 12),
                            'Barbuda': (12, 17), 'Redonda': (23, -8)},
            'city_tweaks': {"St. John's": (-12, -10, 'end'), 'Codrington': (-11, 3, 'end'),
                            'English Harbour': (-12, 26, 'end'), 'All Saints': (0, 15, 'middle')},
            'label_tweaks': {name: (dx, dy, 'middle', False) for name, dx, dy in [
                ('Barbuda', 0, -46), ('Redonda', 0, -24), ('Saint George', -18, -12),
                ('Saint Mary', 14, 13), ('Saint Paul', 0, -6), ('Saint Peter', 14, -6),
                ('Saint John', -8, 4), ('Saint Philip', -13, 20)]},
            **opts,
        }
    def setting(key, table):
        return opts.get(key, table.get(slug, {}))
    F = facts_doc['facts']; D = args.data_dir
    def dp(name): return os.path.join(D, name)

    boundary = load_json(dp(f'{slug}_country_boundary.geojson'))
    provinces = load_json_opt(dp(f'{slug}_admin1_provinces.geojson')) or {'features': []}
    neighbors = load_json(dp(f'{slug}_admin0_countries_view.geojson'))
    rivers = load_json_opt(dp('rivers_view.geojson')) or {'features': []}
    _supp = load_json_opt(dp('rivers_supplement.geojson'))
    if _supp:  # important rivers missing from the 1:10m set (e.g. Kabul)
        rivers = {'type': 'FeatureCollection',
                  'features': rivers['features'] + _supp['features']}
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
    polygons = []
    for feature in boundary['features']:
        geom = feature['geometry']
        if geom['type'] not in ('Polygon', 'MultiPolygon'):
            raise ValueError('Expected Polygon or MultiPolygon country boundary')
        polygons.extend(geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']])
    west, east, north, south = setting('viewport', VIEWPORTS) or fit_viewport(polygons)
    if not west < east or not south < north:
        raise ValueError('Expected viewport [west, east, north, south]')
    if gwest > west or geast < east or gnorth < north or gsouth > south:
        print('Warning: surface does not cover viewport', (west, east, north, south))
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

    # --- river labels placed on the geometry itself
    # Reject distant islands cheaply before testing individual segments.
    bounds = []
    for poly in polygons:
        xs, ys = zip(*poly[0])
        bounds.append((min(xs), max(xs), min(ys), max(ys), poly))
    tol = 0.30 if slug == 'afghanistan' else 3 * (north - south) / MH

    def contains(ring, lon, lat):
        inside = False
        xj, yj = ring[-1]
        for xi, yi in ring:
            if ((yi > lat) != (yj > lat)) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                inside = not inside
            xj, yj = xi, yi
        return inside

    def _in_country(lon, lat):
        for left, right, bottom, top, poly in bounds:
            if not (left-tol <= lon <= right+tol and bottom-tol <= lat <= top+tol):
                continue
            ring = poly[0]
            if contains(ring, lon, lat):
                if not any(contains(hole, lon, lat) for hole in poly[1:]):
                    return True
                continue
            # Also accept rivers following the national border.
            for i, (bx, by) in enumerate(ring):
                ax, ay = ring[i-1]
                if (ay < lat-tol and by < lat-tol) or (ay > lat+tol and by > lat+tol):
                    continue
                dx, dy = bx - ax, by - ay
                length_sq = dx * dx + dy * dy
                t = 0 if not length_sq else max(0, min(1, ((lon-ax)*dx + (lat-ay)*dy) / length_sq))
                if math.hypot(lon - (ax + t*dx), lat - (ay + t*dy)) < tol:
                    return True
        return False

    def _river_lines(geom):
        raw = geom['coordinates'] if geom['type'] == 'MultiLineString' else [geom['coordinates']] if geom['type'] == 'LineString' else []
        # join contiguous segments (e.g. the Helmand's three pieces)
        lines = []
        for line in raw:
            if lines and math.hypot(line[0][0]-lines[-1][-1][0], line[0][1]-lines[-1][-1][1]) < 0.05:
                lines[-1] = lines[-1] + line[1:]
            else: lines.append(list(line))
        return lines
    def segment_lengths(line):
        if slug != 'afghanistan':
            line = [(X(x), Y(y)) for x, y in line]
        return [math.hypot(x2-x1, y2-y1) for (x1, y1), (x2, y2) in zip(line, line[1:])]

    def river_label(feat, frac):
        lines = _river_lines(feat['geometry'])
        if not lines: return None
        line = max(lines, key=lambda ln: sum(segment_lengths(ln)))
        segs = segment_lengths(line)
        total = sum(segs)
        if total < (0.8 if slug == 'afghanistan' else opts.get('river_min_label_px', 45)): return None
        def point_at(f):
            want = total * f; acc = 0.0
            for i, s in enumerate(segs, 1):
                if acc + s >= want and s:
                    t = (want - acc) / s
                    return (line[i-1][0] + (line[i][0]-line[i-1][0]) * t,
                            line[i-1][1] + (line[i][1]-line[i-1][1]) * t)
                acc += s
            return line[-1]
        lon, lat = point_at(frac)
        if not _in_country(lon, lat):
            # nudge along the river to the nearest point inside the country
            cand = [(point_at(f / 40.0), f) for f in range(41)]
            inside = [(p, f) for p, f in cand if _in_country(p[0], p[1])]
            if not inside: return None
            (lon, lat), _f = min(inside, key=lambda pf: abs(pf[1] / 40.0 - frac))
            frac = _f / 40.0
        back = point_at(max(0.0, frac - 0.06)); fwd = point_at(min(1.0, frac + 0.06))
        ang = math.degrees(math.atan2(Y(fwd[1]) - Y(back[1]), X(fwd[0]) - X(back[0])))
        while ang > 90: ang -= 180
        while ang < -90: ang += 180
        return X(lon), Y(lat), ang
    river_labels = []
    for f in rivers['features']:
        nm = f['properties'].get('name')
        if not nm or nm in opts.get("river_no_label", []): continue
        got = river_label(f, setting('river_label_frac', RIVER_LABEL_FRAC).get(nm, 0.5))
        if got:
            disp = f['properties'].get('display') or opts.get('river_display', {}).get(nm, nm)
            lx, ly, rot = got
            # keep the whole rotated label inside the map (e.g. Helmand in v5
            # ran off the bottom edge): clamp by its rotated half-extents
            hw = len(disp) * 8.5 * 0.34 + 4; hh = 7.0
            c, s = abs(math.cos(math.radians(rot))), abs(math.sin(math.radians(rot)))
            ex, ey = hw * c + hh * s, hw * s + hh * c
            lx = min(max(lx, ex + 3), MW - ex - 3); ly = min(max(ly, ey + 3), MH - ey - 3)
            river_labels.append((disp, (lx, ly, rot)))

    label_names = opts.get('admin_labels')  # omitted = all, [] = borders only
    tweaks = setting('label_tweaks', LABEL_TWEAKS)
    cities = facts_doc['major_cities']['cities']
    city_names = {c['name'] for c in cities}

    # --- photos (optional)
    credits = load_json_opt(dp('photos/CREDITS.json')) or []
    def rel(p):  # path relative to the output HTML (same folder tree)
        prefix = opts.get('asset_prefix')
        if prefix is None and slug == 'afghanistan' and os.path.basename(os.path.normpath(D)) == 'ref-data':
            prefix = 'data'  # published relative URLs, independent of fixture directory
        if prefix is not None:
            p = os.path.join(prefix, os.path.relpath(p, D))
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

    # --- per-city click data (optional satellite views; wide 160 km opens first)
    city_views = {}
    for c in cities:
        cs = city_slug(c['name'])
        if slug == 'antigua-and-barbuda' and c['name'] == "St. John's":
            cs = 'saint-johns'
        def view_rec(stem):
            p = dp(f'cities/{stem}.jpg'); meta_p = dp(f'cities/{stem}.json')
            if not os.path.exists(p): return None
            meta = load_json_opt(meta_p) or {}
            return {'src': rel(p),
                    'fx': meta.get('city_fraction_x', 0.5), 'fy': meta.get('city_fraction_y', 0.5),
                    'km': meta.get('approx_width_km')}
        wide = view_rec(f'{cs}_wide_160km'); mid = view_rec(f'{cs}_mid_50km')
        close_p = dp(f'cities/{cs}_close_z14.jpg'); area_p = dp(f'cities/{cs}_area_z11.jpg')
        close = {'src': rel(close_p), 'fx': 0.5, 'fy': 0.5, 'km': 10} if os.path.exists(close_p) else None
        area = {'src': rel(area_p), 'fx': 0.5, 'fy': 0.5, 'km': 30} if os.path.exists(area_p) else None
        first = wide or mid or area or close
        if first:
            city_views[c['name']] = {
                'wide': wide, 'mid': mid, 'area': area, 'close': close,
                'default': 'wide' if wide else ('mid' if mid else ('area' if area else 'close')),
                'photo': city_photo.get(c['name']), 'province': c.get('province', '').split(' (')[0],
                'pop': fmt_pop(c['pop_max']), 'capital': c.get('role') == 'Capital',
                'lat': c['lat'], 'lon': c['lon']}

    # --- per-site click data (optional photos; order matches important_sites)
    site_doc = load_json_opt(dp(f'{slug}_site_photos.json')) or {}
    site_js = {}
    for i, s in enumerate(facts_doc['important_sites']['sites'], 1):
        rec = None
        for cand in site_doc.get('sites', []):
            if cand.get('site_no') == i or cand.get('site_name') == s['name']:
                rec = cand.get('photo'); break
        if rec is None and len(site_doc.get('sites', [])) >= i:
            rec = site_doc['sites'][i - 1].get('photo')
        photo = None
        if rec and os.path.exists(dp(f"photos/{rec['file']}")):
            photo = {'src': rel(dp(f"photos/{rec['file']}")),
                     'thumb': rel(dp(f"photos/{rec.get('thumb', rec['file'])}")),
                     'caption': rec.get('caption', s['name']),
                     'credit': rec.get('credit_line', ''),
                     'short_credit': f"Photo: {rec.get('author','')}, {rec.get('license','')}, via Wikimedia Commons",
                     'commons': rec.get('commons_page', '')}
        site_js[str(i)] = {'no': i, 'name': s['name'], 'kind': s['kind'], 'province': s['province'],
                           'blurb': s['blurb'], 'photo': photo}

    # --- languages (optional)
    lang_doc = load_json_opt(dp(f'{slug}_languages.json'))
    lang_html = ''
    sample_fonts = '"Segoe UI", Tahoma, Arial, sans-serif'
    if lang_doc and lang_doc.get('samples'):
        note = lang_doc.get('strip_note', opts.get('language_note', 'Country name and “welcome”.'))
        rows = []
        for s in lang_doc['samples']:
            direction = s.get('dir', opts.get('language_dir', 'auto'))
            if direction not in ('auto', 'ltr', 'rtl'):
                raise ValueError('Invalid language direction')
            tag = html.escape(s.get('lang', 'und'))
            sample_text = s.get('country_name', '') + s.get('welcome', '')
            if any('\u2d30' <= ch <= '\u2d7f' or '\u0530' <= ch <= '\u058f' for ch in sample_text):
                sample_fonts = '"Noto Sans Tifinagh", "Noto Sans Armenian", Ebrima, Sylfaen, "DejaVu Sans", "Segoe UI", Tahoma, Arial, sans-serif'
            roman = s.get('welcome_transliteration')
            suffix = ' · ' + html.escape(roman) if roman else ''
            rows.append(
                f'<div class="langrow"><div class="langmeta"><b>{html.escape(s["language"])}</b>'
                f'<span>{html.escape(s.get("script",""))}</span></div>'
                f'<div class="sample" dir="{direction}" lang="{tag}">{html.escape(s.get("country_name",""))}</div>'
                f'<div class="welcome"><span dir="{direction}" lang="{tag}">{html.escape(s.get("welcome",""))}</span>'
                f'<i> \u201cwelcome\u201d{suffix}</i></div></div>')
        lang_html = (f'<section class="card strip-card"><h2>Official languages \u00b7 script samples</h2>'
                     + ''.join(rows) +
                     f'<p class="tiny">{html.escape(note)}</p></section>')

    # --- SVG map
    svg = []
    svg.append(f'<svg viewBox="0 0 {MW} {MH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Map of {html.escape(country)}">')
    afg_clip = ''.join(geom_path(f['geometry']) for f in boundary['features'])
    surf_uri = data_uri(dp(surface))
    rx, ry = X(gwest), Y(gnorth); rw, rh = X(geast)-rx, Y(gsouth)-ry
    svg.append(f'<defs><clipPath id="afgClip"><path d="{afg_clip}"/></clipPath><image id="surfImg" href="{surf_uri}" x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" preserveAspectRatio="none"/></defs>')
    # satellite terrain (HTML can hide this group via the "Satellite terrain" checkbox; print/PNG keep it)
    if split:
        svg.append('<defs><clipPath id="detailClip"><rect x="360" width="380" height="425"/></clipPath><g id="baseMap">')
    svg.append('<g id="terrainLayer">')
    svg.append(f'<rect width="{MW}" height="{MH}" fill="#C8B28A"/>')
    # satellite over the whole view (neighbours too, MapTap-style), a touch muted outside the country
    svg.append('<use href="#surfImg" style="filter:saturate(1.12) contrast(1.04)"/>')
    svg.append('<g clip-path="url(#afgClip)"><use href="#surfImg" style="filter:saturate(1.22) contrast(1.06) brightness(1.03)"/></g>')
    svg.append(f'<rect width="{MW}" height="{MH}" fill="#3A2E1C" opacity="0.14"/>')
    svg.append(f'<g clip-path="url(#afgClip)"><rect width="{MW}" height="{MH}" fill="#fff" opacity="0.05"/></g>')
    # dim the land outside the country so the border reads at a glance
    svg.append(f'<path d="M0,0H{MW}V{MH}H0Z{afg_clip}" fill="#14100A" fill-rule="evenodd" opacity="0.30"/>')
    svg.append('</g>')
    # flat alternative: pale warm sand inside the country, muted parchment outside; borders/rivers/cities/sites draw on top either way
    svg.append('<g id="flatLayer" style="display:none">')
    svg.append(f'<rect width="{MW}" height="{MH}" fill="#D9CFB0"/>')
    svg.append(f'<path d="{afg_clip}" fill="#F2E3B3"/>')
    svg.append('</g>')
    if split:
        svg.append('</g></defs>')
        base_x, base_y = X, Y
    for detail in ([False, True] if split else [False]):
        if split:
            # Apply the same affine transform to imagery and geographic points.
            # Reproject paths so line widths, type and hit targets stay constant.
            zoom, tx, ty = (3, -855, -798) if detail else (1, -175, 0)
            def X(lon): return zoom * base_x(lon) + tx
            def Y(lat): return zoom * base_y(lat) + ty
            afg_clip = ''.join(geom_path(f['geometry']) for f in boundary['features'])
            svg.append('<g clip-path="url(#detailClip)">' if detail else '<g>')
            svg.append(f'<use href="#baseMap" transform="translate({tx} {ty}) scale({zoom})"/>')
            def visible(x, y):
                return (360 < x < MW and 0 < y < MH) if detail else (y < 200 or x < 150)
            if not detail:
                svg.append('<text x="290" y="267" text-anchor="middle" class="city">ANTIGUA</text>')
        # neighbour outlines only (no grey fill)
        for f in neighbors['features']:
            if f['properties'].get('is_target'): continue
            svg.append(f'<path d="{geom_path(f["geometry"])}" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="0.8"/>')
            svg.append(f'<path d="{geom_path(f["geometry"])}" fill="none" stroke="rgba(15,35,55,.45)" stroke-width="0.35"/>')
        # lakes: very dark navy, as in the satellite imagery
        for f in lakes['features']:
            svg.append(f'<path d="{geom_path(f["geometry"])}" fill="#0A2450" stroke="rgba(255,255,255,.5)" stroke-width="0.4"/>')
        # provinces first (rivers draw over them, so a river never looks broken
        # where a province line crosses it): warm brown DASHED lines, never blue,
        # with a pale halo so they read on any terrain
        for f in provinces['features']:
            p = geom_path(f['geometry'])
            svg.append(f'<path d="{p}" fill="none" stroke="rgba(255,252,240,.60)" stroke-width="2.3" stroke-dasharray="6 3.2"/>')
            svg.append(f'<path d="{p}" fill="none" stroke="{PROVINCE_BROWN}" stroke-width="1.15" stroke-dasharray="6 3.2"/>')
        # rivers: blue only (water), with a light halo so they read on any terrain
        for f in rivers['features']:
            if f['geometry']['type'] not in ('LineString','MultiLineString'): continue
            wdt = 1.7 if (f['properties'].get('scalerank') or 9) <= 5 else 1.0
            p = lines_path(f['geometry'])
            svg.append(f'<path d="{p}" fill="none" stroke="rgba(255,255,255,.65)" stroke-width="{wdt+1.3:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
            svg.append(f'<path d="{p}" fill="none" stroke="{RIVER_BLUE}" stroke-width="{wdt}" opacity="0.95" stroke-linecap="round" stroke-linejoin="round"/>')
        # country border: dark halo, bright white core, thin dark edge inside
        svg.append(f'<path d="{afg_clip}" fill="none" stroke="rgba(8,20,35,.92)" stroke-width="7.2" stroke-linejoin="round"/>')
        svg.append(f'<path d="{afg_clip}" fill="none" stroke="#FFFFFF" stroke-width="4.4" stroke-linejoin="round"/>')
        svg.append(f'<path d="{afg_clip}" fill="none" stroke="#FFD23F" stroke-width="1.6" stroke-linejoin="round"/>')
        for name, (lx, ly, rot) in river_labels:
            svg.append(f'<text x="{lx:.0f}" y="{ly:.0f}" transform="rotate({rot:.0f} {lx:.0f} {ly:.0f})" text-anchor="middle" dominant-baseline="central" class="river">{html.escape(name)}</text>')
        for name, (lon, lat) in setting('neighbour_labels', NEIGHBOUR_LABELS).items():
            svg.append(f'<text x="{X(lon):.0f}" y="{Y(lat):.0f}" class="neighbour">{html.escape(name.upper())}</text>')
        # city label positions, so a same-name province label can be pushed clear
        _city_lbl = {}
        for c in cities:
            _dx, _dy, _a = opts.get('city_tweaks', {}).get(c['name'], (8, -6, 'start'))
            _city_lbl[c['name'].lower()] = (X(c['lon']) + _dx, Y(c['lat']) + _dy)
        for f in provinces['features']:
            name = f['properties']['name']; cx, cy = centroid(f); x, y = X(cx), Y(cy)
            if split and not visible(x, y): continue
            if label_names is not None and name not in label_names:
                continue
            dx, dy, anchor, leader = tweaks.get(name, (0, 0, 'middle', False))
            disp = opts.get('admin_display', {}).get(name, name)
            lx, ly = x + dx, y + dy
            # keep a same-name province label clearly apart from its city label
            _cl = _city_lbl.get(disp.lower())
            if _cl and math.hypot(lx - _cl[0], ly - _cl[1]) < 42:
                vx, vy = lx - _cl[0], ly - _cl[1]
                if math.hypot(vx, vy) < 4: vx, vy = -1.0, 1.0
                n = math.hypot(vx, vy); lx, ly = _cl[0] + vx / n * 46, _cl[1] + vy / n * 46
                if leader: dx, dy = lx - x, ly - y
            if leader:
                svg.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{lx:.0f}" y2="{ly:.0f}" stroke="rgba(255,255,255,.8)" stroke-width="1.4"/><line x1="{x:.0f}" y1="{y:.0f}" x2="{lx:.0f}" y2="{ly:.0f}" stroke="{PROVINCE_BROWN}" stroke-width="0.6"/>')
            svg.append(f'<text x="{lx:.0f}" y="{ly:.0f}" text-anchor="{anchor}" class="province">{html.escape(disp.upper())}</text>')
        hp = F['highest_point']; hx, hy = X(hp['lon']), Y(hp['lat'])
        if not split or detail:
            svg.append(f'<path d="M{hx:.0f},{hy-6:.0f} L{hx+5:.0f},{hy+3:.0f} L{hx-5:.0f},{hy+3:.0f} Z" fill="#0B2239" stroke="#fff" stroke-width="0.9"/>')
            dx, dy, anchor = setting('peak_label_tweak', {}) or (0, 0, 'end')
            svg.append(f'<text x="{hx-(0 if split else 8)+dx:.0f}" y="{hy-(17 if split else 9)+dy:.0f}" text-anchor="{anchor}" class="peak">{html.escape(hp["name"])} \u00b7 {hp["elevation_m"]:,} m</text>')
        # numbered sites BEFORE cities, nudged clear of any city they sit on
        # (in v5 sites 4/5/6 sat within ~1px of Mazar/Herat/Kabul and their
        # diamonds hid the city dots). Generic rule for any country: apply any
        # SITE_TWEAKS offset, then push a diamond to 21px from a city it covers.
        _city_xy = [(X(c['lon']), Y(c['lat'])) for c in cities]
        for i, s in enumerate(facts_doc['important_sites']['sites'], 1):
            x, y = X(s['lon']), Y(s['lat'])
            if split and not visible(x, y): continue
            origin = x, y
            _tdx, _tdy = opts.get('site_tweaks', {}).get(s['name'], (0, 0)); x, y = x + _tdx, y + _tdy
            for _cx, _cy in _city_xy:
                _d = math.hypot(x - _cx, y - _cy)
                if _d < 21:
                    _vx, _vy = (x - _cx, y - _cy) if _d > 3 else (_tdx or 1.0, _tdy or 1.0)
                    _n = math.hypot(_vx, _vy) or 1.0
                    x, y = _cx + _vx / _n * 21, _cy + _vy / _n * 21
            if opts.get('site_leaders') and math.dist(origin, (x, y)) > 10:
                for color, width in [('#fff', 2), (SITE_ORANGE, 1)]:
                    svg.append(f'<line x1="{origin[0]:.1f}" y1="{origin[1]:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="{width}"/>')
            svg.append(f'<g class="sitehit" data-site="{i}" style="cursor:pointer"><title>{i}. {html.escape(s["name"])} \u2014 click for photo and description</title><rect x="{x-6.5:.0f}" y="{y-6.5:.0f}" width="13" height="13" transform="rotate(45 {x:.0f} {y:.0f})" fill="{SITE_ORANGE}" stroke="#fff" stroke-width="1.3"/><text x="{x:.0f}" y="{y+3.5:.0f}" text-anchor="middle" class="sitenum">{i}</text></g>')
        clickable = ' class="cityhit" data-city="%s" style="cursor:pointer"' if city_views else ''
        for c in cities:
            x, y = X(c['lon']), Y(c['lat']); capital = c['role'] == 'Capital'
            if split and not visible(x, y): continue
            dx, dy, anchor = opts.get('city_tweaks', {}).get(c['name'], (8, -6, 'start'))
            attr = clickable % html.escape(c['name'], quote=True) if c['name'] in city_views else ''
            svg.append(f'<g{attr}><title>{html.escape(c["name"])} \u2014 click for satellite views and photo</title>')
            if capital:
                svg.append(f'<path d="M{x:.0f},{y-10:.0f} L{x+3:.0f},{y-3:.0f} L{x+10:.0f},{y:.0f} L{x+3:.0f},{y+3:.0f} L{x:.0f},{y+10:.0f} L{x-3:.0f},{y+3:.0f} L{x-10:.0f},{y:.0f} L{x-3:.0f},{y-3:.0f} Z" fill="#fff" opacity="0.9"/>')
                svg.append(f'<path d="M{x:.0f},{y-8:.0f} L{x+2.4:.0f},{y-2.4:.0f} L{x+8:.0f},{y:.0f} L{x+2.4:.0f},{y+2.4:.0f} L{x:.0f},{y+8:.0f} L{x-2.4:.0f},{y+2.4:.0f} L{x-8:.0f},{y:.0f} L{x-2.4:.0f},{y-2.4:.0f} Z" fill="{CITY_INK}" stroke="#fff" stroke-width="1.0"/>')
                svg.append(f'<text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" class="city capital">{html.escape(c["name"])}</text>')
            else:
                svg.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="6.2" fill="#fff" opacity="0.88"/>')
                svg.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4.4" fill="{CITY_INK}" stroke="#fff" stroke-width="1.4"/>')
                svg.append(f'<text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" class="city">{html.escape(c["name"])}</text>')
            svg.append('</g>')
        if split:
            svg.append('</g>')
    if split:
        X, Y = base_x, base_y
        svg.append('<path d="M360,0V425" stroke="#fff2cb" stroke-width="2"/>')
        svg.append('<text x="550" y="29" class="city" text-anchor="middle" letter-spacing="2">ANTIGUA  &#183;  3&#215;</text>')
    latitude = opts.get('scale_lat', (north + south) / 2)
    km_per_degree = 111.32 * math.cos(math.radians(latitude))
    distance = opts.get('scale_km') or scale_distance((east - west) * km_per_degree)
    km_deg = distance / km_per_degree
    unit, length = ('m', distance * 1000) if distance < 1 else ('km', distance)
    sx = X(west + km_deg) - X(west); bx, by = 18, MH - 20
    for bx, sx, length in ([(159, sx, length), (378, sx * 3 / 4, length / 4)] if split else [(bx, sx, length)]):
        svg.append(f'<g class="scaleg"><rect x="{bx-6}" y="{by-16}" width="{sx+(12 if slug == 'afghanistan' else 24):.0f}" height="26" fill="rgba(255,252,240,.88)" stroke="rgba(11,34,57,.35)"/><rect x="{bx}" y="{by}" width="{sx/2:.0f}" height="5" fill="#0B2239"/><rect x="{bx+sx/2:.0f}" y="{by}" width="{sx/2:.0f}" height="5" fill="#fff" stroke="#0B2239" stroke-width="0.7"/><text x="{bx}" y="{by-5}">0</text><text x="{bx+sx/2:.0f}" y="{by-5}" text-anchor="middle">{length/2:g}</text><text x="{bx+sx:.0f}" y="{by-5}" text-anchor="middle">{length:g} {unit}</text></g>')
    svg.append(f'<g transform="translate({MW-26},{30})"><circle r="13" fill="rgba(255,252,240,.9)" stroke="#0B2239" stroke-width="0.7"/><path d="M0,-9 L3,3 L0,0 L-3,3 Z" fill="{ACCENT}"/><text y="-17" text-anchor="middle" class="peak">N</text></g>')
    svg.append('</svg>')
    svg_str = ''.join(svg)

    pop = F['population']
    def city_link(c):
        n = html.escape(c['name'])
        star = ' \u2605' if c['role'] == 'Capital' else ''
        if c['name'] in city_views:
            return f'<a class="citylink" data-city="{html.escape(c["name"], quote=True)}" title="Click: satellite views and photo of {n}">{n}{star}</a>'
        return f'{n}{star}'
    cities_rows = ''.join(
        f'<tr><td>{city_link(c)}</td><td>{html.escape(c["province"].split(" (")[0])}</td><td class="r">~{fmt_pop(c["pop_max"])}</td></tr>' for c in cities)
    exports_rows = ''.join(
        f'<tr><td>{html.escape(e["name"])}</td><td class="r">${html.escape(e["value_usd"])}</td></tr>' for e in facts_doc['main_exports']['items'])
    dests = ' \u00b7 '.join(f'{html.escape(d["name"])} ${html.escape(d["value_usd"])}' for d in facts_doc['main_exports']['top_destinations'])
    site_items = ''.join(
        f'<li><a class="sitelink" data-site="{i}" title="Click for photo and description">{i}. {html.escape(s["name"])}</a></li>'
        for i, s in enumerate(facts_doc['important_sites']['sites'], 1))

    # flags: first file in facts flag.files is the main (current) flag, the rest smaller
    flag_html = ''
    flag_files = list(facts_doc.get('flag', {}).get('files', {}).values())
    caps = setting('flag_captions', FLAG_CAPTIONS) or ('Current flag', 'Earlier flag')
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
                        f'<p class="extras-note">Free-licensed photos from Wikimedia Commons. Clicking a city on the map above opens its 160 km satellite view (pin on the city) beside a big city photo where one exists; clicking a numbered site in the list or on the map opens that site\u2019s photo and description. The country map itself zooms with the wheel, pinch or the +/\u2212 buttons.</p>'
                        f'<div class="gallery">{cards}</div></section>')

    # optional MapTap quiz, screen only, after the gallery
    quiz_html = ''
    quiz = setting('maptap_drill', MAPTAP_DRILLS)
    if quiz:
        q_head, q_code = quiz
        quiz_html = (f'<section class="extras quiz"><h2>{html.escape(q_head)}</h2>'
                     f'<iframe src="https://maptap.gg/embed/d/{html.escape(q_code, quote=True)}" width="100%" height="520" style="border:0" title="{html.escape(country)} Major Cities" loading="lazy" allowfullscreen></iframe></section>')

    # data for the interactive views
    photo_js = {}
    for i, b in enumerate(beauty): photo_js[f'beauty-{i}'] = b
    if sign: photo_js['sign'] = sign
    for name, v in city_views.items():
        if v.get('photo'): photo_js[f'cityphoto-{name}'] = v['photo']
    for no, s in site_js.items():
        if s.get('photo'): photo_js[f'site-{no}'] = s['photo']
    city_js = {name: v for name, v in city_views.items()}

    capital = F['capital']['value']
    subtitle = html.escape(opts['subtitle']) + ' · ' if opts.get('subtitle') else ''
    pop_year = f" ({html.escape(str(pop['year']))})" if pop.get('year') else ''
    exports = facts_doc['main_exports']
    provider = exports.get('source_short', 'OEC' if '(OEC)' in exports.get('source', '') else '')
    export_year = str(exports.get('year') or '')
    details = ' '.join(filter(None, [export_year, f'({provider})' if provider else '']))
    exports_label = ' · ' + html.escape(details) if details else ''

    plural = opts.get('admin_plural', 'Divisions')
    singular = opts.get('admin_singular', 'Division')
    admin_fact = ''
    if F.get('provinces'):
        admin_fact = f'<div><span>{html.escape(plural)}</span><b>{html.escape(F["provinces"]["label"])}</b></div>'
    admin_key = river_key = ''
    notes = [f'The bright white and yellow line marks the border of {country}. Land outside is dimmed.']
    if provinces['features']:
        admin_key = f'<span style="color:{PROVINCE_BROWN}"><b>- -</b> {html.escape(singular)} boundary (brown dashed, small brown capitals)</span>'
        if label_names is None:
            notes.append(f'{plural} have dashed brown borders and uppercase labels.')
        else:
            notes.append(f'{plural} have dashed brown borders.' + (' Selected names appear in brown capitals.' if label_names else ''))
            if not label_names:
                admin_key = admin_key.replace(', small brown capitals', '')
    notes.append(f'Cities have dark dots and bold names (star for {capital}).')
    if rivers['features']:
        river_key = f'<span style="color:{RIVER_BLUE}"><b>\u301c</b> River (blue, italic name)</span>'
        notes.append('Rivers are blue with italic labels.')
    notes.append('Orange diamonds mark numbered sites. Zoom, pan or toggle terrain in HTML.')
    map_note = opts.get('map_note', ' '.join(notes))

    sources = html.escape(opts.get('sources', 'Natural Earth (map data). See accompanying data for individual fact sources.'))
    sources += ' Map surface &amp; city close-ups: ' + html.escape(surface_attr) + '.'
    language_sources = (lang_doc or {}).get('sources', opts.get('language_sources'))
    if lang_html and language_sources:
        sources += ' Language samples: ' + html.escape(language_sources) + '.'
    source = opts.get('cities_source')
    cities_note = (f'City populations rounded from {source}.' if source else
                   'Populations are Natural Earth estimates (~, mixed years).')
    sources += ' ' + (html.escape(cities_note) if source else 'City populations are approximate Natural Earth estimates.')
    def js_label(value):
        return json.dumps(value)[1:-1].replace("'", r"\u0027").replace("<", r"\u003c")
    city_credit = js_label(source or 'Natural Earth estimate')
    admin_label = js_label(singular.lower())

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(country)} \u2014 Country of the Day #{args.sheet_no}</title>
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
.mapviewport {{ width:740px; height:425px; overflow:hidden; position:relative; border:1px solid #0B2239; background:#C8B28A; touch-action:pan-y; cursor:grab; }}
.mapviewport:active {{ cursor:grabbing; }}
.mapinner {{ width:740px; height:425px; transform-origin:0 0; will-change:transform; }}
.mapwrap svg {{ width:740px; height:425px; display:block; }}
.mapctl {{ position:absolute; right:8px; top:44px; display:flex; flex-direction:column; gap:4px; z-index:5; }}
.mapctl button {{ width:30px; height:30px; padding:0; font-size:17px; line-height:1; border-radius:6px; border:1px solid #0B2239; background:rgba(255,252,240,.94); color:#0B2239; box-shadow:0 1px 3px rgba(0,0,0,.3); }}
.mapctl button.reset {{ font-size:10px; width:30px; }}
.maphint {{ position:absolute; left:8px; top:8px; z-index:5; font-size:8px; font-weight:700; color:#0B2239; background:rgba(255,252,240,.88); border:1px solid rgba(11,34,57,.35); border-radius:999px; padding:3px 8px; pointer-events:none; }}
.terrainctl {{ position:absolute; left:8px; top:34px; z-index:6; display:flex; align-items:center; gap:7px; min-height:36px; font-size:11.5px; font-weight:700; color:#0B2239; background:rgba(255,252,240,.95); border:1px solid #0B2239; border-radius:999px; padding:6px 12px 6px 9px; box-shadow:0 1px 3px rgba(0,0,0,.3); cursor:pointer; user-select:none; -webkit-user-select:none; }}
.terrainctl input {{ width:19px; height:19px; margin:0; flex:0 0 auto; accent-color:{ACCENT}; cursor:pointer; }}
@media (max-width:760px) {{ .terrainctl {{ top:32px; min-height:44px; font-size:12.5px; padding:8px 14px 8px 10px; }} .terrainctl input {{ width:22px; height:22px; }} }}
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
ol.sites {{ font-size:8.6px; line-height:1.3; list-style:none; font-weight:700; color:#0B2239; }} ol.sites li {{ margin-bottom:2px; }}
.sitelink {{ color:#C2410C; text-decoration:underline dotted; text-underline-offset:2px; cursor:pointer; }}
.citylink {{ color:#0B2239; font-weight:700; text-decoration:underline dotted; text-underline-offset:2px; cursor:pointer; }}
.strip {{ display:flex; gap:10px; margin-top:7px; height:110px; }} .strip .card {{ overflow:hidden; }}
.strip-card {{ flex:1; min-width:0; }}
.langrow {{ display:flex; align-items:baseline; gap:8px; padding:2.5px 0; border-bottom:1px dotted #D8CCAA; }}
.langmeta {{ flex:0 0 108px; }} .langmeta b {{ font-size:9px; color:#0B2239; }} .langmeta span {{ display:block; font-size:6.8px; color:#66767E; line-height:1.2; }}
.sample {{ font-family:{sample_fonts}; font-size:19px; line-height:1.15; color:#0B2239; }}
.welcome {{ font-size:9px; color:#3D4F57; }} .welcome span {{ font-family:{sample_fonts}; font-size:13px; color:#0B2239; }} .welcome i {{ font-size:7.5px; }}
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
.province {{ font-size:{'8' if split else '6.8'}px; fill:#7A4E21; font-weight:600; letter-spacing:.14em; paint-order:stroke; stroke:rgba(255,252,240,.85); stroke-width:2.4px; }}
.city {{ font-size:10px; fill:#081C30; font-weight:800; paint-order:stroke; stroke:rgba(255,252,240,.97); stroke-width:3.6px; }}
.city.capital {{ font-size:13px; }}
.river {{ font-size:9px; fill:#005EB8; font-weight:800; font-style:italic; letter-spacing:.02em; paint-order:stroke; stroke:rgba(255,255,255,.96); stroke-width:3.6px; stroke-linejoin:round; }}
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
.citymain {{ flex:1; min-width:0; display:flex; flex-direction:column; color:#E8EEF2; }}
.citymain img.bigphoto {{ width:100%; flex:1; min-height:0; object-fit:cover; display:block; background:#000; cursor:zoom-in; }}
.citymain p {{ font-size:11px; line-height:1.45; margin-top:6px; }} .citymain .tiny {{ color:#9FB2BF; font-size:9px; }}
.satside {{ flex:0 0 340px; display:flex; flex-direction:column; min-width:0; }}
.satside.nophoto {{ flex:1 1 auto; width:100%; }}
.zoomview {{ flex:1; overflow:hidden; background:#000; position:relative; cursor:grab; min-height:260px; touch-action:none; }}
.zoomview:active {{ cursor:grabbing; }}
.satstage {{ position:absolute; left:0; top:0; transform-origin:0 0; will-change:transform; }}
.satstage img {{ display:block; max-width:none; user-select:none; -webkit-user-drag:none; }}
.citypin {{ position:absolute; width:22px; height:22px; margin:-20px 0 0 -11px; pointer-events:none; filter:drop-shadow(0 1px 2px rgba(0,0,0,.7)); z-index:3; }}
.zoombar {{ display:flex; gap:6px; margin-top:8px; align-items:center; color:#C7D6E2; font-size:11px; flex-wrap:wrap; }}
.sitebody {{ display:flex; gap:16px; max-width:1180px; width:100%; margin:0 auto; flex:1; min-height:0; }}
.sitebody img.sitephoto {{ flex:1; min-width:0; width:100%; object-fit:cover; display:block; background:#000; cursor:zoom-in; }}
.sitetext {{ flex:0 0 330px; color:#E8EEF2; font-size:13px; line-height:1.55; }}
.sitetext .kindline {{ color:#C7D6E2; font-size:11px; margin-bottom:8px; }} .sitetext .tiny {{ color:#9FB2BF; font-size:9.5px; margin-top:8px; }} .sitetext a {{ color:#9CC2FF; }}
@media (max-width:760px) {{ .modal {{ padding:10px; }} .modal-body, .sitebody {{ flex-direction:column; overflow-y:auto; }} .citymain img.bigphoto {{ flex:none; height:46vh; }} .satside {{ flex:none; }} .zoomview {{ min-height:300px; flex:none; height:320px; }} .sitetext {{ flex:none; }} .sitebody img.sitephoto {{ flex:none; height:44vh; width:100%; }} .modal-head h3 {{ font-size:19px; }} }}
.lightbox-img {{ max-width:1180px; width:100%; margin:0 auto; flex:1; min-height:0; object-fit:contain; background:#000; }}
.lb-cap {{ max-width:1180px; width:100%; margin:8px auto 0; color:#E8EEF2; font-size:12px; line-height:1.5; }}
.lb-cap .tiny {{ color:#9FB2BF; }}
body.sheetonly .mapctl, body.sheetonly .maphint, body.sheetonly .terrainctl {{ display:none !important; }} body.sheetonly .mapinner {{ transform:none !important; }}
@media print {{ body {{ background:#fff; }} .sheet {{ margin:0; }} .extras, .modal, .mapctl, .maphint, .terrainctl {{ display:none !important; }} .citylink, .sitelink {{ color:#081C30; text-decoration:none; }} .mapinner {{ transform:none !important; }} #terrainLayer {{ display:inline !important; }} #flatLayer {{ display:none !important; }} }}
body.sheetonly #terrainLayer {{ display:inline !important; }} body.sheetonly #flatLayer {{ display:none !important; }}
</style></head><body><div class="sheet">
<header><div><div class="kicker">Country of the Day \u00b7 Sheet #{args.sheet_no} \u00b7 {html.escape(args.date_label)}</div>
<h1>{html.escape(country.upper())}</h1><div class="sub">{html.escape(F['region']['value'])} \u00b7 {subtitle}Capital \u2605 {html.escape(capital)}</div></div>
<div class="flags">{flag_html}</div></header>
<main><div class="mapwrap"><div class="mapviewport" id="mapViewport"><div class="mapinner" id="mapInner">{svg_str}</div><div class="maphint">Scroll / pinch to zoom \u00b7 drag to pan</div><label class="terrainctl" for="terrainToggle"><input type="checkbox" id="terrainToggle" checked>Satellite terrain</label><div class="mapctl"><button id="mapIn" title="Zoom in">+</button><button id="mapOut" title="Zoom out">\u2212</button><button id="mapReset" class="reset" title="Reset view">Reset</button></div></div><div class="mapnote">{html.escape(map_note)}</div></div>
<aside>
<section class="card"><h2>At a glance</h2><div class="glance">
<div><span>Capital</span><b>{html.escape(F['capital']['value'])}</b></div>
<div><span>Population{pop_year}</span><b>{pop['value']:,}</b></div>
<div><span>Area</span><b>{F['area_km2']['label']}</b></div>
<div><span>Languages</span><b>{', '.join(F['official_languages']['value'])}</b></div>
{admin_fact}
<div><span>Highest point</span><b>{html.escape(hp['name'])} \u00b7 {hp['elevation_m']:,} m</b></div></div></section>
<section class="card orange"><h2>Main exports{exports_label}</h2><table>{exports_rows}</table><p class="dests" style="margin-top:4px"><b>Top buyers:</b> {dests}</p></section>
<section class="card"><h2>Major cities</h2><table>{cities_rows}</table><p class="small">\u2605 capital. {html.escape(cities_note)} <span class="screen-hint">Dotted names are clickable in HTML.</span></p></section>
<section class="card red"><h2>Important sites</h2><ol class="sites">{site_items}</ol></section>
</aside></main>
<div class="strip">{lang_html}{sign_html}{beauty_html}</div>
<div class="legend"><span><b style="color:{CITY_INK}">\u2605</b> National capital (dark star)</span><span><b style="color:{CITY_INK}">\u25cf</b> City (dark dot, bold name)</span><span><b style="color:{SITE_ORANGE}">\u25c6</b> Numbered site (orange diamond)</span><span>\u25b2 Highest point</span>{admin_key}{river_key}</div>
<footer><div>Sources: {sources}</div><div style="white-space:nowrap;text-align:right">Sheet #{args.sheet_no} \u00b7 {html.escape(args.date_label)}<br>Projection: equirectangular (lon/lat)</div></footer>
</div>
{gallery_html}{quiz_html}
<div class="modal" id="cityModal" role="dialog" aria-label="City view"><div class="modal-head"><div><h3 id="cmTitle"></h3><p id="cmSub"></p></div><button id="cmClose">\u2715 Close</button></div><div class="modal-body"><div class="citymain" id="cmPhoto"></div><div class="satside" id="cmSatSide"><div class="zoomview" id="zoomview"><div class="satstage" id="satStage"><img id="cmImg" alt="Unlabeled satellite view"><svg class="citypin" id="cmPin" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22C12 22 3 13.6 3 8.8C3 3.9 7 1 12 1C17 1 21 3.9 21 8.8C21 13.6 12 22 12 22Z" fill="#E6392E" stroke="#fff" stroke-width="1.6"/><circle cx="12" cy="8.8" r="3.2" fill="#fff"/></svg></div></div><div class="zoombar"><button data-view="wide" id="btnWideView">160 km</button><button data-view="mid" id="btnMidView">50 km</button><button data-view="area" id="btnAreaView">~30 km</button><button data-view="close" id="btnCloseView">~10 km</button><button id="zoomOut">\u2212</button><button id="zoomIn">+</button><button id="zoomReset">Reset</button></div><p style="color:#C7D6E2;font-size:11px;margin-top:6px;line-height:1.45">Red pin = the city\u2019s real spot. It stays put when you zoom, pan or switch views. Click the satellite to enlarge it in place; drag to pan, scroll or pinch to zoom. No borders, no labels. Satellite: EOX Sentinel-2, CC BY 4.0.</p></div></div></div>
<div class="modal" id="siteModal" role="dialog" aria-label="Site view"><div class="modal-head"><div><h3 id="smTitle"></h3><p id="smSub"></p></div><button id="smClose">\u2715 Close</button></div><div class="sitebody"><img class="sitephoto" id="smImg" alt="Site photo"><div class="sitetext"><p class="kindline" id="smKind"></p><p id="smBlurb"></p><p class="tiny" id="smCredit"></p><p class="tiny" id="smCommons"></p><p class="tiny">Click the photo to enlarge it.</p></div></div></div>
<div class="modal" id="photoModal" role="dialog" aria-label="Photo viewer"><div class="modal-head"><div><h3 id="pmTitle">Photo</h3><p>Click \u2715 or press Esc to return</p></div><button id="pmClose">\u2715 Close</button></div><img class="lightbox-img" id="pmImg" alt="Enlarged photo"><div class="lb-cap" id="pmCap"></div></div>
<script>
const CITIES = {json.dumps(city_js)};
const SITES = {json.dumps(site_js)};
const PHOTOS = {json.dumps(photo_js)};
const modal = document.getElementById('cityModal'), pm = document.getElementById('photoModal'), sm = document.getElementById('siteModal');
const img = document.getElementById('cmImg'), zv = document.getElementById('zoomview'), stage = document.getElementById('satStage'), pin = document.getElementById('cmPin');
let cur = null, curName = '', view = 'wide', scale = 1, tx = 0, ty = 0, satBig = false;
const VIEWBTNS = [['wide','btnWideView'],['mid','btnMidView'],['area','btnAreaView'],['close','btnCloseView']];
function apply() {{ stage.style.transform = `translate(${{tx}}px,${{ty}}px) scale(${{scale}})`; }}
function fit() {{ const r = zv.getBoundingClientRect(); const iw = img.naturalWidth || 1200, ih = img.naturalHeight || 1200; const rec = cur && cur[view]; const fx = rec ? rec.fx : 0.5, fy = rec ? rec.fy : 0.5; stage.style.width = iw + 'px'; stage.style.height = ih + 'px'; img.style.width = iw + 'px'; img.style.height = ih + 'px'; pin.style.left = (fx * iw) + 'px'; pin.style.top = (fy * ih) + 'px'; scale = Math.max(r.width / iw, r.height / ih); tx = r.width / 2 - fx * iw * scale; ty = r.height / 2 - fy * ih * scale; apply(); }}
function setView(v) {{ if (!cur || !cur[v]) return; view = v; VIEWBTNS.forEach(([k, id]) => {{ const b = document.getElementById(id); b.classList.toggle('on', k === v); b.style.display = cur[k] ? '' : 'none'; }}); img.src = cur[v].src; img.onload = fit; if (img.complete && img.naturalWidth) fit(); }}
function openCity(name) {{ cur = CITIES[name]; curName = name; satBig = false; document.getElementById('cmSatSide').style.flex = ''; if (!cur) return; document.getElementById('cmTitle').textContent = name; document.getElementById('cmSub').textContent = (cur.capital ? 'Capital \u00b7 ' : '') + cur.province + ' {admin_label} \u00b7 pop. ~' + cur.pop + ' ({city_credit}) \u00b7 ' + cur.lat.toFixed(3) + ', ' + cur.lon.toFixed(3); const ph = document.getElementById('cmPhoto'), side = document.getElementById('cmSatSide'); if (cur.photo) {{ ph.innerHTML = ''; const im = document.createElement('img'); im.className = 'bigphoto'; im.src = cur.photo.src; im.alt = cur.photo.caption; im.title = 'Click to enlarge'; im.addEventListener('click', () => openPhoto('cityphoto-' + curName)); ph.appendChild(im); const cap = document.createElement('p'); cap.innerHTML = '<b></b>'; cap.firstChild.textContent = cur.photo.caption; ph.appendChild(cap); const cr = document.createElement('p'); cr.className = 'tiny'; cr.textContent = cur.photo.short_credit + ' \u00b7 Click the photo to enlarge it.'; ph.appendChild(cr); ph.style.display = 'flex'; side.classList.remove('nophoto'); }} else {{ ph.innerHTML = ''; ph.style.display = 'none'; side.classList.add('nophoto'); }} modal.classList.add('open'); requestAnimationFrame(() => setView(cur.default || 'wide')); }}
function openSite(no) {{ const s = SITES[String(no)]; if (!s) return; document.getElementById('smTitle').textContent = s.no + '. ' + s.name; document.getElementById('smSub').textContent = s.province + ' {admin_label}'; document.getElementById('smKind').textContent = s.kind; document.getElementById('smBlurb').textContent = s.blurb; const im = document.getElementById('smImg'); const cr = document.getElementById('smCredit'), cp = document.getElementById('smCommons'); if (s.photo) {{ im.src = s.photo.src; im.alt = s.photo.caption; im.style.display = 'block'; im.onclick = () => openPhoto('site-' + s.no); cr.textContent = s.photo.credit || s.photo.short_credit; cp.innerHTML = s.photo.commons ? 'Source: <a href="' + s.photo.commons + '" target="_blank" rel="noopener">Wikimedia Commons page</a>' : ''; }} else {{ im.style.display = 'none'; im.onclick = null; cr.textContent = ''; cp.textContent = ''; }} sm.classList.add('open'); }}
function openPhoto(key) {{ const p = PHOTOS[key]; if (!p) return; document.getElementById('pmImg').src = p.src; document.getElementById('pmTitle').textContent = (p.caption || 'Photo').split(':')[0]; document.getElementById('pmCap').innerHTML = '<b></b> <span class="tiny"></span>'; document.getElementById('pmCap').firstChild.textContent = p.caption + ' '; document.getElementById('pmCap').lastChild.textContent = p.credit || p.short_credit || ''; pm.classList.add('open'); }}
document.querySelectorAll('[data-city]').forEach(el => el.addEventListener('click', () => openCity(el.getAttribute('data-city'))));
document.querySelectorAll('[data-photo]').forEach(el => el.addEventListener('click', () => openPhoto(el.getAttribute('data-photo'))));
document.querySelectorAll('[data-site]').forEach(el => el.addEventListener('click', e => {{ e.stopPropagation(); openSite(el.getAttribute('data-site')); }}));
VIEWBTNS.forEach(([k, id]) => document.getElementById(id).onclick = () => setView(k));
document.getElementById('zoomIn').onclick = () => zoomSat(1.3);
document.getElementById('zoomOut').onclick = () => zoomSat(1 / 1.3);
document.getElementById('zoomReset').onclick = fit;
function zoomSat(f, cx, cy) {{ const r = zv.getBoundingClientRect(); const px = cx == null ? r.width / 2 : cx, py = cy == null ? r.height / 2 : cy; const ns = Math.min(12, Math.max(0.05, scale * f)); tx = px - (px - tx) * (ns / scale); ty = py - (py - ty) * (ns / scale); scale = ns; apply(); }}
document.getElementById('cmClose').onclick = () => modal.classList.remove('open');
document.getElementById('pmClose').onclick = () => pm.classList.remove('open');
document.getElementById('smClose').onclick = () => sm.classList.remove('open');
/* satellite pan + pinch (pin lives inside the stage, so it tracks the city) */
const satPointers = new Map(); let satDrag = null, satPinch = null, satMoved = 0, satDownAt = 0;
zv.addEventListener('pointerdown', e => {{ try {{ zv.setPointerCapture(e.pointerId); }} catch (_) {{}} satPointers.set(e.pointerId, [e.clientX, e.clientY]); satMoved = 0; satDownAt = Date.now(); if (satPointers.size === 1) satDrag = [e.clientX - tx, e.clientY - ty]; if (satPointers.size === 2) {{ const p = [...satPointers.values()]; satPinch = {{ d: Math.hypot(p[0][0]-p[1][0], p[0][1]-p[1][1]), cx: (p[0][0]+p[1][0])/2, cy: (p[0][1]+p[1][1])/2 }}; satDrag = null; }} }});
zv.addEventListener('pointermove', e => {{ if (!satPointers.has(e.pointerId)) return; satPointers.set(e.pointerId, [e.clientX, e.clientY]); if (satPointers.size === 2 && satPinch) {{ const p = [...satPointers.values()]; const d = Math.hypot(p[0][0]-p[1][0], p[0][1]-p[1][1]); const r = zv.getBoundingClientRect(); zoomSat(d / satPinch.d, (p[0][0]+p[1][0])/2 - r.left, (p[0][1]+p[1][1])/2 - r.top); satPinch.d = d; satMoved = 99; }} else if (satDrag) {{ const nx = e.clientX - satDrag[0], ny = e.clientY - satDrag[1]; satMoved += Math.abs(nx - tx) + Math.abs(ny - ty); tx = nx; ty = ny; apply(); }} }});
function satEnd(e) {{ satPointers.delete(e.pointerId); if (satPointers.size < 2) satPinch = null; if (satPointers.size === 1) {{ const p = [...satPointers.values()][0]; satDrag = [p[0] - tx, p[1] - ty]; }} if (satPointers.size === 0) {{ satDrag = null; if (satMoved < 6 && Date.now() - satDownAt < 400) toggleSatBig(); }} }}
zv.addEventListener('pointerup', satEnd); zv.addEventListener('pointercancel', satEnd);
function toggleSatBig() {{ const side = document.getElementById('cmSatSide'), ph = document.getElementById('cmPhoto'); satBig = !satBig; if (cur && cur.photo) ph.style.display = satBig ? 'none' : 'flex'; side.style.flex = satBig ? '1 1 auto' : ''; requestAnimationFrame(fit); }}
zv.addEventListener('wheel', e => {{ e.preventDefault(); const r = zv.getBoundingClientRect(); zoomSat(e.deltaY < 0 ? 1.12 : 0.89, e.clientX - r.left, e.clientY - r.top); }}, {{passive:false}});
/* main map zoom/pan: wheel + pinch zoom, drag pans; one-finger vertical scroll still scrolls the page (touch-action: pan-y) */
const vp = document.getElementById('mapViewport'), inner = document.getElementById('mapInner');
let ms = 1, mtx = 0, mty = 0;
function mapApply() {{ inner.style.transform = `translate(${{mtx}}px,${{mty}}px) scale(${{ms}})`; }}
function mapZoom(f, cx, cy) {{ const r = vp.getBoundingClientRect(); const px = cx == null ? r.width / 2 : cx, py = cy == null ? r.height / 2 : cy; const ns = Math.min(8, Math.max(1, ms * f)); if (ns === ms) return; mtx = px - (px - mtx) * (ns / ms); mty = py - (py - mty) * (ns / ms); ms = ns; if (ms === 1) {{ mtx = 0; mty = 0; }} mapApply(); }}
function mapReset() {{ ms = 1; mtx = 0; mty = 0; mapApply(); }}
document.getElementById('mapIn').onclick = e => {{ e.stopPropagation(); mapZoom(1.35); }};
document.getElementById('mapOut').onclick = e => {{ e.stopPropagation(); mapZoom(1 / 1.35); }};
document.getElementById('mapReset').onclick = e => {{ e.stopPropagation(); mapReset(); }};
const terrainToggle = document.getElementById('terrainToggle');
function applyTerrain() {{ const on = !terrainToggle || terrainToggle.checked; const tl = document.getElementById('terrainLayer'), fl = document.getElementById('flatLayer'); if (tl) tl.style.display = on ? '' : 'none'; if (fl) fl.style.display = on ? 'none' : ''; }}
if (terrainToggle) {{ terrainToggle.addEventListener('change', applyTerrain); terrainToggle.addEventListener('click', e => e.stopPropagation()); applyTerrain(); }}
vp.addEventListener('wheel', e => {{ e.preventDefault(); const r = vp.getBoundingClientRect(); mapZoom(e.deltaY < 0 ? 1.15 : 0.87, e.clientX - r.left, e.clientY - r.top); }}, {{passive:false}});
const mapPointers = new Map(); let mapDrag = null, mapPinch = null, mapMoved = 0;
vp.addEventListener('pointerdown', e => {{ if (e.target.closest && e.target.closest('.mapctl,.terrainctl')) return; const onHit = e.target.closest && e.target.closest('.cityhit,.sitehit,[data-city],[data-site]'); if (!onHit) {{ try {{ vp.setPointerCapture(e.pointerId); }} catch (_) {{}} }} mapPointers.set(e.pointerId, [e.clientX, e.clientY]); mapMoved = 0; if (mapPointers.size === 1) mapDrag = [e.clientX - mtx, e.clientY - mty]; if (mapPointers.size === 2) {{ const p = [...mapPointers.values()]; mapPinch = {{ d: Math.hypot(p[0][0]-p[1][0], p[0][1]-p[1][1]) }}; mapDrag = null; }} }});
vp.addEventListener('pointermove', e => {{ if (!mapPointers.has(e.pointerId)) return; const prevPt = mapPointers.get(e.pointerId); mapMoved += Math.abs(e.clientX - prevPt[0]) + Math.abs(e.clientY - prevPt[1]); mapPointers.set(e.pointerId, [e.clientX, e.clientY]); if (mapPointers.size === 2 && mapPinch) {{ const p = [...mapPointers.values()]; const d = Math.hypot(p[0][0]-p[1][0], p[0][1]-p[1][1]); const r = vp.getBoundingClientRect(); mapZoom(d / mapPinch.d, (p[0][0]+p[1][0])/2 - r.left, (p[0][1]+p[1][1])/2 - r.top); mapPinch.d = d; mapMoved = 99; }} else if (mapDrag && ms > 1) {{ mtx = e.clientX - mapDrag[0]; mty = e.clientY - mapDrag[1]; mapApply(); }} }});
function mapEnd(e) {{ /* swallow the click that follows a drag/pinch so a pan never opens a city/site; only for pointers the map tracked (not the +/- buttons) */ const wasDrag = mapPointers.has(e.pointerId) && mapMoved > 6; if (wasDrag) {{ const stop = ev => {{ ev.stopPropagation(); ev.preventDefault(); }}; vp.addEventListener('click', stop, {{ capture: true, once: true }}); setTimeout(() => vp.removeEventListener('click', stop, true), 350); }} mapPointers.delete(e.pointerId); if (mapPointers.size < 2) mapPinch = null; if (mapPointers.size === 1) {{ const p = [...mapPointers.values()][0]; mapDrag = [p[0] - mtx, p[1] - mty]; }} if (mapPointers.size === 0) {{ mapDrag = null; mapMoved = 0; }} }}
vp.addEventListener('pointerup', mapEnd); vp.addEventListener('pointercancel', mapEnd);
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') {{ if (pm.classList.contains('open')) pm.classList.remove('open'); else {{ modal.classList.remove('open'); pm.classList.remove('open'); sm.classList.remove('open'); }} }} }});
window.addEventListener('resize', () => {{ if (modal.classList.contains('open')) fit(); }});
if (location.hash === '#sheetpng') document.body.classList.add('sheetonly');
if (location.hash.startsWith('#city=')) openCity(decodeURIComponent(location.hash.slice(6)));
else if (location.hash.startsWith('#site=')) openSite(location.hash.slice(6));
else if (location.hash.startsWith('#photo=')) openPhoto(location.hash.slice(7));
</script>
</body></html>"""
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f: f.write(doc)
    print(f"Wrote {args.out} ({os.path.getsize(args.out):,} bytes)")

if __name__ == '__main__':
    main()

