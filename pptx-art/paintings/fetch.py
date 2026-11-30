"""Download lead images of the catalogue's Wikipedia articles (~640px thumbnails)."""
import json
import os
import sys
import time
import urllib.parse
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalog import CATALOG  # noqa: E402

UA = {"User-Agent": "pptart-dataset/0.1 (research; public-domain art thumbnails)"}
OUT = sys.argv[1] if len(sys.argv) > 1 else "paintings/img"


def get(url, tries=5):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as ex:
            if ex.code != 429 or k == tries - 1:
                raise
            time.sleep(10 * (k + 1))


os.makedirs(OUT, exist_ok=True)
meta = {}
for art, artist, title, _ in CATALOG:
    dst = os.path.join(OUT, art.replace("/", "_") + ".jpg")
    if os.path.exists(dst):
        continue
    q = ("https://en.wikipedia.org/w/api.php?action=query&prop=pageimages&piprop=thumbnail&pithumbsize=500"
         "&format=json&redirects=1&titles=" + urllib.parse.quote(art))
    try:
        pages = json.loads(get(q))["query"]["pages"]
        th = list(pages.values())[0]["thumbnail"]["source"]
        open(dst, "wb").write(get(th))
        meta[art] = th
        print("ok  ", title, th[-60:])
    except Exception as ex:
        print("FAIL", title, repr(ex)[:120])
    time.sleep(3)
json.dump(meta, open(os.path.join(OUT, "sources.json"), "w"), indent=1)
