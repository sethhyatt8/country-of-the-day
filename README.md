# Country of the Day — one-sheet maps

A printable one-page sheet for each country, in alphabetical order. Sheet #001 is Afghanistan (revision 4: satellite map in the style of MapTap.gg, 160 km city views with a pin, zoomable map, clear country border, site pop-ups with photos, language script samples, a road-sign photo and beautiful-place photos).

## Files

| File | What it is |
|---|---|
| [country-afghanistan.html](country-afghanistan.html) | The sheet plus, below it, a photo gallery. Works offline, but keep the `data/` folder next to it: the city close-ups and full-size photos are loaded from `data/cities/` and `data/photos/`. Prints on one landscape US Letter page (the gallery and pop-up views are screen-only). |
| [country-afghanistan.png](country-afghanistan.png) | A picture of the printed sheet (2112 × 1632), for sharing or archiving. |
| [country-afghanistan.pdf](country-afghanistan.pdf) | The same sheet as a one-page landscape PDF. |
| [build_country_sheet.py](build_country_sheet.py) | The generator. Python standard library only — no packages to install. |
| [v1/](v1/) | The first prototype (grey relief version), kept for comparison. |
| [v2/](v2/) | Revision 2 (satellite sheet with 10/30 km city close-ups and site descriptions in the list), kept for comparison. |
| [v3/](v3/) | Revision 3 (the sheet before the 160 km city views), kept for comparison. |
| [data/](data/) | Source data for this country (see `data/DATA-README.txt`). |

## What is on the sheet

- Title and both flags: the current (de facto) flag large, the previous flag smaller beside it. Rule for new countries: if a headline fact such as the flag changed recently, show the current one as main and the previous one smaller.
- A natural-colour satellite map (Sentinel-2 by EOX, the same kind of imagery MapTap.gg uses): warm tan deserts, green valleys, white snow, dark-navy lakes. The country border is a thick bright white line with a dark halo and a thin yellow centre, and the land outside the country is dimmed, so the outline stands out at a glance. Province borders are thin white lines with a dark edge, so the ground stays visible — no grey wash.
- Cities, rivers and important sites all use one bold cobalt blue (`#0057FF`) with dark labels and a light halo, so nothing is grey-on-grey.
- Right column: at-a-glance facts, main exports, major cities, important sites. The Important sites list shows only the numbered names (no descriptions) — in the HTML, click a name or its numbered diamond for the photo and description.
- Bottom strip: official languages with a script sample (country name and “welcome”, right-to-left where needed), a real road-sign photo, and four beautiful-place thumbnails. Every photo carries its credit (author, licence, “via Wikimedia Commons”).
- Sources line at the bottom, including the required satellite credit: “EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2025)”.

## Click features (HTML only)

- The main country map zooms and pans in the HTML: mouse wheel, pinch on a phone, drag, and the on-map + / − / Reset buttons. One-finger up/down scrolling still scrolls the page on a phone; use two fingers on the map to zoom. The zoom controls are hidden when printing and in the PNG (the PNG render uses the `#sheetpng` link).
- A “Satellite terrain” checkbox sits at the top-left of the main map (HTML only). It's ticked at first; untick it for a cleaner flat look — pale warm sand inside the country and muted parchment outside, with the border, provinces, cities, rivers, lakes and numbered sites still on top — and tick it again to bring the satellite back. It stays usable on a phone (large tick box and label). The printed PNG/PDF always keep the satellite look, and the checkbox itself never prints.
- Click a city name on the map or in the Major Cities table: a pop-up opens with the city photo BIG on the left (Kabul, Kandahar, Herat and Mazar-i-Sharif have one; click it to enlarge) and a smaller satellite view on the side. The satellite opens on the 160 km view with a small red pin on the city's real spot; buttons switch to 50 km, ~30 km and ~10 km, and the pin stays on the city when you zoom (wheel, pinch or +/−), pan (drag) or switch views. Click the satellite itself to make it fill the pop-up, and click again to go back. Cities with no photo (Jalalabad, Kunduz, Lashkar Gah) show the satellite view large instead. All satellite views are unlabeled and borderless, MapTap-style; near a border they may show neighbouring countries.
- Click a site name in the Important sites list, or its numbered diamond on the map: a pop-up shows a big photo of that site, its description from the facts file, and its credit with a link to its Wikimedia Commons page. Click that photo to enlarge it.
- Click the road-sign photo or any beautiful-place thumbnail to enlarge it, with its caption and credit.
- Below the printed sheet, a gallery shows all the beautiful-place photos, click to enlarge.
- Deep links work too: `country-afghanistan.html#city=Kabul`, `#site=5` or `#photo=beauty-0`. On a phone the city and site pop-ups stack, photo on top and satellite or text below.
- The PNG and PDF are static, so they do not need (and do not have) these features.

## Making the next country

1. **Gather the data** into `data/`, following the Afghanistan set as a template:
   - `<country>_country_boundary.geojson` and `<country>_admin1_provinces.geojson` (first-level divisions, if the country has them) plus a view file with the neighbouring countries (`<country>_admin0_countries_view.geojson`) — all from Natural Earth.
   - `rivers_view.geojson`, `lakes_view.geojson`, `populated_places_view.geojson` for the same map view.
   - The satellite surface: `<country>_sentinel2_satellite_z7.jpg` plus `<country>_sentinel2_satellite_z7_georef.json` (west/east/north/south edges, equirectangular lon/lat — EOX Sentinel-2 cloudless, CC BY 4.0; keep its attribution text in the georef file so the sources line prints it). A `_z8` file or a Natural Earth shaded-relief PNG also works as a fallback, but the satellite is what gives the MapTap look.
   - Flag PNGs, and a `<country>_facts.json` in the same shape as `data/afghanistan_facts.json`: capital, population, area, languages, highest point, main exports with a year and source, major cities with coordinates, and a handful of important sites with coordinates and a one-line description. If the flag (or another headline fact) changed recently, list the current flag first in `flag.files` and the previous one second — the first is printed large, the second small. Every figure needs a source — if a figure can't be sourced, leave it out rather than guessing.
   - Language samples (optional): `<country>_languages.json` like `data/afghanistan_languages.json` — for each official language, the country name and “welcome” in its own script, each with a source. Check the rendered PNG that letters join correctly and run right-to-left.
   - City satellite views (optional): in `data/cities/`, named with the city name lower-cased and spaces as hyphens (`mazar-i-sharif_...`). The main ones are `<city>_wide_160km.jpg` (about 160 km wide and tall, 1200×1200) and `<city>_mid_50km.jpg` (about 50 km), each with a `.json` beside it giving `center_lat`/`center_lon`, `approx_width_km`, and the city pixel as `city_fraction_x`/`city_fraction_y` (the city exactly at the image centre, 0.5/0.5). The 160 km view opens first, and the pin is drawn at that fraction, so the fraction must be right. Older `<city>_area_z11.jpg` (about 30 km) and `<city>_close_z14.jpg` (about 10 km) files still appear as extra zoom-in buttons when present. All views unlabeled with no borders (Sentinel-2 cloudless from EOX works well). Cities with no view files at all simply aren't clickable.
   - Site photos (optional): one photo per important site, listed in `<country>_site_photos.json` in the same order as the sites in the facts file. Each entry's `photo` gives `file` and `thumb` in `data/photos/`, plus `caption`, `credit_line`, `author`, `license` and `commons_page`. The site's words come from the `blurb` in the facts file. Sites without a photo still open a text-only pop-up.
   - Photos (optional): in `data/photos/`, free-licensed photos only, each with a smaller `*_thumb.jpg`, registered in `data/photos/CREDITS.json` (and `CREDITS.txt`): `group` is `beauty`, `sign`, or `city:<City Name>`; give `file`, `thumb`, `caption`, `author`, `license` and `credit_line`. The first four `beauty` photos go on the printed sheet, all of them go in the HTML gallery; the first `city:<City Name>` photo appears in that city's click view.
2. **Generate the sheet** (adjust the slug; the generator finds files by the country name in the facts file):
   ```
   C:\Users\sethh\AppData\Local\Programs\Python\Python312\python.exe build_country_sheet.py --facts data\albania_facts.json --data-dir data --out country-albania.html --sheet-no 002 --date-label "17 December 2026"
   ```
   Small label nudges for crowded regions, neighbour/river label positions, flag captions and the map viewport live in the `LABEL_TWEAKS` / `CITY_TWEAKS` / `FLAG_CAPTIONS` / `VIEWPORTS` tables at the top of the generator, keyed by country slug — add an entry only if the new sheet needs one.
3. **Render the PNG and PDF** with headless Chrome, then look at the PNG before calling it done:
   ```
   "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --disable-gpu --no-sandbox --hide-scrollbars --user-data-dir=.render-tmp\profile --force-device-scale-factor=2 --window-size=1056,816 --screenshot=<scratch>\country-albania.png file:///C:/Users/sethh/muse-work/country-maps/country-albania.html#sheetpng
   "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --disable-gpu --no-sandbox --user-data-dir=.render-tmp\profile-pdf --print-to-pdf=<scratch>\country-albania.pdf --no-pdf-header-footer file:///C:/Users/sethh/muse-work/country-maps/country-albania.html#sheetpng
   ```
   Notes: Chrome on this laptop finishes writing the screenshot/PDF a few seconds after it prints “bytes written”, so wait, then copy the file in and check it exists and is non-empty. The PDF must come out landscape (792 × 612 pt) and one page — the generator's `@page { size: 11in 8.5in; }` does that; check the PDF's MediaBox if in doubt. The printed sheet is exactly one page: the gallery and pop-ups are hidden when printing.

## Design notes

- Landscape US Letter, warm atlas style around a satellite surface. Kabul is a cobalt star, other major cities are cobalt dots, important sites are numbered cobalt diamonds keyed to the right-hand list, and the highest point is a dark triangle.
- City populations come from Natural Earth and are labelled approximate (mixed years) — the generator marks them with `~` on purpose.
- Print first, screen second: if a future country's extras can't fit the one printed page, keep the printed sheet clean and put the overflow in the HTML gallery, and note the choice here.
