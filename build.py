import io, json, os, re, sys, time
import requests
from PIL import Image, ImageDraw, ImageFont

API = "https://apis.justwatch.com/graphql"
BASE = os.environ.get("BASE_URL", "http://localhost").rstrip("/")
OUT, FONT = "public", os.environ.get("FONT", "Poppins-Bold.ttf")
# id, naam, land, mogelijke namen bij JustWatch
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
PACKAGES = "query($country: Country!){packages(country:$country,platform:WEB){shortName clearName}}"
TITLES = """query($country: Country!, $filter: TitleFilter){
 popularTitles(country:$country, filter:$filter, sortBy:TRENDING, first:25){
  edges{node{content(country:$country, language:"nl"){title posterUrl externalIds{imdbId}}}}}}"""

def gql(query, variables):
    for attempt in range(3):
        r = requests.post(API, json={"query": query, "variables": variables}, timeout=30)
        if r.ok and not r.json().get("errors"):
            return r.json()["data"]
        print(r.status_code, r.text[:300]); time.sleep(10)
    sys.exit("JustWatch gaf een fout; de oude lijsten blijven staan.")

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
    os.makedirs(f"{OUT}/posters", exist_ok=True)
    packages, catalogs = {}, []
    for key, name, country, wanted in LISTS:
        flt = {}
        if wanted:
            if country not in packages:
                found = gql(PACKAGES, {"country": country})["packages"]
                packages[country] = {p["clearName"].lower(): p["shortName"] for p in found}
            code = next((packages[country][w.lower()] for w in wanted if w.lower() in packages[country]), None)
            if not code:
                print(f"NIET GEVONDEN: {name}. Beschikbaar:", sorted(packages[country])); continue
            flt["packages"] = [code]
        for stype, jtype, label in (("movie","MOVIE","Films"), ("series","SHOW","Series")):
            data = gql(TITLES, {"country": country, "filter": {**flt, "objectTypes": [jtype]}})
            metas = []
            for edge in data["popularTitles"]["edges"]:
                c = edge["node"]["content"]
                imdb = (c.get("externalIds") or {}).get("imdbId")
                if not imdb or not c.get("posterUrl"): continue
                url = "https://images.justwatch.com" + c["posterUrl"].replace("{profile}","s592").replace("{format}","jpg")
                r = requests.get(url, timeout=30)
                if not r.ok: continue
                rank = len(metas) + 1
                file = f"posters/{rank}-{imdb}.png"
                compose(Image.open(io.BytesIO(r.content)), rank).save(f"{OUT}/{file}")
                metas.append({"id": imdb, "type": stype, "name": c["title"], "poster": f"{BASE}/{file}"})
                if rank == 10: break
            cid = f"top10-{key}"
            write(f"{OUT}/catalog/{stype}/{cid}.json", {"metas": metas})
            catalogs.append({"type": stype, "id": cid, "name": f"Top 10 {name} - {label}"})
            print(name, label, len(metas))
    write(f"{OUT}/manifest.json", {"id": "nl.top10.addon", "version": "1.0.0", "name": "Top 10 NL",
        "description": "Dagelijkse top 10's (bron: JustWatch)", "resources": ["catalog"],
        "types": ["movie","series"], "idPrefixes": ["tt"], "catalogs": catalogs})

if __name__ == "__main__":
    main()
