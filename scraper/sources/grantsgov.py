"""US Grants.gov: open and forecast US government grants that mention Somalia
(for example US Embassy Mogadishu public diplomacy grants)."""
from __future__ import annotations

import json

from common import SOMALI_PLACES, clean, http_post, iso_date, log

API = "https://api.grants.gov/v1/api/search2"


def fetch(cfg: dict) -> dict:
    notices = []
    for kw in cfg.get("keywords", ["Somalia", "Somaliland", "Mogadishu"]):
        body = json.dumps({"keyword": kw, "oppStatuses": "forecasted|posted", "rows": 100}).encode()
        data = json.loads(http_post(API, body, "application/json").decode("utf-8"))
        for h in (data.get("data") or {}).get("oppHits", []):
            title = clean(h.get("title"))
            agency = clean(h.get("agencyName") or h.get("agency") or h.get("agencyCode"))
            if not SOMALI_PLACES.search(f"{title} {agency} {kw}"):
                continue
            notices.append({
                "source": "Grants.gov", "source_id": str(h.get("id")), "title": title,
                "type": "Call for Proposals" if h.get("oppStatus") == "posted" else "Forecast",
                "published": iso_date(h.get("openDate")), "deadline": iso_date(h.get("closeDate")),
                "deadline_time": "", "organization": agency, "funder": "United States",
                "reference": clean(h.get("number")), "project_ids": [], "project_name": "", "method": "",
                "contact": {}, "url": f"https://www.grants.gov/search-results-detail/{h.get('id')}", "description": "",
            })
    uniq = {n["source_id"]: n for n in notices}
    log(f"  Grants.gov Somalia opportunities: {len(uniq)}")
    return {"projects": [], "notices": list(uniq.values()), "news": []}
