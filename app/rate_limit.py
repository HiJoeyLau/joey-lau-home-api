"""基于内存的滑动窗口限流：单 IP 10 次/小时。"""
from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple


class SlidingWindowRateLimiter:
    def __init__(self, limit: int, window_seconds: int = 3600) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def consume(self, key: str) -> Tuple[bool, int, int, int]:
        """返回 (是否放行, 剩余次数, 重置时间戳, 需等待秒数)。"""
        now = time.time()
        with self._lock:
            hits = self._hits[key]
            cutoff = now - self.window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= self.limit:
                reset_at = int(hits[0] + self.window_seconds)
                retry_after = max(1, math.ceil(hits[0] + self.window_seconds - now))
                return False, 0, reset_at, retry_after

            hits.append(now)
            reset_at = int(hits[0] + self.window_seconds)
            return True, self.limit - len(hits), reset_at, 0
