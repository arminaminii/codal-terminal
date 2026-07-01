from django.urls import path
from codal import views

urlpatterns = [
    path("", views.home, name="home"),
    path("api/stats/", views.api_stats, name="api_stats"),
    path("api/companies/", views.api_companies_list, name="api_companies_list"),
    path("api/search/", views.search_companies, name="search_companies"),
    path("api/crawl/", views.crawl_api, name="crawl_api"),
    path("api/reports/<str:symbol>/", views.api_reports, name="api_reports"),
    path("company/<str:symbol>/", views.company_detail, name="company_detail"),
]