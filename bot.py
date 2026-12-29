import json
import urllib.request
import urllib.parse
import re
import os
import gzip

os.makedirs("subs", exist_ok=True)
items = []

# 1. CANLI TV MODÜLÜ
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

# OTOMATİK TÜRKÇE ALTYAZI BULUCU (GitHub Sunucusundan CORS Engeli Olmadan)
def find_turkish_sub(title, ident):
    clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', str(title)).strip()
    if not clean_title:
        return ""
    try:
        q = urllib.parse.quote(clean_title)
        api_url = f"https://rest.opensubtitles.org/search/query-{q}/sublanguageid-tur"
        req = urllib.request.Request(api_url, headers={'User-Agent': 'TemporaryUserAgent'})
        res = json.loads(urllib.request.urlopen(req, timeout=8).read().decode('utf-8'))
        if res and len(res) > 0 and res[0].get("SubDownloadLink"):
            dl_url = res[0]["SubDownloadLink"]
            sub_req = urllib.request.Request(dl_url, headers={'User-Agent': 'TemporaryUserAgent'})
            raw_bytes = urllib.request.urlopen(sub_req, timeout=8).read()
            if dl_url.endswith(".gz"):
                srt_text = gzip.decompress(raw_bytes).decode('utf-8', errors='ignore')
            else:
                srt_text = raw_bytes.decode('utf-8', errors='ignore')
            if "-->" in srt_text:
                sub_path = f"subs/{ident}.srt"
                with open(sub_path, "w", encoding="utf-8") as sf:
                    sf.write(srt_text)
                return f"https://raw.githubusercontent.com/nakre24/tv-repo/main/{sub_path}"
    except Exception:
        pass
    return ""

# 2. FİLMLER VE DİZİLER MODÜLÜ
def fetch_archive(query, content_type, category_name, limit=20):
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

            meta_url = f"https://archive.org/metadata/{ident}/files"
            m_req = urllib.request.Request(meta_url, headers={'User-Agent': 'Mozilla/5.0'})
            m_res = json.loads(urllib.request.urlopen(m_req, timeout=10).read().decode('utf-8'))
            mp4_file = None
            for f in m_res.get("result", []):
                name = f.get("name", "")
                if name.endswith(".mp4") and not name.endswith("_512kb.mp4"):
                    mp4_file = name
                    break

            if mp4_file:
                encoded_file = urllib.parse.quote(mp4_file)
                sub_link = find_turkish_sub(title, ident)
                items.append({
                    "title": str(title)[:60],
                    "poster": f"https://archive.org/services/img/{ident}",
                    "type": content_type,
                    "category": category_name,
                    "streamUrl": f"https://archive.org/download/{ident}/{encoded_file}",
                    "subtitle": sub_link
                })
    except Exception as e:
        print("Arsiv hatasi:", e)

fetch_archive("collection:feature_films AND mediatype:movies", "movie", "Klasik Sinema", 20)
fetch_archive("collection:classic_tv AND mediatype:movies", "series", "Klasik Diziler", 15)

repo_data = {
    "name": "EG Otomatik TV, Film & Dizi Reposu",
    "items": items
}

with open("repo.json", "w", encoding="utf-8") as f:
    json.dump(repo_data, f, ensure_ascii=False, indent=2)

print(f"Toplam {len(items)} icerik guncellendi.")
