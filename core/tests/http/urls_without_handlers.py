"""
The project's routes without config/urls.py's handler400/403/404/500.

A test URLconf often declares only the routes it needs, and Django then answers
an error with its own HTML handlers.
"""

from __future__ import annotations

from config import urls as project_urls

urlpatterns = [*project_urls.urlpatterns]
