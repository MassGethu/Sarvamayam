"""The read-only website: which saved results it shows. Off in the normal app (settings.CANOPY_DEMO is None)."""
from __future__ import annotations

from dataclasses import dataclass, field

from django.conf import settings


@dataclass(frozen=True)
class Demo:
    """What scripts/build_site.py puts online."""

    unit_ids: frozenset[str]  # detections that get a page of their own
    examples: list[dict] = field(default_factory=list)  # key, url, thumb, title, kind, truth
    first_case: str = ""  # the query of the map to open first
    credits: dict[str, dict] = field(default_factory=dict)  # file_sha1 -> author, license, license_url, source_url

    def credit(self, obs: dict) -> dict | None:
        return self.credits.get(obs.get("file_sha1"))

    def truth(self, *keys: str) -> str | None:
        """What an example really shows. Its key is the id of its upload or of its detection."""
        return next((e["truth"] for e in self.examples if e["key"] in keys), None)


def context(request) -> dict:
    return {"demo": settings.CANOPY_DEMO}
