from django.contrib import admin
from codal.models import Company, FinancialReport


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("symbol", "name", "sector", "company_type", "reports_count", "is_active", "updated_at")
    list_filter = ("is_active", "company_type", "sector")
    search_fields = ("symbol", "name", "name_en")
    list_editable = ("is_active",)
    ordering = ("symbol",)


@admin.register(FinancialReport)
class FinancialReportAdmin(admin.ModelAdmin):
    list_display = ("company", "title_short", "report_type", "period_type", "is_audited", "is_consolidated", "publish_date")
    list_filter = ("report_type", "period_type", "is_audited", "is_consolidated")
    search_fields = ("company__symbol", "company__name", "title", "letter_code", "tracing_no")
    raw_id_fields = ("company",)
    ordering = ("-publish_date",)

    def title_short(self, obj):
        return obj.title[:80] if obj.title else ""
    title_short.short_description = "عنوان"
    title_short.admin_order_field = "title"