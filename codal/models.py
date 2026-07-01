from django.db import models


class Company(models.Model):
    symbol = models.CharField(max_length=50, unique=True, db_index=True, verbose_name="نماد")
    name = models.CharField(max_length=300, verbose_name="نام شرکت")
    name_en = models.CharField(max_length=300, blank=True, default="", verbose_name="نام انگلیسی")
    sector = models.CharField(max_length=200, blank=True, default="", verbose_name="صنعت")
    industry = models.CharField(max_length=200, blank=True, default="", verbose_name="حوزه فعالیت")
    company_type = models.CharField(max_length=50, blank=True, default="بورس", verbose_name="نوع بازار")
    tsetmc_code = models.CharField(max_length=50, blank=True, default="", verbose_name="کد تترمینال")
    is_active = models.BooleanField(default=True)
    reports_count = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "companies"
        ordering = ["symbol"]
        verbose_name = "شرکت"
        verbose_name_plural = "شرکت‌ها"

    def __str__(self):
        return f"{self.symbol} - {self.name}"


class FinancialReport(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="reports")
    title = models.TextField(verbose_name="عنوان گزارش")
    url = models.URLField(blank=True, default="", verbose_name="لینک گزارش")
    excel_url = models.URLField(blank=True, default="", verbose_name="لینک اکسل")
    letter_code = models.CharField(max_length=50, blank=True, default="", verbose_name="کد نامه")
    tracing_no = models.CharField(max_length=50, blank=True, default="", verbose_name="شماره پیگیری")
    publish_date = models.CharField(max_length=50, blank=True, default="", verbose_name="تاریخ انتشار")

    REPORT_TYPES = [
        ("صورت‌های مالی", "صورت‌های مالی"),
        ("سود و زیان", "سود و زیان"),
        ("ترازنامه", "ترازنامه"),
        ("جریان وجوه نقد", "جریان وجوه نقد"),
        ("تغییرات حقوق صاحبان", "تغییرات حقوق صاحبان"),
        ("گزارش تفسیری", "گزارش تفسیری"),
        ("سایر", "سایر"),
    ]
    report_type = models.CharField(max_length=100, choices=REPORT_TYPES, default="سایر", db_index=True)
    period_type = models.CharField(max_length=50, blank=True, default="", verbose_name="دوره گزارش")
    is_audited = models.BooleanField(default=False, verbose_name="حسابرسی شده")
    is_consolidated = models.BooleanField(default=False, verbose_name="تلفیقی")

    crawled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "financial_reports"
        ordering = ["-publish_date"]
        verbose_name = "گزارش مالی"
        verbose_name_plural = "گزارش‌های مالی"
        indexes = [
            models.Index(fields=["company", "report_type"]),
            models.Index(fields=["company", "is_audited"]),
        ]

    def __str__(self):
        return f"{self.company.symbol}: {self.title[:60]}"