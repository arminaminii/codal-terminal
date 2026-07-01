"""
Django management command to crawl financial reports for symbols.
"""

from django.core.management.base import BaseCommand
from codal.models import Company
from codal.services import fetch_symbol_reports, save_reports_to_db


class Command(BaseCommand):
    help = "Crawl financial reports from codal.ir for one or all symbols"

    def add_arguments(self, parser):
        parser.add_argument(
            "--symbol",
            type=str,
            default="",
            help="Company symbol to crawl (e.g. فولاد)",
        )
        parser.add_argument(
            "--all",
            action="store_true",
            help="Crawl reports for ALL companies in the database",
        )

    def handle(self, *args, **options):
        symbol = options["symbol"]
        crawl_all = options["all"]

        if not symbol and not crawl_all:
            self.stdout.write(self.style.ERROR("Provide --symbol or --all flag"))
            return

        if crawl_all:
            companies = Company.objects.filter(is_active=True).order_by("symbol")
            total = companies.count()
            self.stdout.write(self.style.HTTP_INFO(f"Crawling {total} companies..."))

            for i, company in enumerate(companies, 1):
                self.stdout.write(f"\n[{i}/{total}] {company.symbol} - {company.name[:40]}")
                self._crawl_one(company.symbol)

        else:
            self._crawl_one(symbol)

    def _crawl_one(self, symbol):
        """Crawl reports for a single symbol."""
        self.stdout.write(f"  Fetching reports for '{symbol}'...")
        result = fetch_symbol_reports(symbol)

        for log in result["logs"]:
            self.stdout.write(f"    {log}")

        if not result["letters"]:
            self.stdout.write(self.style.WARNING(f"  No letters found for '{symbol}'"))
            return

        db_result = save_reports_to_db(symbol, result["letters"])

        self.stdout.write(self.style.SUCCESS(
            f"  Saved: {db_result['saved_reports']} new | "
            f"Matched: {db_result.get('total_matched', 0)} | "
            f"Company: {db_result.get('company', '?')}"
        ))