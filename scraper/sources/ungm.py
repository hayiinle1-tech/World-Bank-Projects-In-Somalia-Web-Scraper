"""UN Global Marketplace (ungm.org) source: tenders from every UN agency.

UNGM is where UNICEF, WFP, UNDP, FAO, IOM, UNHCR, UNOPS and the other UN
agencies publish their procurement notices (RFPs, ITBs, RFQs, EOIs, calls for
consultants). This source asks UNGM for notices whose beneficiary country is
Somalia (UNGM country id 2480) and turns each row into a tracker notice, with
the publishing agency as the "funder" so it shows up under the donor filter.

sources.json options:
  country_ids   UNGM country ids to search (default ["2480"] = Somalia)
  agencies      optional list of UNGM agency ids to keep (default: all agencies)
  include_multi also keep "Multiple destinations" notices whose title mentions Somalia
  pages         how many pages of 15 rows to read per run (default 10)
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from html import unescape

from common import USER_AGENT, clean, extract_ids, iso_date, log

SEARCH_URL = "https://www.ungm.org/Public/Notice/Search"
NOTICE_URL = "https://www.ungm.org/Public/Notice/{}"
ROW = re.compile(r'<div role="row"[^>]*data-noticeid="(\d+)"(.*?)(?=<div role="row"|\Z)', re.S)
TYPES = {
    "request for eoi": "Request for Expression of Interest",
    "request for proposal": "Request for Proposals",
    "invitation to bid": "Invitation for Bids",
    "request for quotation": "Request for Quotation",
    "call for individual consultants": "Individual Consultant",
}
SOMALIA = re.compile(r"\b(somali|mogadishu|puntland|jubaland|galmudug|hirshabelle|hargeisa|baidoa|kismayo|garowe)", re.I)


def _post(payload: dict, retries: int = 3, timeout: int = 60) -> str:
    body = json.dumps(payload).encode("utf-8")
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(SEARCH_URL, data=body, method="POST", headers={
                "User-Agent": USER_AGENT, "Content-Type": "application/json", "Accept": "text/html,*/*",
                "X-Requested-With": "XMLHttpRequest"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - network errors are retried, then reported
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"UNGM search failed: {last}")


def _parse(html: str) -> list[dict]:
    out = []
    for notice_id, chunk in ROW.findall(html):
        title = re.search(r'class="ungm-title[^"]*">\s*(.*?)\s*</span>', chunk, re.S)
        deadline = re.search(r'class="tableCell resultInfo1 deadline"[^>]*>\s*<span>\s*([^<]+?)\s*</span>', chunk, re.S)
        agency = re.search(r'class="tableCell resultAgency">\s*<span>([^<]+)</span>', chunk, re.S)
        reference = re.search(r'data-description="Reference">\s*<span>([^<]*)</span>', chunk, re.S)
        spans = [clean(unescape(s)) for s in re.findall(r"<span>\s*([^<]*?)\s*</span>", chunk)]
        label = re.search(r"<label[^>]*>([^<]+)</label>", chunk)
        published = next((s for s in spans if re.fullmatch(r"\d{2}-[A-Za-z]{3}-\d{4}", s)), "")
        country = spans[-1] if spans else ""
        deadline_text = clean(deadline.group(1)) if deadline else ""
        out.append({
            "id": notice_id,
            "title": clean(unescape(title.group(1))) if title else "",
            "agency": clean(agency.group(1)) if agency else "",
            "type": clean(label.group(1)) if label else "",
            "reference": clean(reference.group(1)) if reference else "",
            "published": iso_date(published),
            "deadline": iso_date(deadline_text.split(" ")[0]) if deadline_text else None,
            "deadline_time": deadline_text,
            "country": country,
        })
    return out


def fetch(cfg: dict) -> dict:
    countries = cfg.get("country_ids") or ["2480"]
    agencies = cfg.get("agencies") or []
    pages = int(cfg.get("pages", 10))
    keep_multi = cfg.get("include_multi", True)
    notices, seen = [], set()
    for page in range(pages):
        html = _post({
            "PageIndex": page, "PageSize": 15, "Title": "", "Description": "", "Reference": "",
            "PublishedFrom": "", "PublishedTo": "", "DeadlineFrom": "", "DeadlineTo": "",
            "Countries": countries, "Agencies": agencies, "UNSPSCs": [], "NoticeTypes": [],
            "SortField": "Deadline", "SortAscending": True, "isPicker": False, "IsSustainable": False,
            "IsActive": True, "NoticeDisplayType": None, "NoticeSearchTotalLabelId": "noticeSearchTotal",
            "TypeOfCompetitions": [],
        })
        rows = _parse(html)
        if not rows:
            break
        for r in rows:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            if r["country"] != "Somalia" and not (keep_multi and SOMALIA.search(r["title"])):
                continue  # global notices that only list Somalia among many countries
            url = NOTICE_URL.format(r["id"])
            notices.append({
                "source": "UNGM", "source_id": url, "title": r["title"],
                "type": TYPES.get(r["type"].lower(), r["type"] or "Notice"),
                "published": r["published"], "deadline": r["deadline"], "deadline_time": r["deadline_time"],
                "organization": r["agency"], "funder": r["agency"], "reference": r["reference"],
                "project_ids": sorted(extract_ids(r["title"], r["reference"])), "project_name": "",
                "method": "", "contact": {}, "url": url, "description": "",
            })
        time.sleep(1)
    log(f"  UNGM: {len(notices)} Somalia notices")
    return {"projects": [], "notices": notices, "news": []}
