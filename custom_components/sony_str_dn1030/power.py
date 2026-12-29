"""Conservative power hints from the receiver's tuner transport."""
from __future__ import annotations


def tuner_power_hint(transport: str | None, uri: str | None,
                     tuner_seen: bool) -> tuple[bool | None, bool]:
    """Return a hint and whether the last active transport was the tuner.

    The receiver clears its URI in standby. Other sources can also have no
    media, so only infer standby after observing an active tuner.
    """
    if transport == "PLAYING" and uri in ("file://FM", "file://AM"):
        return True, True
    if uri and uri not in ("file://FM", "file://AM"):
        return None, False
    if transport == "NO_MEDIA_PRESENT" and uri == "" and tuner_seen:
        return False, True
    return None, tuner_seen
