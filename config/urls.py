from allauth.headless.account.views import ManagePhoneView
from allauth.headless.constants import Client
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

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    # Before allauth's include, which mounts the same path: no 500 for a reset
    # requested for an unknown address (docs/api.md).
    *(
        path(
            f"_allauth/{client}/v1/auth/password/reset",
            PasswordResetView.as_api_view(client=Client(client)),
        )
        for client in settings.HEADLESS_CLIENTS
    ),
    # Same: no 500 for a primary address another account signs in with.
    *(
        path(
            f"_allauth/{client}/v1/account/email",
            EmailView.as_api_view(client=Client(client)),
        )
        for client in settings.HEADLESS_CLIENTS
    ),
    # Same: no 500 when two signups for one address race (docs/api.md).
    *(
        path(
            f"_allauth/{client}/v1/auth/signup",
            SignupView.as_api_view(client=Client(client)),
        )
        for client in settings.HEADLESS_CLIENTS
    ),
    # Same: a wrong current password is a security event (docs/security.md).
    *(
        path(
            f"_allauth/{client}/v1/account/password/change",
            PasswordChangeView.as_api_view(client=Client(client)),
        )
        for client in settings.HEADLESS_CLIENTS
    ),
    # Same: an opaque id per session, not the row's integer primary key
    # (docs/security.md#session-list).
    *(
        path(
            f"_allauth/{client}/v1/auth/sessions",
            SessionsView.as_api_view(client=Client(client)),
        )
        for client in settings.HEADLESS_CLIENTS
    ),
    # Same: allauth 65.23.4 answers a method this view does not have with a 500.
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
