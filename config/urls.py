from allauth.headless.account.views import ManagePhoneView
from allauth.headless.constants import Client
from allauth.idp.oidc import views as oauth_views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include
from django.urls import path
from django.views.decorators.http import require_http_methods
from django.views.generic import RedirectView

from apps.users.views import EmailView
from apps.users.views import PasswordChangeView
from apps.users.views import PasswordResetView
from apps.users.views import SessionsView
from apps.users.views import SignupView
from config.api import api

# allauth views replaced by the project's, each for the reason its class gives.
ALLAUTH_OVERRIDES = {
    "auth/password/reset": PasswordResetView,
    "auth/signup": SignupView,
    "auth/sessions": SessionsView,
    "account/email": EmailView,
    "account/password/change": PasswordChangeView,
}

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    # Before allauth's include, which mounts the same paths.
    *(
        path(f"_allauth/{client}/v1/{route}", view.as_api_view(client=Client(client)))
        for client in settings.HEADLESS_CLIENTS
        for route, view in ALLAUTH_OVERRIDES.items()
    ),
    # allauth 65.23.4 answers a method this view does not have with a 500.
    *(
        path(
            f"_allauth/{client}/v1/account/phone",
            require_http_methods(["GET", "POST"])(
                ManagePhoneView.as_api_view(client=Client(client))
            ),
        )
        for client in settings.HEADLESS_CLIENTS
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
