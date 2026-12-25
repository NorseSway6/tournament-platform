import hashlib
from functools import wraps

from django.core.cache import cache


def cache_public_result(timeout: int = 300):
    """Кэширует результат публичного Ninja route с ключом из полного URL запроса."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            request_key = f"{request.path}?{request.META.get('QUERY_STRING', '')}"
            digest = hashlib.sha256(request_key.encode()).hexdigest()
            cache_key = f"public-api:v1:{digest}"
            missing = object()
            result = cache.get(cache_key, missing)
            if result is not missing:
                return result
            result = view_func(request, *args, **kwargs)
            cache.set(cache_key, result, timeout=timeout)
            return result

        return wrapped

    return decorator
