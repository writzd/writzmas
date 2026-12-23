from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from jeopardy.views import serve_media

admin.site.site_header = "Writzmas Jeopardy"
admin.site.site_title = "Writzmas Jeopardy"
admin.site.index_title = "Question bank admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("jeopardy.urls")),
]

if settings.SERVE_MEDIA:
    urlpatterns.append(re_path(r"^media/(?P<path>.+)$", serve_media))
