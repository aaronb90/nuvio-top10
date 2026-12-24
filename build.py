import io, json, os, re, sys, time
import requests
from PIL import Image, ImageDraw, ImageFont

API = "https://api.themoviedb.org/3"
KEY = os.environ.get("TMDB_KEY", "").strip()
BASE = os.environ.get("BASE_URL", "http://localhost").rstrip("/")
OUT, FONT = "public", os.environ.get("FONT", "Poppins-Bold.ttf")
# id, naam, land, mogelijke namen bij TMDB
LISTS = [
 ("netflix","Netflix","NL",["Netflix"]),
 ("prime","Prime Video","NL",["Amazon Prime Video"]),
 ("hbo","HBO Max","NL",["HBO Max","Max"]),
 ("apple","Apple TV+","NL",["Apple TV+","Apple TV Plus","Apple TV"]),
 ("skyshowtime","SkyShowtime","NL",["SkyShowtime"]),
 ("disney","Disney+","NL",["Disney Plus","Disney+"]),
 ("viaplay","Viaplay","NL",["Viaplay"]),
 ("hulu","Hulu","US",["Hulu"]),
 ("peacock","Peacock","US",["Peacock Premium","Peacock"]),
 ("starz","Starz","US",["Starz"]),
 ("paramount","Paramount+","US",["Paramount Plus Premium","Paramount Plus","Paramount+"]),
 ("discovery","discovery+","US",["Discovery+","Discovery Plus","discovery+"]),
 ("nl","Populair in Nederland","NL",None),
]
def tmdb(path, **params):
    headers = {}
    if len(KEY) > 40:  # lang "Read Access Token"
        headers["Authorization"] = f"Bearer {KEY}"
    else:              # korte "API Key"
        params["api_key"] = KEY
    for attempt in range(3):
        try:
            r = requests.get(API + path, params=params, headers=headers, timeout=30)
        except requests.RequestException as e:
            print(path, type(e).__name__); time.sleep(5); continue
        if r.ok:
            return r.json()
        print(path, r.status_code, r.text[:300])
        if r.status_code == 401:
            sys.exit("TMDB-sleutel klopt niet.")
        time.sleep(5)
    sys.exit("TMDB gaf een fout; de oude lijsten blijven staan.")

def norm(name):
    return name.lower().replace("+", "plus").replace(" ", "")

def number(n):
    f = ImageFont.truetype(FONT, 520)
    im = Image.new("RGBA", (900, 800))
    ImageDraw.Draw(im).text((30, 30), str(n), font=f, fill="black", stroke_width=11, stroke_fill=(150,150,150))
    im = im.crop(im.getbbox())
    return im.resize((min(int(im.width*360/im.height), 230), 360), Image.LANCZOS)

def compose(poster, n):
    canvas = Image.new("RGBA", (500, 750))
    num = number(n)
    canvas.alpha_composite(num, (max(0, 225-num.width), 660-num.height))
    p = poster.convert("RGBA").resize((320, 480), Image.LANCZOS)
    mask = Image.new("L", p.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,319,479), 14, fill=255)
    canvas.paste(p, (180, 180), mask)
    return canvas

def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

def main():
    if not KEY:
        sys.exit("Geen TMDB_KEY. Voeg die toe als secret in je repo.")
    os.makedirs(f"{OUT}/posters", exist_ok=True)
    providers, catalogs = {}, []
    for key, name, country, wanted in LISTS:
        for stype, kind, label in (("movie","movie","Films"), ("series","tv","Series")):
            params = {"language": "nl-NL", "sort_by": "popularity.desc", "watch_region": country,
                      "with_watch_monetization_types": "flatrate|free|ads|rent|buy"}
            if wanted:
                if (country, kind) not in providers:
                    found = tmdb(f"/watch/providers/{kind}", watch_region=country)["results"]
                    providers[country, kind] = {norm(p["provider_name"]): p["provider_id"] for p in found}
                available = providers[country, kind]
                code = next((available[norm(w)] for w in wanted if norm(w) in available), None)
                if not code:
                    print(f"NIET GEVONDEN: {name} {label}. Beschikbaar:", sorted(available)); continue
                params["with_watch_providers"] = code
                params["with_watch_monetization_types"] = "flatrate|free|ads"
            metas = []
            for item in tmdb(f"/discover/{kind}", **params)["results"]:
                if not item.get("poster_path"): continue
                imdb = tmdb(f"/{kind}/{item['id']}/external_ids").get("imdb_id")
                if not imdb: continue
                r = requests.get("https://image.tmdb.org/t/p/w500" + item["poster_path"], timeout=30)
                if not r.ok: continue
                rank = len(metas) + 1
                file = f"posters/{rank}-{imdb}.png"
                compose(Image.open(io.BytesIO(r.content)), rank).save(f"{OUT}/{file}")
                metas.append({"id": imdb, "type": stype, "name": item.get("title") or item.get("name"), "poster": f"{BASE}/{file}"})
                if rank == 10: break
            cid = f"top10-{key}"
            write(f"{OUT}/catalog/{stype}/{cid}.json", {"metas": metas})
            catalogs.append({"type": stype, "id": cid, "name": f"Top 10 {name} - {label}"})
            print(name, label, len(metas))
    write(f"{OUT}/manifest.json", {"id": "nl.top10.addon", "version": "1.0.0", "name": "Top 10 NL",
        "description": "Dagelijkse top 10's (bron: TMDB)", "resources": ["catalog"],
        "types": ["movie","series"], "idPrefixes": ["tt"], "catalogs": catalogs})

if __name__ == "__main__":
    main()
