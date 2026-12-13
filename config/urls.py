from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve


def healthz(request):
    from django.db import connection
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


def robots(request):
    return HttpResponse("User-agent: *\nDisallow: /admin/\nDisallow: /instructor/\n",
                        content_type="text/plain")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", healthz),
    path("robots.txt", robots),
    path("accounts/", include("accounts.urls")),
    path("questionnaire/", include("questionnaire.urls")),
    path("scenario/", include("submissions.urls")),
    path("certificate/", include("certificates.urls")),
    path("leaderboard/", include("leaderboard.urls")),
    path("knowledge/", include("knowledge.urls")),
    path("instructor/", include("analytics.urls")),
    path("", include("scenarios.urls")),
]

if settings.SERVE_MEDIA:
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]

handler404 = "config.views.not_found"
handler500 = "config.views.server_error"
