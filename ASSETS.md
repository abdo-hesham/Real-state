# Assets and content needed

Project: Azha Ras El Hekma, Madaar Developments.

Taken from the Madaar brand manual: Madaar logo, colours, type rules, tagline, wheel messages, hotline 16743, madaar.com.
Invented as a stand-in: every image, the site layout, 47 units, unit types, areas, plans, specifications, statuses, and the hotel, suites and beach club. The site says "Concept preview with sample data" until this is replaced.

Replace the items below. File names stay the same, so most need no code changes.

## 1. Must have before launch
| What | Format | Where it goes |
|---|---|---|
| Azha Ras El Hekma logo | SVG or AI. The one on the site is a 231 px picture taken from the PDF, too small for a big touchscreen. | `assets/azha.png`, `.logo span` in `css/style.css` |
| Madaar logo | official SVG, to confirm the one taken from the PDF | `assets/madaar.svg`, `logo()` in `js/ui.js` |
| Morgan font | licensed web font (WOFF2) for headlines. The site uses Cormorant SC until then. | `assets/fonts/`, first lines of `css/style.css` |
| Spelling of the project name | "Ras El Hekma" or "Ras Al Hekma" (the manual uses "Al") | `data/project.json` → `name` |
| Sales WhatsApp and email | text | `data/project.json` → `contact`. Hotline 16743 is already in. Until WhatsApp, email or the CRM link is filled, the request form says it was not sent. |
| Where requests should arrive | CRM/form URL that accepts JSON, or just WhatsApp/email | `data/project.json` → `leads.endpoint` |
| Unit list | Excel or Google Sheet: unit no., type, row/floor, status, price (optional) | `data/units.json`, or a published Google Sheet (section 4) |
| Unit types | beds, baths, area per floor, parking, pool | `data/project.json` → `types` |
| Floor plans | DWG, PDF or SVG, one per floor per type | `js/plans.js` |
| Aerial renders | 7 images, 2560 × 1440 or larger, 16:9 | `assets/views/` (section 2) |
| Interior and terrace renders | 6 images, 2240 × 1260 or larger, 16:9 | `assets/stills/`: living, terrace, bedroom, kitchen, pool, stair, each with a 320 px `-sm.jpg` copy. Names, texts and plan areas in `data/project.json` → `gallery` |
| 360° rooms | equirectangular 2:1, 4096 × 2048 or larger, camera 1.6 m high, image centre facing the sea | `assets/panos/` |
| 360° views of the shared places | same format. Now two stand-ins each: beach club (`club-deck`, `club-bar`), beach suites (`suites-room`, `suites-terrace`), arrival pavilion (`arrival-lobby`, `arrival-court`), hotel (`hotel-lobby`, `hotel-pool`) | `assets/panos/`; names, positions and links in `data/project.json` → `places` → `tour`; small maps in `js/plans.js` → `SITES` |
| Site facts | what is really on the land: beach, pools or lagoon, hotel, club, roads, number of rows | `data/project.json` → `places`, `welcome` |
| Legal text | disclaimer, developer licence or permit number, privacy text | `data/project.json` → `disclaimer`; then empty `preview` to remove the "sample data" label |

## 2. Aerial views: what the render studio must deliver
Ask for the 3D scene (3ds Max, Blender or Unreal) if possible. With it, everything below comes from one file.
- **4 masterplan cameras** around the site at sunset: `m1` to `m4`
- **3 closer cameras** over the units in daylight: `v1` to `v3`
- **Unit ID mask for every camera**: same camera, no anti-aliasing, black background, every unit a flat grey equal to its number (unit 27 = grey 27 of 255). `render/masks.py` turns these into the clickable outlines.
- **Camera flights** between neighbouring cameras: 22 frames each with motion blur, starting and ending exactly on the still images. Optional: without them the site cross-fades.
- **3 place images**: hotel (`a1`), beach club (`a2`), suites (`a3`), 1000 px wide or more

No 3D scene? Send site plan (DWG), elevations and drone photos.

## 3. Nice to have
Advisor name and photo, location, amenity texts, final specification list, prices and currency, a designed PDF brochure, drone photos of the bay, lifestyle photos in the brand style (black and white, soft light). For an Arabic version: approved Arabic texts, and the Laureen Zaza Display and Helvetica Neue Arabic web fonts.

## 4. Live availability from Google Sheets
1. Make a sheet with the columns `id`, `status` (`available`, `reserved` or `sold`) and `price` (optional).
2. File > Share > Publish to web > choose the sheet > CSV. The published link is public, so keep names and phone numbers out of that sheet.
3. Put the link in `data/project.json` → `availability.source`.

The site checks it every 30 seconds (`refreshSeconds`). Google can take a few minutes to publish an edit. If the source is offline, visitors see the last known status with a note.
Set `showPrices` to `true` to show prices instead of "Inquire for pricing".

## 5. Rebuilding the stand-in images
From `render/` (needs Blender, FFmpeg and uv): run `python library.py` once to download the scanned plants, materials and skies (Poly Haven, CC0, 1.2 GB). Then run `sh all.sh <dir>` to render everything (several hours on a laptop; it continues where it stopped), and `sh assets.sh <dir>` to put the results on the site. To redo one image, delete it from `<dir>` and run both again.

## 6. Run and publish
`python dev-server.py`, then open http://127.0.0.1:5190. It is a static site: upload everything except `render/` to any host. For a sales-gallery touchscreen, open the site with `?kiosk`: it returns to the masterplan after 2 idle minutes.
