import re
import json
import time
import subprocess
from typing import List, Optional, Dict
from urllib.parse import quote
from codal.models import Company, FinancialReport


# ── XML Parser ──

def extract_tag(block: str, tag: str) -> str:
    m = re.search(rf"<{tag}>([\s\S]*?)</{tag}>", block, re.IGNORECASE)
    if not m:
        return ""
    val = m.group(1)
    val = val.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return val.strip()


def parse_codal_xml(xml_text: str) -> List[dict]:
    results = []
    blocks = re.split(r"<Letter\b", xml_text, flags=re.IGNORECASE)
    for block in blocks[1:]:
        letter = {
            "symbol": extract_tag(block, "Symbol"),
            "companyname": extract_tag(block, "CompanyName"),
            "title": extract_tag(block, "Title"),
            "lettercode": extract_tag(block, "LetterCode"),
            "tracingno": extract_tag(block, "TracingNo"),
            "url": extract_tag(block, "Url"),
            "excelurl": extract_tag(block, "ExcelUrl"),
            "publishdatetime": extract_tag(block, "PublishDateTime"),
            "Category": extract_tag(block, "Category"),
            "Subject": extract_tag(block, "Subject"),
        }
        if letter["symbol"] or letter["title"]:
            results.append(letter)
    return results


def extract_total_count(xml_text: str) -> int:
    for tag in ["TotalCount", "Total", "Count"]:
        m = re.search(rf"<{tag}>([\s\S]*?)</{tag}>", xml_text, re.IGNORECASE)
        if m:
            try:
                return int(m.group(1).strip())
            except ValueError:
                pass
    return 0


# ── Report Classification ──

def classify_report(title: str) -> dict:
    t = title
    is_audited = "حسابرسی شده" in t or "حسابرسی\u200cشده" in t
    is_consolidated = "تلفیقی" in t
    is_interim = "میانی" in t
    is_annual = "سالانه" in t or "پایان دوره" in t

    period_type = "سایر"
    if is_interim:
        period_type = "میانی"
    elif is_annual:
        period_type = "سالانه"

    report_type = "سایر"
    if "صورت مالی" in t or "صورت\u200cهای مالی" in t or "صورت های مالی" in t:
        report_type = "صورت‌های مالی"
    elif "سود و زیان" in t:
        report_type = "سود و زیان"
    elif "ترازنامه" in t:
        report_type = "ترازنامه"
    elif "جریان نقد" in t or "جریان وجوه نقد" in t:
        report_type = "جریان وجوه نقد"
    elif "تغییرات" in t and "صاحبان" in t:
        report_type = "تغییرات حقوق صاحبان"
    elif "تفسیری" in t:
        report_type = "گزارش تفسیری"

    return {
        "report_type": report_type,
        "period_type": period_type,
        "is_audited": is_audited,
        "is_consolidated": is_consolidated,
    }


# ── Codal API ──

PER_PAGE = 100


def codal_api_url(symbol: str, page: int = 1, length: int = PER_PAGE, letter_type: int = -1) -> str:
    e = quote(symbol)
    lt = f"&LetterType={letter_type}" if letter_type != -1 else "&LetterType=-1"
    return (
        f"https://search.codal.ir/api/search/v2/q"
        f"?Symbol={e}{lt}&Category=-1"
        f"&Audited=true&NotAudited=true&search=true"
        f"&PageNumber={page}&Length={length}"
        f"&Mains=true&Childs=true&Publisher=true"
        f"&Consolidatable=true&IsNotAudited=true"
        f"&AuditorRef=-1&CompanyState=0&CompanyType=-1"
    )


# ── HTTP Fetcher (curl-based) ──

def curl_get(url: str, timeout: int = 25) -> Dict:
    """Fetch URL using system curl - bypasses Python TLS fingerprint blocking."""
    t0 = time.time()
    try:
        result = subprocess.run(
            [
                "curl", "-s", "-S", "--max-time", str(timeout), "--connect-timeout", "10",
                "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
                "-H", "Accept: application/xml, text/xml, */*",
                "-H", "Accept-Language: fa-IR,fa;q=0.9,en-US;q=0.8",
                "-H", "Referer: https://search.codal.ir/",
                "-H", "Origin: https://search.codal.ir",
                url
            ],
            capture_output=True, text=True, timeout=timeout + 5,
        )
        latency = int((time.time() - t0) * 1000)
        text = result.stdout
        if result.returncode != 0:
            err = result.stderr.strip()[:150]
            return {"ok": False, "status": 0, "text": "", "latency_ms": latency, "error": f"curl({result.returncode}): {err}"}
        return {"ok": True, "status": 200, "text": text, "latency_ms": latency, "error": None}
    except subprocess.TimeoutExpired:
        latency = int((time.time() - t0) * 1000)
        return {"ok": False, "status": 0, "text": "", "latency_ms": latency, "error": "Timeout"}
    except FileNotFoundError:
        return {"ok": False, "status": 0, "text": "", "latency_ms": 0, "error": "curl not found"}
    except Exception as e:
        latency = int((time.time() - t0) * 1000)
        return {"ok": False, "status": 0, "text": "", "latency_ms": latency, "error": str(e)[:200]}


def requests_fallback(url: str, timeout: int = 25) -> Dict:
    """Fallback using Python requests with verify=False."""
    import requests
    t0 = time.time()
    try:
        resp = requests.get(url, timeout=timeout, verify=False, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/xml, text/xml, */*",
            "Referer": "https://search.codal.ir/",
        })
        latency = int((time.time() - t0) * 1000)
        return {"ok": resp.status_code == 200, "status": resp.status_code, "text": resp.text, "latency_ms": latency, "error": None if resp.status_code == 200 else f"HTTP {resp.status_code}"}
    except Exception as e:
        latency = int((time.time() - t0) * 1000)
        return {"ok": False, "status": 0, "text": "", "latency_ms": latency, "error": str(e)[:200]}


def http_get(url: str, timeout: int = 25) -> Dict:
    """Try curl first, fallback to requests."""
    r = curl_get(url, timeout)
    if r["ok"] and len(r["text"]) > 20:
        return r
    return requests_fallback(url, timeout)


# ── Normalize ──

def normalize(s: str) -> str:
    return re.sub(r"[\s\u200c]+", "", s).strip()


# ── Fetch all pages for a symbol ──

def fetch_symbol_reports(symbol: str, timeout: int = 25) -> Dict:
    """Fetch ALL report pages from codal.ir for a symbol."""
    all_letters = []
    logs = []

    url1 = codal_api_url(symbol, page=1)
    logs.append(f"Fetching page 1...")
    r1 = http_get(url1, timeout)
    logs.append(f"  {r1['latency_ms']}ms | {len(r1['text'])} chars | error={r1['error']}")

    if not r1["ok"] or len(r1["text"]) < 20:
        logs.append(f"FAILED: {r1.get('error', 'empty')}")
        return {"letters": [], "logs": logs, "method": "failed"}

    letters1 = parse_codal_xml(r1["text"])
    total_count = extract_total_count(r1["text"])
    logs.append(f"  Parsed {len(letters1)} letters | TotalCount={total_count}")
    all_letters.extend(letters1)

    if total_count > PER_PAGE:
        total_pages = (total_count + PER_PAGE - 1) // PER_PAGE
        logs.append(f"  Need {total_pages} pages total")
        for page in range(2, total_pages + 1):
            url = codal_api_url(symbol, page=page)
            r = http_get(url, timeout)
            logs.append(f"  Page {page}: {r['latency_ms']}ms | {len(r['text'])} chars")
            if r["ok"] and len(r["text"]) > 20:
                page_letters = parse_codal_xml(r["text"])
                all_letters.extend(page_letters)
                logs.append(f"    +{len(page_letters)} letters (total: {len(all_letters)})")
                if len(page_letters) == 0:
                    break
            else:
                logs.append(f"    FAILED: {r.get('error', '?')}")
                break
            time.sleep(0.4)

    return {"letters": all_letters, "logs": logs, "method": "curl"}


# ── Save to DB ──

def save_reports_to_db(symbol: str, letters: List[dict]) -> Dict:
    """Parse letters and save/update companies and reports in DB."""
    norm_sym = normalize(symbol)

    # Filter letters matching the symbol
    matched = []
    for l in letters:
        s = normalize(l.get("symbol", ""))
        n = normalize(l.get("companyname", ""))
        if norm_sym in s or norm_sym in n or s == norm_sym:
            matched.append(l)

    if not matched:
        return {"saved_reports": 0, "company": None, "new_company": False}

    # Get or create company
    first = matched[0]
    company_name = first.get("companyname", symbol)
    company_obj, created = Company.objects.get_or_create(
        symbol__iexact=norm_sym,
        defaults={
            "symbol": norm_sym,
            "name": company_name,
            "sector": first.get("Category", ""),
            "reports_count": 0,
        }
    )
    if not created and company_name:
        company_obj.name = company_name
        if first.get("Category"):
            company_obj.sector = first.get("Category", company_obj.sector)
        company_obj.save(update_fields=["name", "sector", "updated_at"])

    # Save reports
    saved = 0
    for l in matched:
        cls = classify_report(l.get("title", ""))
        raw_url = l.get("url", "")
        url = raw_url if raw_url.startswith("http") else (f"https://codal.ir{raw_url}" if raw_url else "")
        raw_excel = l.get("excelurl", "")
        excel_url = raw_excel if raw_excel.startswith("http") else (f"https://codal.ir{raw_excel}" if raw_excel else "")

        _, rep_created = FinancialReport.objects.update_or_create(
            company=company_obj,
            tracing_no=l.get("tracingno", ""),
            defaults={
                "title": l.get("title", "بدون عنوان"),
                "url": url,
                "excel_url": excel_url,
                "letter_code": l.get("lettercode", ""),
                "publish_date": l.get("publishdatetime", ""),
                "report_type": cls["report_type"],
                "period_type": cls["period_type"],
                "is_audited": cls["is_audited"],
                "is_consolidated": cls["is_consolidated"],
            }
        )
        if rep_created:
            saved += 1

    company_obj.reports_count = company_obj.reports.count()
    company_obj.save(update_fields=["reports_count"])

    return {
        "saved_reports": saved,
        "total_matched": len(matched),
        "company": company_obj.symbol,
        "new_company": created,
    }


# ── Discover companies from codal ──

def discover_companies_from_codal() -> List[dict]:
    """
    Search codal.ir with various LetterType values to discover companies.
    Returns list of {symbol, name, sector} dicts.
    """
    discovered = {}

    # Search with empty symbol, different letter types to get broad results
    for lt in [6, 1, 2, 3, 4, 5, 7, 8, -1]:
        url = codal_api_url("", page=1, length=100, letter_type=lt)
        r = http_get(url, timeout=30)
        if r["ok"] and len(r["text"]) > 20:
            letters = parse_codal_xml(r["text"])
            for l in letters:
                sym = l.get("symbol", "").strip()
                name = l.get("companyname", "").strip()
                cat = l.get("Category", "").strip()
                if sym and sym not in discovered:
                    discovered[sym] = {"symbol": sym, "name": name, "sector": cat}
            time.sleep(0.3)

    return list(discovered.values())