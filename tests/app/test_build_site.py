"""The read-only website: every link works, nothing needs a server, and every published file is credited."""
import html
import re
from urllib.parse import unquote, urlsplit

import pytest

from explorer import store
from scripts import build_site


def _credits(data):
    credit = {"author": "A. Person", "source_url": "https://example.org/1", **build_site.licence("CC-BY-NC-3.0")}
    return {o["rel_path"]: credit for o in store.records(data.file("observations.parquet"))}


def test_site_has_no_dead_links_or_forms(client, tmp_path):
    data = store.open_dataset("demo")
    unit = data.units().iloc[0]["unit_id"]
    out = tmp_path / "site"
    example = {"unit": unit, "title": "Example", "kind": "Sound", "truth": "Really a cat."}
    result = build_site.build(out, "demo", [example], _credits(data))

    assert result["media"] and result["credited_files"]
    assert "Really a cat." in (out / f"demo/inspector/{unit}/index.html").read_text()
    assert "A. Person" in (out / "credits/index.html").read_text()
    for page in out.rglob("index.html"):
        text = page.read_text()
        assert "<form" not in text and "csrf" not in text
        for _, value in build_site.ATTRIBUTE.findall(text):
            parts = urlsplit(html.unescape(value))
            if parts.scheme or not parts.path:
                continue
            assert not parts.path.startswith("/"), f"{page}: {value} breaks when the site lives in a subfolder"
            target = (page.parent / unquote(parts.path)).resolve()
            assert (target / "index.html" if target.is_dir() else target).is_file(), f"{page}: {value}"


def test_a_file_without_a_credit_stops_the_build(client, tmp_path):
    with pytest.raises(SystemExit, match="No credit"):
        build_site.build(tmp_path / "site", "demo", [], {})


def test_an_unrelated_folder_is_never_replaced(client, tmp_path):
    (tmp_path / "keep.txt").write_text("mine")
    with pytest.raises(SystemExit, match="not a website"):
        build_site.build(tmp_path, "demo", [], {})
    assert (tmp_path / "keep.txt").read_text() == "mine"


@pytest.mark.parametrize("text, name", [
    ("http://creativecommons.org/licenses/by-nc/4.0/", "CC BY-NC 4.0"),
    ("http://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0"),
    ("CC-BY-NC-3.0", "CC BY-NC 3.0"),
])
def test_licence_names(text, name):
    assert build_site.licence(text)["license"] == name


@pytest.mark.parametrize("text", ["https://creativecommons.org/licenses/by-nc-nd/4.0/", "All rights reserved"])
def test_licences_that_forbid_changed_copies_are_refused(text):
    with pytest.raises(SystemExit):
        build_site.licence(text)


def test_the_normal_app_has_no_demo_parts(client):
    page = client.get("/demo/map/").content.decode()
    assert 'class="decide"' in page and "saved results from the real models" not in page
