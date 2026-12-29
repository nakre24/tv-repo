import json
import urllib.request
import re

M3U_URL = "https://iptv-org.github.io/iptv/countries/tr.m3u"

req = urllib.request.Request(M3U_URL, headers={'User-Agent': 'Mozilla/5.0'})
html = urllib.request.urlopen(req).read().decode('utf-8', errors='ignore')

items = []
lines = html.splitlines()

for i in range(len(lines)):
    if lines[i].startswith("#EXTINF"):
        title = lines[i].split(",")[-1].strip()
        logo_match = re.search(r'tvg-logo="([^"]+)"', lines[i])
        group_match = re.search(r'group-title="([^"]+)"', lines[i])
        
        poster = logo_match.group(1) if logo_match else ""
        category = group_match.group(1).split(";")[0] if group_match else "Canlı TV"
        
        if i + 1 < len(lines) and lines[i+1].startswith("http"):
            stream_url = lines[i+1].strip()
            items.append({
                "title": title,
                "poster": poster,
                "category": category,
                "streamUrl": stream_url
            })

repo_data = {
    "name": "EG Otomatik TV & Film Reposu",
    "items": items
}

with open("repo.json", "w", encoding="utf-8") as f:
    json.dump(repo_data, f, ensure_ascii=False, indent=2)

print(f"Toplam {len(items)} kanal eklendi.")
