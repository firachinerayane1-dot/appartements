"""Cache failures must not prevent booking or rendering pages."""
import logging
from time import monotonic
from django.core.cache.backends.redis import RedisCache
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

class ResilientRedisCache(RedisCache):
    def __init__(self, server, params):
        super().__init__(server, params)
        self._retry_after = 0

    def _failed(self):
        self._retry_after = monotonic() + 5
        logger.warning('Redis unavailable: cache operations paused for 5 seconds')

    def get(self, key, default=None, version=None):
        if monotonic() < self._retry_after:
            return default
        try:
            return super().get(key, default, version)
        except RedisError:
            self._failed()
            return default

    def set(self, key, value, timeout=300, version=None):
        if monotonic() < self._retry_after:
            return False
        try:
            return super().set(key, value, timeout, version)
        except RedisError:
            self._failed()
            return False

    def delete(self, key, version=None):
        if monotonic() < self._retry_after:
            return False
        try:
            return super().delete(key, version)
        except RedisError:
            self._failed()
            return False
