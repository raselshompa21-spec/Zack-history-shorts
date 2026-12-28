"""ASS subtitle generator for Zack-style bold animated captions (EN & BN)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence

from .tts import WordTiming

FONT_BY_LANG = {
    "en": "Noto Sans",
    "bn": "Noto Sans Bengali",
}


def _ass_time(seconds: float) -> str:
    """Format seconds as ASS timestamp H:MM:SS.cc."""
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis >= 100:
        secs += 1
        centis -= 100
    if secs >= 60:
        minutes += 1
        secs -= 60
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _escape_ass(text: str) -> str:
    """Escape characters that conflict with ASS override tags."""
    return (
        text.replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\n", " ")
        .strip()
    )


def _chunk_words(
    words: Sequence[WordTiming],
    max_words: int = 4,
    max_chars: int = 24,
) -> List[List[WordTiming]]:
    """Group consecutive words into punchy short-form caption lines."""
    chunks: List[List[WordTiming]] = []
    current: List[WordTiming] = []
    char_count = 0

    for word in words:
        wlen = len(word.text)
        should_break = bool(current) and (
            len(current) >= max_words or (char_count + wlen + 1) > max_chars
        )
        if should_break:
            chunks.append(current)
            current = []
            char_count = 0
        current.append(word)
        char_count += wlen + (1 if len(current) > 1 else 0)

        # Break early after strong sentence punctuation for natural rhythm
        if word.text.endswith((".", "!", "?", "।", "—", ";")):
            chunks.append(current)
            current = []
            char_count = 0

    if current:
        chunks.append(current)
    return chunks


def build_ass_subtitles(
    output_ass: Path,
    word_timings: Sequence[WordTiming],
    language: str = "en",
    title: str | None = None,
    title_duration: float = 2.6,
    uppercase_en: bool = True,
) -> Path:
    """Write a styled 1080x1920 ASS subtitle file with active-word highlight."""
    font_name = FONT_BY_LANG.get(language, FONT_BY_LANG["en"])
    font_size = 76 if language == "en" else 70
    title_size = 62 if language == "en" else 58

    # ASS colors are &HAABBGGRR&
    white = r"&H00FFFFFF&"
    highlight_gold = r"&H001CE0FF&"  # #FFE01C in BGR

    header = f"""[Script Info]
Title: Zack History Shorts Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font_name},{font_size},&H00FFFFFF,&H001CE0FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,7,4,2,80,80,410,1
Style: TitleBadge,{font_name},{title_size},&H00FFFFFF,&H001CE0FF,&H00080808,&HA0000000,-1,0,0,0,100,100,0,0,3,18,0,8,70,70,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header.rstrip()]

    if title and title.strip():
        clean_title = _escape_ass(title.upper() if (language == "en" and uppercase_en) else title)
        fade_title = r"{\fad(150,300)}" + clean_title
        lines.append(
            f"Dialogue: 2,{_ass_time(0.05)},{_ass_time(title_duration)},TitleBadge,,0,0,0,,{fade_title}"
        )

    chunks = _chunk_words(
        word_timings,
        max_words=3 if language == "en" else 3,
        max_chars=22 if language == "en" else 26,
    )

    for chunk in chunks:
        chunk_end = chunk[-1].end
        for active_idx, active_word in enumerate(chunk):
            start_t = active_word.start
            if active_idx + 1 < len(chunk):
                end_t = max(active_word.end, chunk[active_idx + 1].start)
            else:
                end_t = max(chunk_end, start_t + 0.18)

            rendered_parts = []
            for idx, word in enumerate(chunk):
                token = _escape_ass(
                    word.text.upper() if (language == "en" and uppercase_en) else word.text
                )
                if idx == active_idx:
                    rendered_parts.append(
                        rf"{{\c{highlight_gold}\fscx108\fscy108}}{token}{{\c{white}\fscx100\fscy100}}"
                    )
                else:
                    rendered_parts.append(token)
            text_line = " ".join(rendered_parts)
            lines.append(
                f"Dialogue: 1,{_ass_time(start_t)},{_ass_time(end_t)},Caption,,0,0,0,,{text_line}"
            )

    output_ass.parent.mkdir(parents=True, exist_ok=True)
    output_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_ass
