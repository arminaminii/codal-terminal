"""
Django management command to discover and seed companies from codal.ir and TSETMC.
"""

import re
import subprocess
import time
from typing import List, Dict
from django.core.management.base import BaseCommand
from codal.models import Company
from codal.services import discover_companies_from_codal


def fetch_tsetmc_companies() -> List[Dict]:
    """
    Fetch company list from TSETMC MarketWatchInit.aspx.
    Parse the pipe-delimited format to extract symbol, name, sector.
    """
    url = "http://tsetmc.com/tsev2/data/MarketWatchInit.aspx?sel=0"
    companies = []

    print("  Fetching TSETMC MarketWatchInit.aspx...")
    try:
        result = subprocess.run(
            [
                "curl", "-s", "-S", "--max-time", "30", "--connect-timeout", "15",
                "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "-H", "Accept: text/plain, */*",
                "-H", "Accept-Language: fa-IR,fa;q=0.9",
                url
            ],
            capture_output=True, text=True, timeout=35,
        )
        if result.returncode != 0:
            print(f"  TSETMC curl failed: {result.stderr.strip()[:100]}")
            return companies

        data = result.stdout
        print(f"  TSETMC response: {len(data)} chars")

        # TSETMC format: sections separated by @
        sections = data.split("@")
        if len(sections) < 3:
            print("  TSETMC: unexpected format (not enough sections)")
            return companies

        # Section index 3 typically contains stock data
        # Each stock entry is separated by ;
        # Fields within each entry are separated by ,
        # Field indices: 0=InsCode, 1=Symbol, 2=Name, 3=... 4=Group Name, etc.
        stock_section = sections[3] if len(sections) > 3 else sections[0]
        entries = stock_section.split(";")

        for entry in entries:
            if not entry.strip():
                continue
            fields = entry.split(",")
            if len(fields) < 5:
                continue
            symbol = fields[1].strip() if len(fields) > 1 else ""
            name = fields[2].strip() if len(fields) > 2 else ""
            group = fields[4].strip() if len(fields) > 4 else ""
            ins_code = fields[0].strip() if len(fields) > 0 else ""

            if symbol and len(symbol) > 1:
                companies.append({
                    "symbol": symbol,
                    "name": name,
                    "sector": group,
                    "tsetmc_code": ins_code,
                })

    except subprocess.TimeoutExpired:
        print("  TSETMC: request timed out")
    except FileNotFoundError:
        print("  TSETMC: curl not found")
    except Exception as e:
        print(f"  TSETMC error: {str(e)[:150]}")

    return companies


class Command(BaseCommand):
    help = "Discover and seed companies from codal.ir and TSETMC into the database"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default="all",
            choices=["all", "codal", "tsetmc"],
            help="Source to discover companies from (default: all)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing companies before seeding",
        )

    def handle(self, *args, **options):
        source = options["source"]
        clear = options["clear"]

        if clear:
            count = Company.objects.count()
            Company.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Cleared {count} existing companies"))

        total_created = 0
        total_updated = 0

        # ── TSETMC ──
        if source in ("all", "tsetmc"):
            self.stdout.write(self.style.HTTP_INFO("=== Discovering from TSETMC ==="))
            tsetmc_companies = fetch_tsetmc_companies()
            self.stdout.write(f"  Found {len(tsetmc_companies)} companies from TSETMC")

            for c in tsetmc_companies:
                obj, created = Company.objects.update_or_create(
                    symbol=c["symbol"],
                    defaults={
                        "name": c["name"] or c["symbol"],
                        "sector": c.get("sector", ""),
                        "tsetmc_code": c.get("tsetmc_code", ""),
                        "is_active": True,
                    }
                )
                if created:
                    total_created += 1
                else:
                    total_updated += 1

            self.stdout.write(self.style.SUCCESS(
                f"  TSETMC: {total_created} new, {total_updated} updated"
            ))

        # ── Codal ──
        if source in ("all", "codal"):
            self.stdout.write(self.style.HTTP_INFO("=== Discovering from Coda.ir ==="))
            codal_companies = discover_companies_from_codal()
            self.stdout.write(f"  Found {len(codal_companies)} companies from Codal")

            codal_created = 0
            codal_updated = 0
            for c in codal_companies:
                obj, created = Company.objects.update_or_create(
                    symbol=c["symbol"],
                    defaults={
                        "name": c["name"] or c["symbol"],
                        "sector": c.get("sector", ""),
                        "is_active": True,
                    }
                )
                if created:
                    codal_created += 1
                else:
                    codal_updated += 1

            total_created += codal_created
            total_updated += codal_updated
            self.stdout.write(self.style.SUCCESS(
                f"  Codal: {codal_created} new, {codal_updated} updated"
            ))

        total = Company.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"\n=== DONE === Total companies in DB: {total} "
            f"({total_created} new, {total_updated} updated)"
        ))