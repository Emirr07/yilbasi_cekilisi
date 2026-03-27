import json
import urllib.request

url = "https://api.ibb.gov.tr/MetroIstanbul/api/MetroMobile/V2/GetStations"

req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=30) as response:
    raw = json.loads(response.read().decode("utf-8"))

stations = raw["Data"]

# Print all stations grouped by line
from collections import defaultdict
by_line = defaultdict(list)
for s in stations:
    by_line[s["LineName"]].append(s["Name"])

for line, names in sorted(by_line.items()):
    print(f"{line}: {names}")
