from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


def build_event_envelope(
    event_type: str,
    room_id: str,
    data: dict[str, Any],
    sequence: int = 0,
    event_id: str | None = None,
) -> dict[str, Any]:
    return {
        "type": event_type,
        "event_id": event_id or str(uuid.uuid4()),
        "room_id": room_id,
        "server_timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
        "sequence": sequence,
        "data": data,
    }
