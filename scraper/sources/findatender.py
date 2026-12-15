"""UK Find a Tender (official OCDS API): UK government notices, including FCDO calls,
that mention Somalia or Somali places. Reads everything updated since the last few days
and keeps earlier finds in data/cache_findatender.json."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from common import SOMALI_PLACES, clean, get_json, iso_date, log, remember

API = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"


def _text(rel: dict) -> str:
    t = rel.get("tender") or {}
    lots = " ".join(f"{l.get('title', '')} {l.get('description', '')}" for l in t.get("lots", []) or [])
    places = " ".join(str(a.get("deliveryAddresses") or a.get("deliveryLocation") or "") for a in t.get("items", []) or [])
    return f"{t.get('title', '')} {t.get('description', '')} {lots} {places}"


def fetch(cfg: dict) -> dict:
    since = (datetime.now(timezone.utc) - timedelta(days=int(cfg.get("days", 2)))).strftime("%Y-%m-%dT%H:%M:%S")
    url, params, pages, fresh = API, {"updatedFrom": since, "limit": 100}, 0, []
    while url and pages < int(cfg.get("max_pages", 80)):
        data = get_json(url, params)
        pages += 1
        for rel in data.get("releases", []):
            if not SOMALI_PLACES.search(_text(rel)):
                continue
            t = rel.get("tender") or {}
            buyer = next((p.get("name") for p in rel.get("parties", []) if "buyer" in (p.get("roles") or [])), "")
            award = "award" in (rel.get("tag") or [])
            fresh.append({
                "source": "UK Find a Tender", "source_id": rel.get("id"), "title": clean(t.get("title")),
                "type": "Contract Award" if award else "Invitation to Tender",
                "published": iso_date(rel.get("date")), "deadline": iso_date((t.get("tenderPeriod") or {}).get("endDate")),
                "deadline_time": "", "organization": clean(buyer), "funder": "United Kingdom",
                "reference": rel.get("ocid", ""), "project_ids": [], "project_name": "", "method": clean(t.get("procurementMethodDetails")),
                "contact": {}, "url": f"https://www.find-tender.service.gov.uk/Notice/{rel.get('id')}",
                "description": clean(t.get("description"), 400),
            })
        url, params = (data.get("links") or {}).get("next"), None
    rows = remember("findatender", fresh)
    log(f"  UK Find a Tender: {len(fresh)} new Somalia notices in {pages} pages, {len(rows)} kept")
    return {"projects": [], "notices": rows, "news": []}
