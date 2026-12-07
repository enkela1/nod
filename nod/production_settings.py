from pathlib import Path

from .settings import *

DEBUG = False
SECRET_KEY = (Path.home() / ".nod-django-secret").read_text().strip()
ALLOWED_HOSTS = ["nod.pythonanywhere.com"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
