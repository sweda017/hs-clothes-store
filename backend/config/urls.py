from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path
from django.views.static import serve as static_serve

admin.site.site_header = "HS Clothes Store · Admin"
admin.site.site_title = "HS Clothes Store"
admin.site.index_title = "Store management (Chennai)"


def spa(request, *args, **kwargs):
    """Serve the React app for any non-API route (client-side routing)."""
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(open(index, "rb"), content_type="text/html")
    return HttpResponse(
        "<h2>HS Clothes Store API is running.</h2>"
        "<p>The React site has not been built yet. Run <code>npm run build</code> in "
        "<code>frontend/</code>, or open the dev site at http://localhost:5173.</p>"
        "<p><a href='/admin/'>Admin</a> · <a href='/api/clothing/products/'>Products API</a></p>"
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/clothing/", include("clothing.urls")),
    re_path(r"^media/(?P<path>.*)$", static_serve, {"document_root": settings.MEDIA_ROOT}),
    re_path(r"^(?!api/|admin/|media/|static/).*$", spa),
]
