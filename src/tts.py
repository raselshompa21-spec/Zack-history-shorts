"""Text-to-speech narration generator using edge-tts with word-level timings."""

from __future__ import annotations

import asyncio
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List

import edge_tts

DEFAULT_VOICES = {
    "en": "en-US-ChristopherNeural",
    "bn": "bn-BD-PradeepNeural",
}


@dataclass
class WordTiming:
    text: str
    start: float  # seconds
    end: float    # seconds


def probe_duration(media_path: Path) -> float:
    """Return media duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(media_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def _estimate_word_timings(text: str, duration: float) -> List[WordTiming]:
    """Fallback proportional word timing estimator when WordBoundary is absent."""
    words = [w for w in text.split() if w.strip()]
    if not words or duration <= 0:
        return []
    weights = [max(len(w), 2) for w in words]
    total = sum(weights)
    cursor = 0.0
    timings: List[WordTiming] = []
    for word, weight in zip(words, weights):
        span = duration * (weight / total)
        timings.append(WordTiming(text=word, start=cursor, end=cursor + span))
        cursor += span
    return timings


async def _synthesize_async(
    text: str,
    output_mp3: Path,
    voice: str,
    rate: str = "+4%",
    pitch: str = "-2Hz",
) -> List[WordTiming]:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    timings: List[WordTiming] = []
    with output_mp3.open("wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                # edge-tts reports offset/duration in 100-nanosecond ticks
                start = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                word_text = str(chunk.get("text", "")).strip()
                if word_text:
                    timings.append(
                        WordTiming(text=word_text, start=start, end=start + max(dur, 0.06))
                    )
    return timings


def synthesize_narration(
    text: str,
    output_mp3: Path,
    language: str = "en",
    voice: str | None = None,
    rate: str = "+4%",
    pitch: str = "-2Hz",
) -> tuple[float, List[WordTiming]]:
    """Generate MP3 narration and return (duration_seconds, word_timings)."""
    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    selected_voice = voice or DEFAULT_VOICES.get(language, DEFAULT_VOICES["en"])
    timings = asyncio.run(
        _synthesize_async(
            text=text,
            output_mp3=output_mp3,
            voice=selected_voice,
            rate=rate,
            pitch=pitch,
        )
    )
    duration = probe_duration(output_mp3)
    if not timings:
        timings = _estimate_word_timings(text, duration)
    else:
        # Clamp word end times within the probed audio duration
        for item in timings:
            item.start = max(0.0, min(item.start, duration))
            item.end = max(item.start + 0.04, min(item.end, duration))
    return duration, timings
