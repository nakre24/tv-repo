import json
import urllib.request
import urllib.parse
import re
import os
import gzip
import io
import zipfile

os.makedirs("subs", exist_ok=True)
items = []

SUBDL_API_KEY = os.getenv("SUBDL_API_KEY", "").strip()

# 1. CANLI TV MODÜLÜ
try:
    M3U_URL = "https://iptv-org.github.io/iptv/countries/tr.m3u"
    req = urllib.request.Request(M3U_URL, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
    lines = html.splitlines()

    for i in range(len(lines)):
        if lines[i].startswith("#EXTINF"):
            title = lines[i].split(",")[-1].strip()
            logo_match = re.search(r'tvg-logo="([^"]+)"', lines[i])
            group_match = re.search(r'group-title="([^"]+)"', lines[i])
            poster = logo_match.group(1) if logo_match else ""
            category = group_match.group(1).split(";")[0] if group_match else "Genel"

            if i + 1 < len(lines) and lines[i + 1].startswith("http"):
                items.append({
                    "title": title,
                    "poster": poster,
                    "type": "tv",
                    "category": category,
                    "streamUrl": lines[i + 1].strip()
                })
except Exception as e:
    print("TV hatasi:", e)


def _extract_srt_from_bytes(raw_bytes):
    if raw_bytes[:2] == b"\x1f\x8b":
        return gzip.decompress(raw_bytes).decode("utf-8", errors="ignore")

    if raw_bytes[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            for name in zf.namelist():
                if name.lower().endswith(".srt"):
                    return zf.read(name).decode("utf-8", errors="ignore")

    return raw_bytes.decode("utf-8", errors="ignore")


# OTOMATİK TÜRKÇE ALTYAZI BULUCU (SubDL API -> subs/{ident}.srt)
def find_turkish_sub(title, ident, content_type="movie"):
    sub_path = f"subs/{ident}.srt"
    raw_url = f"https://raw.githubusercontent.com/nakre24/tv-repo/main/{sub_path}"

    # Daha önce indirilmişse tekrar API'ye gitme
    if os.path.exists(sub_path) and os.path.getsize(sub_path) > 0:
        return raw_url

    if not SUBDL_API_KEY:
        return ""

    clean_title = re.sub(r"\(.*?\)|\[.*?\]", "", str(title)).strip()
    if not clean_title:
        return ""

    try:
        params = urllib.parse.urlencode({
            "api_key": SUBDL_API_KEY,
            "film_name": clean_title,
            "type": "tv" if content_type == "series" else "movie",
            "languages": "TR",
            "subs_per_page": 1
        })
        api_url = f"https://api.subdl.com/api/v1/subtitles?{params}"
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))

        subs = res.get("subtitles") or []
        if not subs:
            return ""

        dl_path = subs[0].get("url") or ""
        if not dl_path:
            return ""

        dl_url = dl_path if dl_path.startswith("http") else f"https://dl.subdl.com{dl_path}"
        sub_req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
        raw_bytes = urllib.request.urlopen(sub_req, timeout=15).read()
        srt_text = _extract_srt_from_bytes(raw_bytes)

        if "-->" in srt_text:
            with open(sub_path, "w", encoding="utf-8") as sf:
                sf.write(srt_text)
            return raw_url
    except Exception as e:
        print(f"Altyazi hatasi ({ident}):", e)

    return ""


# 2. FİLMLER VE DİZİLER MODÜLÜ
def fetch_archive(query, content_type, category_name, limit=20):
    try:
        q = urllib.parse.quote(query)
        api_url = (
            f"https://archive.org/advancedsearch.php?q={q}"
            f"&fl[]=identifier,title&sort[]=downloads+desc&rows={limit}&page=1&output=json"
        )
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        docs = res.get("response", {}).get("docs", [])

        for doc in docs:
            ident = doc.get("identifier")
            title = doc.get("title", ident)
            if isinstance(title, list):
                title = title[0]
            if not ident:
                continue

            meta_url = f"https://archive.org/metadata/{ident}/files"
            m_req = urllib.request.Request(meta_url, headers={"User-Agent": "Mozilla/5.0"})
            m_res = json.loads(urllib.request.urlopen(m_req, timeout=10).read().decode("utf-8"))
            mp4_file = None
            for f in m_res.get("result", []):
                name = f.get("name", "")
                if name.endswith(".mp4") and not name.endswith("_512kb.mp4"):
                    mp4_file = name
                    break

            if mp4_file:
                encoded_file = urllib.parse.quote(mp4_file)
                sub_link = find_turkish_sub(title, ident, content_type)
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
