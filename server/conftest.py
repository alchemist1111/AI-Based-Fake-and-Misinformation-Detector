import pytest

from config.celery import app as celery_app


@pytest.fixture(autouse=True)
def _local_services(settings):
    """Tests need no Redis: rate limits are counted in memory and Celery tasks run inline."""
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    from django.core.cache import cache

    cache.clear()
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager = False