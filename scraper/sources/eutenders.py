"""EU Funding & Tenders portal (search API used by the portal itself): open and forthcoming
EU calls for proposals and tenders that mention Somalia."""
from __future__ import annotations

import json
import uuid

from common import SOMALI_PLACES, clean, http_post, iso_date, log

API = "https://api.tech.ec.europa.eu/search-api/prod/rest/search?apiKey=SEDIA&text={q}&pageSize=100&pageNumber=1"
QUERY = {"bool": {"must": [{"terms": {"type": ["1", "2", "8"]}},              # tenders, grants, cascade calls
                           {"terms": {"status": ["31094501", "31094502"]}}]}}  # forthcoming, open


def _multipart(fields: dict) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="blob"\r\n'
             f"Content-Type: application/json\r\n\r\n{json.dumps(v)}\r\n" for k, v in fields.items()]
    return ("".join(parts) + f"--{b}--\r\n").encode(), f"multipart/form-data; boundary={b}"


def _first(meta: dict, key: str):
    v = meta.get(key)
    return v[0] if isinstance(v, list) and v else v


def fetch(cfg: dict) -> dict:
    notices = {}
    for q in cfg.get("keywords", ["somalia", "somaliland"]):
        body, ctype = _multipart({"query": QUERY, "languages": ["en"]})
        data = json.loads(http_post(API.format(q=q), body, ctype).decode("utf-8"))
        for r in data.get("results", []):
            m = r.get("metadata") or {}
            title = clean(_first(m, "title") or r.get("summary") or r.get("content"))
            if not SOMALI_PLACES.search(f"{title} {r.get('summary', '')} {r.get('content', '')}"):
                continue
            ident = _first(m, "identifier") or _first(m, "callIdentifier") or r.get("reference")
            notices[ident] = {
                "source": "EU Funding & Tenders", "source_id": ident, "title": title,
                "type": "Call for Proposals" if _first(m, "type") in ("1", "2", "8") and _first(m, "type") != "0" else "Invitation to Tender",
                "published": iso_date(_first(m, "startDate")), "deadline": iso_date(_first(m, "deadlineDate")),
                "deadline_time": "", "organization": clean(_first(m, "frameworkProgramme")) or "European Union",
                "funder": "European Union", "reference": ident or "", "project_ids": [], "project_name": "", "method": "",
                "contact": {}, "url": r.get("url") or "", "description": "",
            }
    log(f"  EU Funding & Tenders Somalia calls: {len(notices)}")
    return {"projects": [], "notices": list(notices.values()), "news": []}
