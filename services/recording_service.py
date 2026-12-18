from __future__ import annotations

from collections import deque
import logging
from typing import Deque, Optional, Set

logger = logging.getLogger(__name__)


class RecordingService:
    """Validates recording webhook payloads and deduplicates repeated provider callbacks."""

    def __init__(self, max_seen: int = 500) -> None:
        self._seen_order: Deque[str] = deque(maxlen=max_seen)
        self._seen_ids: Set[str] = set()

    def is_duplicate_event(self, recording_id: str) -> bool:
        if not recording_id:
            return False
        if recording_id in self._seen_ids:
            return True
        if len(self._seen_order) == self._seen_order.maxlen:
            oldest = self._seen_order.popleft()
            self._seen_ids.discard(oldest)
        self._seen_order.append(recording_id)
        self._seen_ids.add(recording_id)
        return False

    @staticmethod
    def is_valid_recording(
        recording_id: str,
        recording_url: Optional[str],
        duration_seconds: int,
        status: str,
    ) -> bool:
        if status.lower() in {"failed", "absent", "deleted"}:
            return False
        if not recording_id or not recording_url:
            return False
        if duration_seconds < 2:
            logger.info("Ignoring empty/silent recording %s (duration=%ss)", recording_id, duration_seconds)
            return False
        return True


recording_service = RecordingService()
