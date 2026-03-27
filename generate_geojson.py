"""
Istanbul rail transit stations GeoJSON generator.

Data sources:
  - Metro Istanbul API (MetroMobile V2): M1A, M1B, M2, M3, M4, M5, M6, M7,
    M8, M9, T1, T3, T4, T5, F1, F4, TF1, TF2
  - OSM Overpass API: M11, T2, F2, F3
  - OSM Nominatim + estimation: T6
  - IBB Public Transport GTFS: Marmaray
  - OSM Overpass API (34G route): Metrobüs
"""

import json
import math
import urllib.request
import csv
import io
import time
from collections import defaultdict

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PROXIMITY_METERS = 275


def haversine(lat1, lon1, lat2, lon2):
    R = 6_371_000
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlam = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def overpass(query, timeout=25, retries=3):
    url = "https://overpass-api.de/api/interpreter"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url, data=query.encode(),
                headers={"User-Agent": "Mozilla/5.0", "Content-Type": "text/plain"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** (attempt + 2)
                print(f"  Overpass retry {attempt+1} after {wait}s: {e}")
                time.sleep(wait)
            else:
                raise


# ---------------------------------------------------------------------------
# 1. Metro Istanbul API  (18 lines)
# ---------------------------------------------------------------------------

print("Fetching Metro Istanbul API stations...")
raw = json.loads(fetch("https://api.ibb.gov.tr/MetroIstanbul/api/MetroMobile/V2/GetStations"))
metro_stations = []
for s in raw["Data"]:
    d = s.get("DetailInfo") or {}
    lat, lon = d.get("Latitude"), d.get("Longitude")
    if lat and lon:
        try:
            float(lat); float(lon)
        except (ValueError, TypeError):
            continue
        metro_stations.append({
            "id": s["Id"],
            "name": s["Description"],
            "line": s["LineName"],
            "line_id": s["LineId"],
            "order": s["Order"],
            "functional_code": s["FunctionalCode"],
            "description": s["Description"],
            "lat": float(lat),
            "lon": float(lon),
        })

print(f"  Metro Istanbul: {len(metro_stations)} stations from 18 lines")

# ---------------------------------------------------------------------------
# 2. M11  (Gayrettepe – Arnavutköy Hastane, OSM relation 15083964)
# ---------------------------------------------------------------------------

print("Fetching M11 from OSM...")
m11_data = overpass("[out:json][timeout:20];rel(15083964);node(r:\"stop\");out body;")
m11_nodes = m11_data.get("elements", [])

# Order from Gayrettepe toward the airport then Arnavutköy Hastane
# Determined by geographic sequence along the route
M11_ORDER = [
    "Gayrettepe",
    "Kağıthane",
    "Hasdal",
    "Kemerburgaz",
    "Göktürk",
    "İhsaniye",
    "İstanbul Havalimanı",
    "Kargo Terminali",
    "Taşoluk",
    "Arnavutköy Hastane",
]

m11_by_name = {n["tags"].get("name"): n for n in m11_nodes}
m11_stations = []
for order, name in enumerate(M11_ORDER, start=1):
    node = m11_by_name.get(name)
    if node:
        m11_stations.append({
            "id": 1000 + order,
            "name": name,
            "line": "M11",
            "line_id": 21,
            "order": order,
            "functional_code": None,
            "description": name,
            "lat": node["lat"],
            "lon": node["lon"],
        })

print(f"  M11: {len(m11_stations)} stations")

# ---------------------------------------------------------------------------
# 3. T2  (Taksim – Tünel Nostaljik Tramvayı, OSM relation 301617)
# ---------------------------------------------------------------------------

print("Fetching T2 from OSM...")
time.sleep(2)
t2_data = overpass("[out:json][timeout:20];rel(301617);node(r);out body qt;")
t2_named = [e for e in t2_data.get("elements", [])
            if e["type"] == "node" and e.get("tags", {}).get("name")]

# Order from Taksim (north) to Tünel (south)
T2_ORDER = ["Taksim", "Hüseyin Ağa Camii", "Galatasaray Lisesi", "Odakule", "Tünel"]
t2_by_name = {n["tags"].get("name"): n for n in t2_named}
t2_stations = []
for order, name in enumerate(T2_ORDER, start=1):
    node = t2_by_name.get(name)
    if node:
        t2_stations.append({
            "id": 1100 + order,
            "name": name,
            "line": "T2",
            "line_id": 22,
            "order": order,
            "functional_code": None,
            "description": name,
            "lat": node["lat"],
            "lon": node["lon"],
        })

print(f"  T2: {len(t2_stations)} stations")

# ---------------------------------------------------------------------------
# 4. F2  (Karaköy – Beyoğlu, Tünel funicular)
# ---------------------------------------------------------------------------

print("Fetching F2 from OSM...")
time.sleep(2)
f2_data = overpass(
    "[out:json][timeout:15];node[\"station\"=\"funicular\"](41.02,28.96,41.04,28.99);out body;"
)
f2_nodes = {n["tags"]["name"]: n for n in f2_data.get("elements", [])
            if n.get("tags", {}).get("name") in ("Karaköy", "Beyoğlu")}

f2_stations = []
for order, name in enumerate(["Karaköy", "Beyoğlu"], start=1):
    node = f2_nodes.get(name)
    if node:
        f2_stations.append({
            "id": 1200 + order,
            "name": name,
            "line": "F2",
            "line_id": 24,
            "order": order,
            "functional_code": None,
            "description": name,
            "lat": node["lat"],
            "lon": node["lon"],
        })

print(f"  F2: {len(f2_stations)} stations")

# ---------------------------------------------------------------------------
# 5. F3  (Seyrantepe – Vadi İstanbul, OSM relation 9476599)
# ---------------------------------------------------------------------------

print("Fetching F3 from OSM...")
time.sleep(2)
f3_data = overpass("[out:json][timeout:15];rel(9476599);node(r);out body qt;")
f3_named = {e["tags"]["name"]: e for e in f3_data.get("elements", [])
            if e["type"] == "node" and e.get("tags", {}).get("name")
            in ("Seyrantepe", "Vadi İstanbul")}

f3_stations = []
for order, name in enumerate(["Seyrantepe", "Vadi İstanbul"], start=1):
    node = f3_named.get(name)
    if node:
        f3_stations.append({
            "id": 1300 + order,
            "name": name,
            "line": "F3",
            "line_id": 25,
            "order": order,
            "functional_code": None,
            "description": name,
            "lat": node["lat"],
            "lon": node["lon"],
        })

print(f"  F3: {len(f3_stations)} stations")

# ---------------------------------------------------------------------------
# 6. T6  (Sirkeci – Kazlıçeşme)
# ---------------------------------------------------------------------------

print("Building T6 stations from Nominatim + estimation...")

# Coordinates obtained via Nominatim (type=station/stop results)
# Cankurturan interpolated from Sirkeci and Kumkapı
T6_STATIONS_RAW = [
    ("Sirkeci",           41.013606, 28.977144),
    ("Cankurturan",       41.0075,   28.9700),    # estimated
    ("Kumkapı",           41.003365, 28.962900),
    ("Yenikapı",          41.004765, 28.952401),
    ("Cerrahpaşa",        41.002773, 28.940253),
    ("Kocamustafapaşa",   40.999929, 28.933177),
    ("Yedikule",          40.993526, 28.926919),
    ("Kazlıçeşme",        40.992673, 28.916890),
]

t6_stations = [
    {
        "id": 1400 + i,
        "name": name,
        "line": "T6",
        "line_id": 23,
        "order": i,
        "functional_code": None,
        "description": name,
        "lat": lat,
        "lon": lon,
    }
    for i, (name, lat, lon) in enumerate(T6_STATIONS_RAW, start=1)
]

print(f"  T6: {len(t6_stations)} stations")

# ---------------------------------------------------------------------------
# 7. Marmaray  (Halkalı – Gebze, from IBB Public Transport GTFS)
# ---------------------------------------------------------------------------

print("Fetching Marmaray from IBB GTFS...")
GTFS_STOPS_URL = (
    "https://data.ibb.gov.tr/dataset/121a9892-7945-419a-9b89-49f6083926df"
    "/resource/d1f7c258-bbc1-406f-9ab2-7a7c1797c673/download/stops.csv"
)
gtfs_raw = fetch(GTFS_STOPS_URL, timeout=60)
gtfs_content = gtfs_raw.decode("latin-1")
gtfs_reader = csv.DictReader(io.StringIO(gtfs_content))
all_gtfs_stops = [r for r in gtfs_reader if r.get("stop_name")]
marmaray_gtfs = [s for s in all_gtfs_stops
                 if "marmaray" in (s.get("stop_url") or "").lower()]

# Sort west to east (Halkalı → Gebze) by longitude
marmaray_gtfs_sorted = sorted(marmaray_gtfs, key=lambda s: float(s["stop_lon"]))

marmaray_stations = []
for order, s in enumerate(marmaray_gtfs_sorted, start=1):
    name = s["stop_name"].encode("latin-1").decode("cp1254", errors="replace")
    marmaray_stations.append({
        "id": 1500 + order,
        "name": name,
        "line": "Marmaray",
        "line_id": 26,
        "order": order,
        "functional_code": None,
        "description": name,
        "lat": float(s["stop_lat"]),
        "lon": float(s["stop_lon"]),
    })

print(f"  Marmaray: {len(marmaray_stations)} stations")

# ---------------------------------------------------------------------------
# 8. Metrobüs  (Beylikdüzü – Söğütlüçeşme, OSM 34G route relation 14041331)
# ---------------------------------------------------------------------------

print("Fetching Metrobüs from OSM...")
time.sleep(2)
mb_data = overpass("[out:json][timeout:20];rel(14041331);node(r:\"stop\");out body;")
mb_nodes = mb_data.get("elements", [])

# Sort west to east by longitude
mb_nodes_sorted = sorted(mb_nodes, key=lambda n: n["lon"])

metrobus_stations = []
for order, node in enumerate(mb_nodes_sorted, start=1):
    name = node.get("tags", {}).get("name", f"Metrobüs {order}")
    metrobus_stations.append({
        "id": 1600 + order,
        "name": name,
        "line": "Metrobüs",
        "line_id": 27,
        "order": order,
        "functional_code": None,
        "description": name,
        "lat": node["lat"],
        "lon": node["lon"],
    })

print(f"  Metrobüs: {len(metrobus_stations)} stations")

# ---------------------------------------------------------------------------
# Merge all stations
# ---------------------------------------------------------------------------

all_stations = (
    metro_stations
    + m11_stations
    + t2_stations
    + f2_stations
    + f3_stations
    + t6_stations
    + marmaray_stations
    + metrobus_stations
)

print(f"\nTotal stations: {len(all_stations)}")

# ---------------------------------------------------------------------------
# Transfer detection  (coordinate proximity, 275 m threshold)
# ---------------------------------------------------------------------------

transfer_map = defaultdict(set)

for i, s1 in enumerate(all_stations):
    for j, s2 in enumerate(all_stations):
        if i >= j:
            continue
        if s1["line"] == s2["line"]:
            continue
        dist = haversine(s1["lat"], s1["lon"], s2["lat"], s2["lon"])
        if dist <= PROXIMITY_METERS:
            transfer_map[s1["id"]].add(s2["line"])
            transfer_map[s2["id"]].add(s1["line"])

transfer_count = sum(1 for s in all_stations if transfer_map[s["id"]])
print(f"Transfer stations: {transfer_count}")

print("\n=== Transfer Stations ===")
for s in all_stations:
    if transfer_map[s["id"]]:
        lines = sorted(transfer_map[s["id"]])
        print(f"  {s['name']} ({s['line']}) -> {lines}")

# ---------------------------------------------------------------------------
# Build GeoJSON
# ---------------------------------------------------------------------------

features = []
for s in all_stations:
    is_transfer = bool(transfer_map[s["id"]])
    transfer_lines = sorted(transfer_map[s["id"]]) if is_transfer else []

    features.append({
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [s["lon"], s["lat"]],
        },
        "properties": {
            "id": s["id"],
            "name": s["name"],
            "line": s["line"],
            "line_id": s["line_id"],
            "order": s["order"],
            "functional_code": s["functional_code"],
            "description": s["description"],
            "is_transfer": is_transfer,
            "transfer_lines": transfer_lines,
        },
    })

geojson = {"type": "FeatureCollection", "features": features}

output_path = "istanbul_metro_stations.geojson"
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, indent=2)

print(f"\nGeoJSON saved: {output_path}")
print(f"Total features: {len(features)}")
lines_in_output = sorted(set(f["properties"]["line"] for f in features))
print(f"Lines ({len(lines_in_output)}): {lines_in_output}")
