# Reads lists.json, looks everything up on TMDB, and writes the Stremio add-on files.
import json, os, re, urllib.parse, urllib.request

KEY = os.environ["TMDB_KEY"]
POSTER = "https://image.tmdb.org/t/p/w342"
SKIP_GENRES = {10763, 10764, 10766, 10767}  # news, reality, soap, talk shows
PER_ROW = 20


def tmdb(path, **params):
    params["api_key"] = KEY
    joiner = "&" if "?" in path else "?"
    url = f"https://api.themoviedb.org/3/{path}{joiner}{urllib.parse.urlencode(params)}"
    return json.load(urllib.request.urlopen(url))


def find_title(text, kind):
    # "Dune (2021)" -> search "Dune" from 2021
    match = re.match(r"(.*?)\s*\((\d{4})\)$", text)
    params = {"query": match[1] if match else text}
    if match:
        params["year" if kind == "movie" else "first_air_date_year"] = match[2]
    results = tmdb(f"search/{kind}", **params)["results"]
    if not results:
        print("Not found:", text)
    return results[:1]


def to_meta(item, kind, stremio_type):
    if not item.get("poster_path") or SKIP_GENRES & set(item.get("genre_ids", [])):
        return None
    imdb_id = tmdb(f"{kind}/{item['id']}/external_ids").get("imdb_id")
    if not imdb_id:
        return None
    date = item.get("release_date") or item.get("first_air_date") or ""
    return {"id": imdb_id, "type": stremio_type, "name": item.get("title") or item.get("name"),
            "poster": POSTER + item["poster_path"], "releaseInfo": date[:4]}


config = json.load(open("lists.json"))
catalogs = []

for row in config["rows"]:
    kind = "movie" if row["type"] == "movie" else "tv"
    if "tmdb" in row:
        items = tmdb(row["tmdb"])["results"]
    else:
        items = [hit for title in row["titles"] for hit in find_title(title, kind)]

    metas, seen = [], set()
    for item in items:
        meta = to_meta(item, kind, row["type"])
        if meta and meta["id"] not in seen:
            seen.add(meta["id"])
            metas.append(meta)
        if len(metas) == PER_ROW:
            break

    os.makedirs(f"catalog/{row['type']}", exist_ok=True)
    json.dump({"metas": metas}, open(f"catalog/{row['type']}/{row['id']}.json", "w"), indent=1)
    catalogs.append({"type": row["type"], "id": row["id"], "name": row["name"]})
    print(f"{row['name']} ({row['type']}): {len(metas)} titles")

manifest = {
    "id": "com.salmaan.catalog",
    "version": "2.0.0",
    "name": config["name"],
    "description": "Custom rows. Data from TMDB (not endorsed or certified by TMDB).",
    "resources": ["catalog"],
    "types": ["movie", "series"],
    "idPrefixes": ["tt"],
    "catalogs": catalogs,
}
json.dump(manifest, open("manifest.json", "w"), indent=2)
