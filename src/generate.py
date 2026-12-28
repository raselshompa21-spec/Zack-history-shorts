"""CLI pipeline to render Zack-style vertical (9:16) History Shorts MP4 videos."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List

from .captions import build_ass_subtitles
from .tts import WordTiming, synthesize_narration
from .visuals import generate_fallback_card

WIDTH = 1080
HEIGHT = 1920
FPS = 30
SCENE_TAIL_PAD = 0.24


def _run(cmd: List[str]) -> None:
    subprocess.run(cmd, check=True)


def _motion_expr(motion: str, frames: int) -> str:
    denom = max(frames - 1, 1)
    if motion == "zoom_out":
        return (
            f"zoompan=z='max(1.12-0.12*(on/{denom}),1.0)'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        )
    if motion == "pan_left":
        return (
            f"zoompan=z='1.10'"
            f":x='(iw-iw/zoom)*(1-on/{denom})':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        )
    if motion == "pan_right":
        return (
            f"zoompan=z='1.10'"
            f":x='(iw-iw/zoom)*(on/{denom})':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        )
    # Default: smooth slow zoom in
    return (
        f"zoompan=z='min(1.0+0.12*(on/{denom}),1.12)'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    )


def _render_scene_clip(
    image_path: Path,
    audio_path: Path,
    output_mp4: Path,
    duration: float,
    motion: str,
) -> float:
    frames = max(int(math.ceil(duration * FPS)), FPS)
    exact_dur = frames / FPS
    fade_out_start = max(0.0, exact_dur - 0.16)

    vf = ",".join(
        [
            "scale=2160:3840:force_original_aspect_ratio=increase",
            "crop=2160:3840",
            _motion_expr(motion, frames),
            "eq=contrast=1.06:saturation=1.10:brightness=-0.02",
            "vignette=PI/5.2",
            "fade=t=in:st=0:d=0.16",
            f"fade=t=out:st={fade_out_start:.3f}:d=0.16",
            "format=yuv420p",
        ]
    )

    af = f"apad=whole_dur={exact_dur:.3f},aresample=48000"

    _run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-vf",
            vf,
            "-af",
            af,
            "-frames:v",
            str(frames),
            "-t",
            f"{exact_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-r",
            str(FPS),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ac",
            "2",
            str(output_mp4),
        ]
    )
    return exact_dur


def _build_bgm_wav(output_wav: Path, duration: float) -> None:
    """Synthesize a subtle dark cinematic drone bed with ffmpeg (no external files)."""
    fade_out_start = max(0.0, duration - 1.2)
    filter_complex = (
        f"sine=frequency=55:duration={duration:.3f}[s1];"
        f"sine=frequency=82.41:duration={duration:.3f}[s2];"
        f"anoisesrc=color=brown:duration={duration:.3f}:amplitude=0.04[n];"
        "[s1]volume=0.08[v1];"
        "[s2]volume=0.04[v2];"
        "[n]lowpass=f=180,volume=0.22[vn];"
        "[v1][v2][vn]amix=inputs=3:normalize=0,"
        f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.3f}:d=1.2,"
        "aresample=48000[out]"
    )
    _run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-t",
            f"{duration:.3f}",
            "-ac",
            "2",
            str(output_wav),
        ]
    )


def _escape_subtitles_path(path: Path) -> str:
    # Escape characters special to ffmpeg's filtergraph parser
    return str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def render_story(
    story_path: Path,
    output_path: Path | None = None,
    keep_temp: bool = False,
) -> Path:
    """Render a story JSON file into a finished vertical MP4 short."""
    story_path = story_path.resolve()
    project_root = story_path.parent.parent if story_path.parent.name == "stories" else Path.cwd()
    data = json.loads(story_path.read_text(encoding="utf-8"))

    slug = data.get("slug") or story_path.stem
    title = data.get("title", "")
    language = data.get("language", "en")
    voice = data.get("voice")
    rate = data.get("rate", "+4%")
    pitch = data.get("pitch", "-2Hz")
    use_bgm = bool(data.get("bgm", True))
    scenes = data.get("scenes", [])
    if not scenes:
        raise ValueError(f"No scenes found in {story_path}")

    final_output = (output_path or (project_root / "output" / f"{slug}.mp4")).resolve()
    final_output.parent.mkdir(parents=True, exist_ok=True)

    work_dir = Path(tempfile.mkdtemp(prefix=f"zack_{slug}_"))
    try:
        clip_paths: List[Path] = []
        all_timings: List[WordTiming] = []
        timeline_offset = 0.0
        motions_cycle = ["zoom_in", "pan_right", "zoom_out", "pan_left"]

        print(f"Rendering '{title or slug}' ({len(scenes)} scenes, lang={language})...")

        for idx, scene in enumerate(scenes):
            narration = str(scene["narration"]).strip()
            motion = scene.get("motion") or motions_cycle[idx % len(motions_cycle)]
            scene_audio = work_dir / f"scene_{idx:02d}.mp3"

            audio_dur, word_timings = synthesize_narration(
                text=narration,
                output_mp3=scene_audio,
                language=language,
                voice=scene.get("voice") or voice,
                rate=scene.get("rate") or rate,
                pitch=scene.get("pitch") or pitch,
            )

            img_rel = scene.get("image")
            candidate = (project_root / img_rel) if img_rel else None
            if candidate and candidate.exists():
                image_path = candidate
            else:
                image_path = work_dir / f"scene_{idx:02d}_fallback.jpg"
                generate_fallback_card(
                    output_path=image_path,
                    prompt_text=scene.get("visual_prompt") or narration,
                    scene_index=idx,
                    language=language,
                )

            target_dur = audio_dur + float(scene.get("pad_after", SCENE_TAIL_PAD))
            scene_clip = work_dir / f"scene_{idx:02d}.mp4"
            actual_dur = _render_scene_clip(
                image_path=image_path,
                audio_path=scene_audio,
                output_mp4=scene_clip,
                duration=target_dur,
                motion=motion,
            )
            clip_paths.append(scene_clip)

            for wt in word_timings:
                all_timings.append(
                    WordTiming(
                        text=wt.text,
                        start=timeline_offset + wt.start,
                        end=timeline_offset + wt.end,
                    )
                )
            print(f"  Scene {idx + 1}/{len(scenes)}: {actual_dur:.2f}s ({motion})")
            timeline_offset += actual_dur

        concat_list = work_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in clip_paths) + "\n",
            encoding="utf-8",
        )
        merged_mp4 = work_dir / "merged.mp4"
        _run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(merged_mp4),
            ]
        )

        ass_path = work_dir / "captions.ass"
        build_ass_subtitles(
            output_ass=ass_path,
            word_timings=all_timings,
            language=language,
            title=data.get("hook_badge", title),
            title_duration=min(2.6, timeline_offset * 0.4),
        )
        escaped_ass = _escape_subtitles_path(ass_path)

        cmd = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(merged_mp4),
        ]

        if use_bgm:
            bgm_wav = work_dir / "bgm.wav"
            _build_bgm_wav(bgm_wav, timeline_offset)
            cmd += [
                "-i",
                str(bgm_wav),
                "-vf",
                f"ass={escaped_ass}:shaping=complex",
                "-filter_complex",
                "[0:a]volume=1.08[vox];[1:a]volume=0.35[bed];[vox][bed]amix=inputs=2:duration=first:normalize=0[aout]",
                "-map",
                "0:v",
                "-map",
                "[aout]",
            ]
        else:
            cmd += ["-vf", f"ass={escaped_ass}:shaping=complex"]

        cmd += [
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(final_output),
        ]
        _run(cmd)
        print(f"Done! Saved video ({timeline_offset:.2f}s): {final_output}")
        return final_output
    finally:
        if keep_temp:
            print(f"Temp files kept at: {work_dir}")
        else:
            shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a vertical (9:16) Zack-style History Short video from a story JSON."
    )
    parser.add_argument("story", type=Path, help="Path to story JSON file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional output MP4 path (defaults to output/<slug>.mp4)",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Keep intermediate scene clips, audio, and ASS subtitles",
    )
    args = parser.parse_args()
    render_story(args.story, output_path=args.output, keep_temp=args.keep_temp)


if __name__ == "__main__":
    main()
