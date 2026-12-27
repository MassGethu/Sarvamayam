"""Turn the app and its saved results into a read-only website of plain files.

    .venv-core/bin/python -m scripts.build_site --results <folder with artifacts/ and data/> --out site

It opens every page the way a browser would, follows the links it finds and writes what comes back.
Links to anything that is not published lose their address. No model runs, here or on the website.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import os
import re
import shutil
import sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urljoin, urlsplit

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "app")]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "canopyweb.settings")

import pandas as pd  # noqa: E402

DATASET = "nilgiris_v1"
FIRST_CASE = "?space=bioclip&case=bioclip-019"  # the wild dogs it grouped by itself
PER_CATEGORY = 16  # detections picked at random per category and kind, besides those the map needs
# Test files only. "upload" was checked through the app's upload page, "unit" is a detection in the dataset.
EXAMPLES = [
    {"upload": "687bee9015b9", "title": "Big cat", "kind": "Photo",
     "truth": "A tiger. Canopy was taught tigers, but never saw this photo in training."},
    {"upload": "920ddf72e653", "title": "Reddish animal", "kind": "Photo",
     "truth": "A wild dog (dhole). We kept this species out of training on purpose."},
    {"upload": "2359c13ad1c9", "title": "Something at night", "kind": "Photo",
     "truth": "A sloth bear. Canopy was taught sloth bears, but never saw this photo in training."},
    {"upload": "8204b7202500", "title": "Bird call", "kind": "Sound",
     "truth": "A white-throated kingfisher. Canopy was taught this bird, but never heard this recording in training."},
    {"upload": "99720d5d22f0", "title": "Whirring", "kind": "Sound", "truth": "A helicopter."},
    {"unit": "316079384651af4a_a0003", "title": "Garden bird", "kind": "Sound, and a hard one",
     "truth": "Canopy got this wrong. It is a red-vented bulbul (Pycnonotus cafer), which it was never taught. "
              "It mistook it for a close relative it does know, the red-whiskered bulbul."},
]
ATTRIBUTE = re.compile(r'\b(href|src|data-clip)="([^"]*)"')
UNIT_URL = re.compile(r'"unitUrl": "([^"]*)"')
MP3_RATES = {8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000}


def read_credits(raw: Path) -> dict[str, dict]:
    """Author, licence and source of every file, by the file's name inside the dataset."""
    found = {}
    for table, author, source in (("photos", "author", "occurrence_url"), ("audio", "recordist", "source_url"),
                                  ("noise", "author", "original_url")):
        for row in pd.read_csv(raw / f"{table}.csv").to_dict("records"):
            found[row["filename"]] = {"author": html.unescape(row[author]), "source_url": row[source], **licence(row["license"])}
    return found


def licence(text: str) -> dict:
    """A short name and a link for a Creative Commons licence, however the source wrote it."""
    if "publicdomain/zero" in text:
        return {"license": "CC0 1.0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/"}
    match = re.search(r"licenses/([a-z-]+)/(\d\.\d)", text) or re.fullmatch(r"cc-([a-z-]+?)-(\d\.\d)", text.lower())
    if not match or "nd" in match[1].split("-"):
        raise SystemExit(f"This licence does not clearly allow a cropped or cut copy: {text!r}")
    return {"license": f"CC {match[1].upper()} {match[2]}",
            "license_url": f"https://creativecommons.org/licenses/{match[1]}/{match[2]}/"}


def choose_units(data, extra: set[str]) -> frozenset[str]:
    """The examples of every case on the map, plus a few of each category chosen at random, not by score."""
    chosen = {u for case in data.file("cases.json") or [] for u in case["representatives"]} | extra
    units = data.units().sort_values("unit_id")
    for _, group in units.groupby(["category", "unit_type"]):
        chosen |= set(group.sample(min(PER_CATEGORY, len(group)), random_state=42)["unit_id"])
    return frozenset(chosen)


def page_key(url: str) -> str:
    """One address without a query for each page: ``map/?space=a&case=b`` becomes ``map/a/b/``."""
    parts = urlsplit(url)
    query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
    path = unquote(parts.path)
    if re.fullmatch(r"/[^/]+/upload/", path):
        return "/"
    if show := query.get("show"):
        path = path.replace("/inspector/", f"/inspector/{show.lower()}/", 1)
    for name in ("space", "case", "species", "region", "sort"):
        if name in query:
            path += re.sub(r"[^\w.-]+", "-", query[name]) + "/"
    return path


class Site:
    """Follows links from the first page and keeps what it has written."""

    def __init__(self, client, out: Path, dataset: str, unit_ids: frozenset[str], uploads: set[str]):
        self.client, self.out, self.dataset = client, out, dataset
        self.unit_ids, self.uploads = unit_ids, uploads
        self.pages: dict[str, str] = {}  # page key -> the address to ask the app for
        self.media: dict[str, str] = {}  # media address -> written file
        self.shown: set[tuple[str, str]] = set()  # (dataset id, unit id) of every published picture or sound
        self.waiting: deque[str] = deque()
        self.workers = ThreadPoolExecutor(max_workers=4)
        self.copies: list = []  # pictures and sounds still being converted

    def allowed(self, url: str) -> bool:
        path = unquote(urlsplit(url).path)
        if path in ("/", "/credits/") or path.startswith("/ghost/"):
            return True
        dataset, _, rest = path.strip("/").partition("/")
        if dataset not in {self.dataset, *self.uploads}:
            return False
        page, _, unit = rest.partition("/")
        if page != "inspector" or not unit:
            return page in ("", "map", "evaluation", "inspector", "upload")
        return dataset in self.uploads or unit in self.unit_ids

    def add(self, url: str) -> str:
        key = page_key(url)
        if key not in self.pages:
            self.pages[key] = url
            self.waiting.append(key)
        return key

    def fetch(self, url: str):
        reply = self.client.get(url, follow=True)
        if reply.status_code != 200:
            raise SystemExit(f"{url} answered {reply.status_code}")
        return reply

    def save_media(self, url: str) -> str:
        """Write a picture or sound once, small enough for the web, and return its file."""
        if url not in self.media:
            reply = self.fetch(url)
            kind = "mp3" if reply["Content-Type"].startswith("audio/") else "webp"
            name = f"media/{hashlib.sha1(reply.content).hexdigest()[:16]}.{kind}"
            if name not in self.media.values():
                self.copies.append(self.workers.submit(save_web_copy, reply.content, self.out / name))
            self.media[url] = name
            dataset, _, unit = unquote(url).strip("/").partition("/media/")
            self.shown.add((dataset, unit.partition("/")[2].partition(".")[0]))
        return self.media[url]

    def link(self, url: str, page: str, back: str) -> str | None:
        """The address to write for one the app gave, or None if it leads nowhere on the website."""
        if urlsplit(url).scheme or not url or url.startswith("#"):
            return url
        full = urljoin(page, url)
        path = urlsplit(full).path
        if path.startswith("/static/"):
            return back + path[1:]
        if "/media/" in path:
            return back + self.save_media(path)
        if not self.allowed(full):
            return None
        fragment = urlsplit(full).fragment
        return back + quote(self.add(full)[1:]) + (f"#{fragment}" if fragment else "") or "./"

    def write(self, key: str, text: str, page: str) -> None:
        back = "../" * key.count("/", 1)

        def attribute(match):
            address = self.link(html.unescape(match[2]), page, back)
            return "" if address is None else f'{match[1]}="{html.escape(address)}"'

        text = ATTRIBUTE.sub(attribute, text)
        text = UNIT_URL.sub(lambda m: f'"unitUrl": "{back}{m[1][1:]}"', text)
        target = self.out / key[1:] / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def crawl(self) -> None:
        while self.waiting:
            key = self.waiting.popleft()
            if key == "/credits/":
                continue  # last, once we know which files are shown
            url = self.pages[key]
            reply = self.fetch(url)
            asked = reply.redirect_chain[-1][0] if reply.redirect_chain else url
            self.write(key, reply.content.decode(), asked)


def save_web_copy(body: bytes, target: Path) -> None:
    """Write a WebP picture or an MP3 sound."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix == ".mp3":
        import soundfile as sf

        signal, rate = sf.read(io.BytesIO(body), dtype="float32")
        if rate not in MP3_RATES:
            import librosa

            signal, rate = librosa.resample(signal, orig_sr=rate, target_sr=48000), 48000
        sf.write(target, signal, rate, format="MP3")
        return
    from PIL import Image

    image = Image.open(io.BytesIO(body))
    image.thumbnail((1400, 1400))
    image.save(target, "WEBP", quality=80)


@contextmanager
def results_kept_in_memory():
    """The results do not change during a build, so read each dataset once instead of once per page."""
    from explorer import store

    opened, units = store.open_dataset, store.Dataset.units
    tables = {}

    def units_once(data):
        if data.id not in tables:
            tables[data.id] = units(data)
        return tables[data.id].copy()  # callers may add columns

    store.open_dataset, store.Dataset.units = lru_cache(maxsize=None)(opened), units_once
    try:
        yield
    finally:
        store.open_dataset, store.Dataset.units = opened, units


def credits_used(site: Site, credits: dict[str, dict]) -> list[dict]:
    """One row per published file. A file we cannot credit stops the build."""
    from explorer import store

    used = {}
    for dataset_id, unit_id in sorted(site.shown):
        data = store.open_dataset(dataset_id)
        sha1 = data.observation(data.unit(unit_id)["obs_id"])["file_sha1"]
        if sha1 not in credits:
            raise SystemExit(f"No credit for a published file: {dataset_id} {unit_id}")
        used[sha1] = credits[sha1]
    return sorted(used.values(), key=lambda c: (c["label"], c["file"]))


def build(out: Path, dataset: str, examples: list[dict], by_name: dict[str, dict], first_case: str = "") -> dict:
    """Write the website for one dataset. Django must be set up and pointed at the results."""
    from django.conf import settings
    from django.contrib.staticfiles.finders import get_finders
    from django.template.loader import render_to_string
    from django.test import Client, override_settings
    from django.urls import reverse
    from explorer import store, uploads
    from explorer.demo import Demo

    if out.exists() and any(out.iterdir()) and not (out / ".nojekyll").exists():
        raise SystemExit(f"{out} is not empty and is not a website built by this script")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (out / ".nojekyll").touch()

    data = store.open_dataset(dataset)
    observations = data.file("observations.parquet")
    credits = {o["file_sha1"]: {**by_name[o["rel_path"]], "file": Path(o["rel_path"]).name, "label": o["label"] or ""}
               for o in store.records(observations) if o["rel_path"] in by_name}
    shown = []
    for example in examples:
        if "upload" in example:
            key = f"{dataset}~{example['upload']}"
            unit = uploads.headline(store.open_dataset(key))
            where = key
        else:
            key = unit = example["unit"]
            where = dataset
        shown.append({**example, "key": key, "url": reverse("unit", args=[where, unit]),
                      "thumb": reverse("photo" if example["kind"] == "Photo" else "thumb", args=[where, unit])})
    unit_ids = choose_units(data, {e["unit"] for e in examples if "unit" in e})
    demo = Demo(unit_ids, shown, first_case, credits)
    with override_settings(CANOPY_DEMO=demo, ALLOWED_HOSTS=["testserver"]), results_kept_in_memory():
        site = Site(Client(), out, dataset, unit_ids, {e["key"] for e in shown if "upload" in e})
        site.pages["/"] = reverse("upload", args=[dataset])
        site.waiting.append("/")
        site.crawl()
        used = credits_used(site, credits)
        page = render_to_string("explorer/credits.html", {"data": data, "page": "credits", "demo": demo, "used": used})
        site.write("/credits/", page, "/credits/")
        site.crawl()
        for copy in site.copies:
            copy.result()  # raises if a file could not be converted
    for finder in get_finders():
        for path, storage in finder.list([]):
            target = out / settings.STATIC_URL.strip("/") / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with storage.open(path) as source:
                target.write_bytes(source.read())
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    return {"pages": len(site.pages), "media": len(set(site.media.values())), "credited_files": len(used),
            "megabytes": round(size / 1e6, 1)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--results", type=Path, default=REPO, help="folder that holds artifacts/ and data/")
    parser.add_argument("--out", type=Path, default=REPO / "site")
    args = parser.parse_args()
    results = args.results.resolve()

    import django
    from django.test import override_settings

    django.setup()
    from django.db import connection

    connection.settings_dict["NAME"] = ":memory:"  # a person's saved decisions are not published
    from django.core.management import call_command

    call_command("migrate", verbosity=0)
    with override_settings(CANOPY_REPO=results, CANOPY_ARTIFACTS=results / "artifacts"):
        print(json.dumps(build(args.out.resolve(), DATASET, EXAMPLES, read_credits(results / "data/raw/nilgiris"), FIRST_CASE)))


if __name__ == "__main__":
    main()
