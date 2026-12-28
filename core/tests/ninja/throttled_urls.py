"""
The project's URLconf with global throttles a test can reach: anon 100/min, user 2/min.

A throttle reads its rate once, when it is built (core/api/throttling.py), and
the test settings raise anon and user out of reach. The throttled_api fixture
(conftest.py) serves this URLconf: the routers mounted again on an API built
with these rates, in front of the project's routes. Ninja routers are templates
that several APIs can mount (django-ninja 1.8.0 ninja/router.py).
"""

from django.urls import path
from ninja import NinjaAPI

from apps.users.api.views import router as users_router
from config import urls as project_urls
from core.api.auth import API_AUTH
from core.api.exceptions import register_exception_handlers
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle

ANON_RATE = "100/min"
USER_RATE = "2/min"

api = NinjaAPI(
    # Its own namespace: reverse("api:...") still finds the project API's
    # routes below, which have the same paths.
    urls_namespace="throttled-api",
    auth=API_AUTH,
    throttle=[AnonThrottle(ANON_RATE), UserThrottle(USER_RATE)],
)
register_exception_handlers(api)
api.add_router("/users/", users_router)

# First, so it answers /api/v1/ before the project API does.
urlpatterns = [path("api/v1/", api.urls), *project_urls.urlpatterns]
handler400 = project_urls.handler400
handler403 = project_urls.handler403
handler404 = project_urls.handler404
handler500 = project_urls.handler500
