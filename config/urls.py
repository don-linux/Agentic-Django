from allauth.headless.constants import Client
from allauth.idp.oidc import views as oauth_views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from apps.users.views import EmailView, PasswordChangeView, PhoneView, SignupView
from config.api import api

# allauth views replaced by the project's, each for the reason its class gives.
ALLAUTH_OVERRIDES = {
    "auth/signup": SignupView,
    "account/email": EmailView,
    "account/password/change": PasswordChangeView,
    "account/phone": PhoneView,
}

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    # Before allauth's include, which mounts the same paths.
    *(
        path(f"_allauth/{client}/v1/{route}", view.as_api_view(client=Client(client)))
        for client in settings.HEADLESS_CLIENTS
        for route, view in ALLAUTH_OVERRIDES.items()
    ),
    path("_allauth/", include("allauth.headless.urls")),
    # The two OAuth endpoints another server needs (docs/clients.md#another-server),
    # not allauth.idp.urls: its consent and logout pages are HTML.
    path("identity/o/api/token", oauth_views.token),
    path("identity/o/api/revoke", oauth_views.revoke),
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
]

urlpatterns += [
    # Ninja serves the schema and the docs under it too.
    path("api/v1/", api.urls),
]

# Same JSON body as the API. See docs/api.md#errors.
handler400 = "core.errors.bad_request"
handler403 = "core.errors.permission_denied"
handler404 = "core.errors.page_not_found"
handler500 = "core.errors.server_error"

if settings.DEBUG:
    urlpatterns += [
        path(
            "",
            RedirectView.as_view(url=f"/{settings.ADMIN_URL}", permanent=False),
        ),
    ]
