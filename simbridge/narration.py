"""Timed, portable voiceover scripts for simulation playback."""

import base64
import binascii
import re
from math import isfinite


def narration_cue(start, end, text, *, audio=None):
    """Create a cue in simulation seconds, optionally with embedded audio."""
    if any(isinstance(t, bool) or not isinstance(t, (int, float)) or not isfinite(t)
           for t in (start, end)) or not 0 <= start < end:
        raise ValueError("Narration times must satisfy 0 <= start < end")
    if not isinstance(text, str) or not text.strip() or len(text) > 1500:
        raise ValueError("Narration text must contain 1 to 1500 characters")
    cue = {"start": float(start), "end": float(end), "text": text}
    if audio is not None:
        if not isinstance(audio, str) or len(audio) > 7_000_000:
            raise ValueError("Audio must be an embedded data URL of at most 5 MB")
        match = re.fullmatch(r"data:audio/(mpeg|wav|ogg|mp4|webm);base64,([A-Za-z0-9+/=]+)", audio)
        if not match:
            raise ValueError("Audio must be a base64 MPEG, WAV, OGG, MP4 or WebM data URL")
        try:
            decoded = base64.b64decode(match[2], validate=True)
        except binascii.Error as exc:
            raise ValueError("Invalid base64 audio") from exc
        if not decoded or len(decoded) > 5_000_000:
            raise ValueError("Audio must contain at most 5 MB")
        cue["audio"] = audio
    return cue


def narration_script(cues, *, language="en-US"):
    """Build a JSON-ready script with ordered, non-overlapping cues."""
    if not isinstance(language, str) or not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", language):
        raise ValueError("Use a language tag such as en-US")
    items = [narration_cue(**cue) for cue in cues]
    items.sort(key=lambda cue: cue["start"])
    if any(b["start"] < a["end"] for a, b in zip(items, items[1:])):
        raise ValueError("Narration cues must not overlap")
    if sum(len(c.get("audio", "")) for c in items) > 10_000_000:
        raise ValueError("Embedded narration audio exceeds the 7.5 MB total limit")
    return {"language": language, "cues": items}
