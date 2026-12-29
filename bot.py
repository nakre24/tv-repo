import json
import urllib.request
import urllib.parse
import re

items = []

# 1. CANLI TV MODÜLÜ (Türkiye IPTV Listesi)
try:
    M3U_URL = "https://iptv-org.github.io/iptv/countries/tr.m3u"
    req = urllib.request.Request(M3U_URL, headers={'User-Agent': 'Mozilla/5.0'})
    html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', errors='ignore')
    lines = html.splitlines()

    for i in range(len(lines)):
        if lines[i].startswith("#EXTINF"):
            title = lines[i].split(",")[-1].strip()
            logo_match = re.search(r'tvg-logo="([^"]+)"', lines[i])
            group_match = re.search(r'group-title="([^"]+)"', lines[i])
            poster = logo_match.group(1) if logo_match else ""
            category = group_match.group(1).split(";")[0] if group_match else "Genel"

            if i + 1 < len(lines) and lines[i+1].startswith("http"):
                items.append({
                    "title": title,
                    "poster": poster,
                    "type": "tv",
                    "category": category,
                    "streamUrl": lines[i+1].strip()
                })
except Exception as e:
    print("TV hatasi:", e)

# 2. FİLMLER VE DİZİLER MODÜLÜ (Internet Archive Açık Arşiv API)
def fetch_archive(query, content_type, category_name, limit=25):
    try:
        q = urllib.parse.quote(query)
        api_url = f"https://archive.org/advancedsearch.php?q={q}&fl[]=identifier,title&sort[]=downloads+desc&rows={limit}&page=1&output=json"
        req = urllib.request.Request(api_url, headers={'User-Agent': 'Mozilla/5.0'})
        res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode('utf-8'))
        docs = res.get("response", {}).get("docs", [])

        for doc in docs:
            ident = doc.get("identifier")
            title = doc.get("title", ident)
            if isinstance(title, list):
                title = title[0]
            if not ident:
                continue

            # Oynatılabilir MP4 dosyasını otomatik bul
            meta_url = f"https://archive.org/metadata/{ident}/files"
            m_req = urllib.request.Request(meta_url, headers={'User-Agent': 'Mozilla/5.0'})
            m_res = json.loads(urllib.request.urlopen(m_req, timeout=10).read().decode('utf-8'))
            mp4_file = None
            for f in m_res.get("result", []):
                name = f.get("name", "")
                if name.endswith(".mp4") and not name.endswith("_512kb.mp4"):
                    mp4_file = name
                    break
            if not mp4_file:
                for f in m_res.get("result", []):
                    if f.get("name", "").endswith(".mp4"):
                        mp4_file = f.get("name")
                        break

            if mp4_file:
                encoded_file = urllib.parse.quote(mp4_file)
                items.append({
                    "title": str(title)[:60],
                    "poster": f"https://archive.org/services/img/{ident}",
                    "type": content_type,
                    "category": category_name,
                    "streamUrl": f"https://archive.org/download/{ident}/{encoded_file}"
                })
    except Exception as e:
        print("Arsiv hatasi:", e)

# Filmleri ve Dizileri Çek
fetch_archive("collection:feature_films AND mediatype:movies", "movie", "Klasik Sinema", 25)
fetch_archive("collection:classic_tv AND mediatype:movies", "series", "Klasik Diziler", 20)

repo_data = {
    "name": "EG Otomatik TV, Film & Dizi Reposu",
    "items": items
}

with open("repo.json", "w", encoding="utf-8") as f:
    json.dump(repo_data, f, ensure_ascii=False, indent=2)

print(f"Toplam {len(items)} icerik eklendi.")
