"""Member 2: autonomous web research — find official programme pages, crawl fees/admissions, save drafts."""
from __future__ import annotations

import html
import re
import time
from typing import Any
from urllib.parse import unquote, urljoin, urlparse

import httpx

from app.config import settings
from app.services.llm_extract import discover_program_llm
from app.services.research import save_discovered_program

TAVILY_URL = "https://api.tavily.com/search"

BLOCKED_PATHS = ("/blog", "/news", "/noticias", "/forum", "/study-abroad")

_BAD_TITLE_RE = re.compile(
    r"\b(programs?\s+in|programmes?\s+in|universities\s+in|fees\s+programs?|"
    r"top\s+\d+|list\s+of|routes?\s+compared|compared|guide|how\s+to|"
    r"worth\s+it|is\s+it|cost\s+of|cheap|best\s+universities|study\s+in|living\s+in|life\s+in)\b",
    re.I,
)

ACADEMIC_TLDS = (
    ".de", ".fr", ".it", ".pl", ".nl", ".es", ".se", ".fi", ".dk",
    ".be", ".at", ".ch", ".pt", ".ie", ".cz", ".gr", ".hu", ".ro", ".eu", ".no",
    ".edu", ".ac.uk", ".edu.pl", ".edu.au", ".edu.tr", ".ac.in", ".ac.jp",
    ".ee", ".lt", ".lv", ".si", ".sk", ".hr", ".bg", ".lu", ".is",
)

_DOMAIN_HINTS = {
    "united kingdom": "site:ac.uk",
    "uk": "site:ac.uk",
    "u.k.": "site:ac.uk",
    "germany": "site:de",
    "italy": "site:it",
}

_UNIS = (
    "ac.uk", "tum.de", "rwth-aachen.de", "daad.de",
    "polimi.it", "unibo.it", "uniroma1.it", "universitaly.it",
)

_BAD_DOMAINS = (
    "unign", "nbyula", "globaladmission", "studyportal", "mastersportal",
    "studyabroad", "collegedunia", "shiksha", "yocket", "idp", "goabroad",
    "topuniversities", "educations.com", "findamasters", "masterstudies",
    "ardentoverseas", "overseas", "life-in-germany", "lifeingermany",
)

KNOWN_EXTRA_URLS = {
    "sorbonne-universite.fr": [
        "https://www.sorbonne-universite.fr/en/education/study-sorbonne-university/enrolment-procedures-and-tuition-fees",
    ],
}


def _domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _is_official_domain(dom: str) -> bool:
    if not dom or any(b in dom for b in _BAD_DOMAINS):
        return False
    if any(dom == d or dom.endswith("." + d) for d in _UNIS):
        return True
    return any(dom.endswith(t) for t in ACADEMIC_TLDS)


def _root(dom: str) -> str:
    parts = dom.split(".")
    if dom.endswith((".ac.uk", ".edu.pl", ".edu.au", ".co.uk")):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _clean_title(name: str | None) -> str:
    nm = html.unescape(str(name or "")).strip()
    if not nm:
        return ""
    nm = re.sub(r"^\[[^\]]+\]\s*", "", nm).strip()
    nm = re.sub(
        r"^(admission\s+notice|admission\s+call|avviso|bando|call\s+for\s+admission)\s*[:\-–]?\s*",
        "", nm, flags=re.I,
    ).strip()
    nm = re.sub(r"\b(academic\s+year\s*)?20\d{2}[/\-–]20?\d{2}\b", "", nm, flags=re.I).strip()
    nm = re.sub(r"\b(classe\s+)?L[M]?[-\s]?\d{2}\b", "", nm, flags=re.I).strip()
    nm = re.split(r"\s[-–—]\s(?:Corsi|Courses|Programmes?|Programs?)\b", nm, flags=re.I)[0].strip()
    if "|" in nm:
        nm = nm.split("|")[0].strip()
    if " — " in nm:
        left, right = nm.split(" — ", 1)
        if any(w in right.lower() for w in (
            "universit", "university", "sciences", "institut",
            "school", "college", "faculty", "corsi"
        )):
            nm = left.strip()
    nm = re.sub(r"\(\s*[A-Za-z]{1,3}\s*\)$", "", nm).strip()
    nm = re.sub(r"\s{2,}", " ", nm).strip(" -–—:,.")
    return nm[:160]


def _bad_title(name: str | None) -> bool:
    if not name:
        return True
    name = html.unescape(name).strip()
    if len(name) < 3 or len(name) > 160 or name.endswith("?"):
        return True
    if _BAD_TITLE_RE.search(name):
        return True
    if re.search(
        r"\b(admission\s+notice|call\s+for\s+applications|bando|manifesto|regulation|"
        r"academic\s+year|classe\s+LM|\[pdf\]|\.pdf)\b",
        name, re.I,
    ):
        return True
    return False


def _norm_degree(val: str | None, fallback: str = "Masters") -> str:
    low = (val or "").lower()
    if any(k in low for k in ("phd", "ph.d", "doctor", "doctoral")):
        return "Doctoral"
    if any(k in low for k in ("bachelor", "bsc", "b.sc", "undergrad", "bs ")):
        return "Bachelors"
    if any(k in low for k in ("master", "msc", "m.sc", "mba", "ms ", "ma ", "mtech", "m.tech", "postgrad")):
        return "Masters"
    fl = (fallback or "").lower()
    if "phd" in fl or "doct" in fl:
        return "Doctoral"
    if "bach" in fl:
        return "Bachelors"
    return "Masters"


def _ddg_search(query: str, max_results: int = 15) -> list[dict[str, Any]]:
    urls: list[dict[str, Any]] = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    }
    for endpoint, method in (("https://html.duckduckgo.com/html/", "post"),
                             ("https://lite.duckduckgo.com/lite/", "get")):
        try:
            if method == "post":
                resp = httpx.post(endpoint, data={"q": query}, headers=headers,
                                  timeout=25.0, follow_redirects=True)
            else:
                resp = httpx.get(endpoint, params={"q": query}, headers=headers,
                                 timeout=25.0, follow_redirects=True)
            if resp.status_code != 200:
                continue
            for m in re.finditer(r'href="([^"]+)"[^>]*>(.*?)</a>', resp.text, re.S | re.I):
                href = m.group(1)
                if "uddg=" in href:
                    href = unquote(href.split("uddg=")[1].split("&")[0])
                elif href.startswith("//"):
                    href = "https:" + href
                if not href.startswith("http") or "duckduckgo.com" in href:
                    continue
                title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                urls.append({"url": href, "title": title})
                if len(urls) >= max_results:
                    return urls
            if urls:
                return urls
        except Exception:
            continue
    return urls


def _run_search(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    if settings.tavily_api_key:
        try:
            resp = httpx.post(
                TAVILY_URL,
                headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
                json={
                    "query": query,
                    "max_results": 20,
                    "search_depth": "advanced",
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
        except Exception:
            results = []
    if not results:
        results = _ddg_search(query, max_results=15)
    return results


def _filter_official(results: list[dict[str, Any]], max_results: int) -> list[dict[str, Any]]:
    picked: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in results:
        url = r.get("url") or ""
        dom = _domain(url)
        if not url or not _is_official_domain(dom):
            continue
        if any(p in url.lower() for p in BLOCKED_PATHS):
            continue
        root = _root(dom)
        if root in seen:
            continue
        seen.add(root)
        picked.append({
            "url": url, "domain": dom, "title": r.get("title"),
            "university_id": re.sub(r"[^a-z0-9]+", "-", root.split(".")[0]).strip("-"),
        })
        if len(picked) >= max_results:
            break
    return picked


def search_programme_pages(country: str, field: str, degree: str = "Master's",
                           max_results: int = 5) -> dict[str, Any]:
    country_key = country.strip().lower()
    country_q = (
        "United Kingdom UK"
        if country_key in {"uk", "united kingdom", "u.k."}
        else country
    )
    hint = _DOMAIN_HINTS.get(country_key, "")
    base_query = (
        f"{degree} {field} {country_q} university programme "
        "admission requirements tuition fee international"
    )
    queries = [f"{base_query} {hint}".strip()] if hint else []
    queries.append(base_query)

    any_raw = False
    for q in queries:
        results = _run_search(q)
        if results:
            any_raw = True
        picked = _filter_official(results, max_results)
        if picked:
            return {"ok": True, "query": q, "count": len(picked), "pages": picked}

    if not any_raw:
        return {"ok": False, "error": "search_failed: no results from Tavily or DuckDuckGo"}
    return {"ok": False, "error": "search_failed: all results were blocked aggregators"}


def _fetch_internal_links(url: str) -> list[str]:
    base_dom = _domain(url)
    if not base_dom:
        return []
    base_root = _root(base_dom)

    try:
        resp = httpx.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (StudyPath-research)"},
            timeout=20.0,
            follow_redirects=True,
        )
        resp.raise_for_status()
        html_text = resp.text
    except Exception:
        return []

    keywords = (
        "tuition", "fee", "fees", "scholarship", "scholarships", "funding",
        "grant", "semesterbeitrag", "deadline", "application", "apply",
        "admission", "admissions", "requirements", "international", "visa",
    )

    found: dict[str, int] = {}
    for m in re.finditer(r'href=["\']([^"\']+)["\']', html_text, re.I):
        href = m.group(1).strip()
        if not href or href.startswith(("mailto:", "javascript:", "#")):
            continue
        absolute = urljoin(url, href).split("#")[0].rstrip("/")
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if _root(_domain(absolute)) != base_root:
            continue
        if any(p in absolute.lower() for p in BLOCKED_PATHS):
            continue
        low = absolute.lower()
        score = sum(1 for k in keywords if k in low)
        if any(k in low for k in ("scholarship", "funding", "tuition", "fee")):
            score += 5
        if any(k in low for k in ("deadline", "application", "admission")):
            score += 3
        if score > 0:
            found[absolute] = max(score, found.get(absolute, 0))

    ranked = sorted(found.items(), key=lambda x: -x[1])
    return [u for u, _ in ranked[:4]]


def _fallback_title(url: str, page_title: str | None) -> str:
    cleaned = _clean_title(page_title)
    if cleaned and not _bad_title(cleaned):
        return cleaned[:120]
    slug = urlparse(url).path.rstrip("/").split("/")[-1]
    slug = re.sub(r"[-_]+", " ", slug).strip()
    if slug and not _bad_title(slug):
        return slug.title()[:120]
    return ""


def research_country(country: str, field: str, degree: str = "Master's",
                     max_pages: int = 3) -> dict[str, Any]:
    found = search_programme_pages(country, field, degree, max_results=max_pages + 3)
    if not found.get("ok"):
        return found

    results: list[dict[str, Any]] = []
    for page in found["pages"][:max_pages]:
        dom = page["domain"]
        item: dict[str, Any] = {"url": page["url"], "university_id": page["university_id"]}

        extra_links = _fetch_internal_links(page["url"])
        for extra_dom, urls in KNOWN_EXTRA_URLS.items():
            if dom.endswith(extra_dom):
                for u in urls:
                    if u not in extra_links:
                        extra_links.insert(0, u)
        item["extra_urls"] = extra_links

        r = discover_program_llm(
            page["url"],
            university_id=page["university_id"],
            country=country,
            extra_urls=extra_links or None,
        )
        if not r.get("ok"):
            results.append({**item, "status": "fetch_failed", "error": r.get("error")})
            continue

        rec = r["record"]
        if rec.get("is_official_page") is False:
            results.append({**item, "status": "skipped", "error": "not an official university page"})
            continue
        if not r.get("llm_used"):
            results.append({**item, "status": "skipped", "error": "LLM unavailable (rate limit?)"})
            continue
        if not rec.get("university_name"):
            results.append({**item, "status": "skipped", "error": "university name not found"})
            continue

        cleaned_name = _clean_title(rec.get("name"))
        if not cleaned_name or cleaned_name == "Untitled programme" or _bad_title(cleaned_name):
            cleaned_name = _fallback_title(page["url"], page.get("title"))
        rec["name"] = cleaned_name

        if _bad_title(rec.get("name")):
            results.append({**item, "status": "skipped", "error": "no valid programme title"})
            continue

        rec["degree_level"] = _norm_degree(rec.get("degree_level"), degree)
        rec["university_id"] = page["university_id"]
        rec["country"] = country
        rec["official_program_url"] = rec.get("official_program_url") or page["url"]
        uni_name = rec["university_name"]

        has_scholarships = bool(rec.get("scholarships"))
        thin = (
            not has_scholarships
            and rec.get("annual_tuition") is None
            and not rec.get("application_deadline")
            and len(rec.get("requirements") or []) < 3
        )
        if thin:
            results.append({
                **item,
                "status": "skipped",
                "error": "too little data (no scholarships, no tuition, no deadline, few requirements)",
            })
            continue

        saved = save_discovered_program(rec, uni_name, country)
        results.append({
            **item,
            "status": "saved" if saved.get("ok") else "not_saved",
            "program_id": saved.get("program_id"),
            "name": rec.get("name"),
            "university": uni_name,
            "country": country,
            "city": rec.get("city"),
            "tuition": rec.get("annual_tuition"),
            "currency": rec.get("currency"),
            "deadline": rec.get("application_deadline"),
            "intakes": rec.get("intakes"),
            "scholarships_count": len(rec.get("scholarships") or []),
            "llm_used": r.get("llm_used"),
            "error": saved.get("error"),
        })
        time.sleep(2)

    return {"ok": True, "query": found["query"], "results": results}