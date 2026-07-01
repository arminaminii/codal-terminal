from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import models as db_models
from codal.models import Company, FinancialReport
from codal.services import fetch_symbol_reports, save_reports_to_db
import time


@csrf_exempt
def api_stats(request):
    """API: Dashboard stats."""
    companies_count = Company.objects.filter(is_active=True).count()
    reports_count = FinancialReport.objects.count()
    latest = FinancialReport.objects.order_by("-crawled_at").first()
    last_crawl = latest.crawled_at.strftime("%Y/%m/%d %H:%M") if latest else "—"
    return JsonResponse({
        "companies": companies_count,
        "reports": reports_count,
        "last_crawl": last_crawl,
        "db_status": "فعال" if companies_count > 0 else "خالی",
    })


@csrf_exempt
def api_companies_list(request):
    """API: Paginated company list."""
    page = int(request.GET.get("page", 1))
    page_size = int(request.GET.get("page_size", 24))
    offset = (page - 1) * page_size
    companies = Company.objects.filter(is_active=True).order_by("symbol")[offset:offset + page_size]
    total = Company.objects.filter(is_active=True).count()
    results = [{
        "symbol": c.symbol,
        "name": c.name,
        "sector": c.sector,
        "reports_count": c.reports_count,
    } for c in companies]
    return JsonResponse({
        "results": results,
        "count": len(results),
        "total": total,
        "has_more": offset + page_size < total,
    })


@csrf_exempt
def home(request):
    """Main page with search."""
    companies = Company.objects.filter(is_active=True).order_by("symbol")
    total_companies = companies.count()
    total_reports = FinancialReport.objects.count()
    return render(request, "codal/home.html", {
        "total_companies": total_companies,
        "total_reports": total_reports,
    })


@csrf_exempt
def search_companies(request):
    """API: Search companies by name or symbol."""
    q = request.GET.get("q", "").strip()
    if not q:
        return JsonResponse({"results": [], "count": 0})

    companies = Company.objects.filter(
        is_active=True
    ).filter(
        db_models.Q(symbol__icontains=q) | db_models.Q(name__icontains=q)
    ).order_by("symbol")[:50]

    results = [{
        "symbol": c.symbol,
        "name": c.name,
        "sector": c.sector,
        "reports_count": c.reports_count,
    } for c in companies]

    return JsonResponse({"results": results, "count": len(results)})


@csrf_exempt
def company_detail(request, symbol):
    """Company page with all reports."""
    try:
        company = Company.objects.get(symbol__iexact=symbol)
    except Company.DoesNotExist:
        company = None

    reports = FinancialReport.objects.filter(company__symbol__iexact=symbol).order_by("-publish_date") if company else []

    # Group by report_type
    grouped = {}
    for r in reports:
        rt = r.report_type or "سایر"
        if rt not in grouped:
            grouped[rt] = []
        grouped[rt].append(r)

    return render(request, "codal/company.html", {
        "company": company,
        "reports": reports,
        "grouped": grouped,
        "report_types": sorted(grouped.keys()),
        "total_reports": len(reports),
    })


@csrf_exempt
def crawl_api(request):
    """API: Crawl reports for a symbol."""
    symbol = request.GET.get("symbol", "").strip()
    if not symbol:
        return JsonResponse({"error": True, "message": "نماد را وارد کنید"}, status=400)

    t0 = time.time()
    result = fetch_symbol_reports(symbol)
    db_result = save_reports_to_db(symbol, result["letters"])
    duration = int((time.time() - t0) * 1000)

    return JsonResponse({
        "symbol": symbol,
        "method": result["method"],
        "total_found": len(result["letters"]),
        **db_result,
        "logs": result["logs"],
        "duration_ms": duration,
        "crawl_failed": len(result["letters"]) == 0,
    })


@csrf_exempt
def api_reports(request, symbol):
    """API: Get saved reports for a symbol (from DB, no crawling)."""
    reports = FinancialReport.objects.filter(
        company__symbol__iexact=symbol
    ).order_by("-publish_date")

    data = [{
        "title": r.title,
        "url": r.url,
        "excel_url": r.excel_url,
        "letter_code": r.letter_code,
        "tracing_no": r.tracing_no,
        "publish_date": r.publish_date,
        "report_type": r.report_type,
        "period_type": r.period_type,
        "is_audited": r.is_audited,
        "is_consolidated": r.is_consolidated,
    } for r in reports]

    return JsonResponse({
        "symbol": symbol,
        "reports": data,
        "count": len(data),
    })