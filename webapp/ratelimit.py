"""تحديد معدل محاولات الدخول — نافذة زمنية منزلقة في الذاكرة لكل عنوان IP.

مناسب لخادم واحد على الشبكة المحلية؛ يحمي من التخمين الآلي لكلمات المرور
بالإضافة إلى قفل الحساب المطبَّق داخل Service.login.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    """عدّاد محاولات لكل مفتاح (عادة "login:عنوان-IP") داخل نافذة زمنية."""

    def __init__(self, max_attempts: int = 10, window_seconds: int = 300):
        self.max_attempts = max(1, int(max_attempts))
        self.window_seconds = max(1, int(window_seconds))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, bucket: deque[float], now: float) -> None:
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()

    def allow(self, key: str) -> bool:
        """هل يُسمح بمحاولة جديدة؟ تُحتسب المحاولة فور السماح بها."""
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            self._prune(bucket, now)
            if len(bucket) >= self.max_attempts:
                return False
            bucket.append(now)
            return True

    def retry_after(self, key: str) -> int:
        """عدد الثواني قبل انقشاع النافذة والسماح بمحاولة جديدة."""
        now = time.monotonic()
        with self._lock:
            bucket = self._hits.get(key)
            if not bucket:
                return 0
            self._prune(bucket, now)
            if len(bucket) < self.max_attempts:
                return 0
            elapsed = now - bucket[0]
            return max(1, int(self.window_seconds - elapsed) + 1)

    def reset(self, key: str) -> None:
        """تصفير العدّاد — يُستدعى بعد دخول ناجح."""
        with self._lock:
            self._hits.pop(key, None)

    def cleanup(self) -> None:
        """حذف المفاتيح الخاملة لمنع تضخّم الذاكرة مع الزمن."""
        now = time.monotonic()
        with self._lock:
            stale = [
                key for key, bucket in self._hits.items()
                if not bucket or now - bucket[-1] > self.window_seconds
            ]
            for key in stale:
                del self._hits[key]


def parse_limit(value: str | int | None, default: str = "10/300") -> tuple[int, int]:
    """قراءة صيغة «عدد/ثوانٍ» (مثل 10/300) وإرجاع (العدد، النافذة)."""
    raw = str(value or default).strip()
    try:
        attempts, _, window = raw.partition("/")
        return max(1, int(attempts)), max(1, int(window or 300))
    except ValueError:
        return 10, 300
