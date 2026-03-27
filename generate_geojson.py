import json
import urllib.request
import math
from collections import defaultdict

url = "https://api.ibb.gov.tr/MetroIstanbul/api/MetroMobile/V2/GetStations"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=30) as response:
    raw = json.loads(response.read().decode("utf-8"))

stations = raw["Data"]

# Filter out stations without coordinates
valid_stations = []
for s in stations:
    d = s.get("DetailInfo") or {}
    lat = d.get("Latitude")
    lon = d.get("Longitude")
    if lat and lon:
        try:
            float(lat)
            float(lon)
            valid_stations.append(s)
        except (ValueError, TypeError):
            pass

print(f"Valid stations: {len(valid_stations)}")

# --- Transfer detection ---
# Coordinate proximity only - avoids false positives from same-name stations on different sides of the city
# (e.g. M5 CARSI in Ümraniye vs T3 CARSI in Kadıköy are 7km apart)
PROXIMITY_METERS = 275

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlam = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

# Build transfer map: station id -> set of line names it transfers to
transfer_map = defaultdict(set)  # id -> set of LineName

# Coordinate proximity: stations on different lines within PROXIMITY_METERS
for i, s1 in enumerate(valid_stations):
    d1 = s1["DetailInfo"]
    lat1, lon1 = d1["Latitude"], d1["Longitude"]
    for j, s2 in enumerate(valid_stations):
        if i >= j:
            continue
        if s1["LineName"] == s2["LineName"]:
            continue
        d2 = s2["DetailInfo"]
        lat2, lon2 = d2["Latitude"], d2["Longitude"]
        dist = haversine(lat1, lon1, lat2, lon2)
        if dist <= PROXIMITY_METERS:
            transfer_map[s1["Id"]].add(s2["LineName"])
            transfer_map[s2["Id"]].add(s1["LineName"])

# Show detected transfers for verification
print("\n=== Detected Transfer Stations ===")
for s in valid_stations:
    if transfer_map[s["Id"]]:
        lines = sorted(transfer_map[s["Id"]])
        print(f"  {s['Description']} ({s['LineName']}) -> {lines}")

# --- Build GeoJSON ---
features = []
for s in valid_stations:
    d = s["DetailInfo"]
    lat = float(d["Latitude"])
    lon = float(d["Longitude"])

    is_transfer = len(transfer_map[s["Id"]]) > 0
    transfer_lines = sorted(transfer_map[s["Id"]]) if is_transfer else []

    feature = {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [lon, lat]
        },
        "properties": {
            "id": s["Id"],
            "name": s["Description"],
            "line": s["LineName"],
            "line_id": s["LineId"],
            "order": s["Order"],
            "functional_code": s["FunctionalCode"],
            "description": s["Description"],
            "is_transfer": is_transfer,
            "transfer_lines": transfer_lines
        }
    }
    features.append(feature)

geojson = {
    "type": "FeatureCollection",
    "features": features
}

output_path = "istanbul_metro_stations.geojson"
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, indent=2)

print(f"\nGeoJSON saved to {output_path}")
print(f"Total features: {len(features)}")
print(f"Transfer stations: {sum(1 for s in valid_stations if transfer_map[s['Id']])}")
