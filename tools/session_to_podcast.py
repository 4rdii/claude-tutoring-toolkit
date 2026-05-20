"""Convert a session markdown file into a podcast-style MP3 via edge-tts.

Pipeline:
    markdown  → block parse  → script (list of (voice, text))
              → edge-tts synth per segment
              → ffmpeg concat → MP3 + .cue chapter sheet

Defaults to a two-voice format: a host voice does section transitions and
intros/outros; an expert voice delivers the body. Use --single for a
single-voice straight read.

Stripped from speech (kept in PDF only): code blocks, SVG, tables, inline
math, display math. Links keep their text and drop the URL.

Pronunciation rules from anim_engine.PRONUNCIATION_FIXES apply. Pass
--pronounce KEY=VALUE for ad-hoc additions, repeatable. Example:
    --pronounce "OFI=O F I" --pronounce "LVR=L V R"

Examples:
    python tools/session_to_podcast.py examples/example-session.md
    python tools/session_to_podcast.py path/to/session.md --single
    python tools/session_to_podcast.py path/to/session.md \\
        --host-voice en-US-JennyNeural --expert-voice en-US-BrianNeural

Requires: edge-tts (pip), ffmpeg + ffprobe (system).
"""
from __future__ import annotations

import argparse
import asyncio
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from anim_engine import fix_pronunciation  # noqa: E402


# Microsoft Edge neural voices. Mix-and-match with --host-voice/--expert-voice.
DEFAULT_HOST_VOICE = "en-US-AriaNeural"      # versatile female, hosts well
DEFAULT_EXPERT_VOICE = "en-US-AndrewNeural"  # warm conversational male


@dataclass
class Segment:
    voice: str
    text: str
    is_chapter_start: bool = False
    chapter_title: str = ""


# ---------------- Markdown → blocks ----------------

def parse_blocks(md_text: str):
    """Yield (kind, payload, level) for each top-level block."""
    lines = md_text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]

        # fenced block (code / svg / etc.)
        if line.lstrip().startswith("```"):
            fence_info = line.strip().strip("`").strip()
            j = i + 1
            while j < len(lines) and not lines[j].lstrip().startswith("```"):
                j += 1
            kind = "svg" if fence_info.lower().startswith("svg") else "code"
            yield (kind, "\n".join(lines[i + 1:j]), 0)
            i = j + 1
            continue

        # display math: $$...$$ block
        if line.strip().startswith("$$"):
            stripped = line.strip()
            if stripped.endswith("$$") and len(stripped) > 4:
                yield ("math_display", stripped.strip("$"), 0)
                i += 1
                continue
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].strip().endswith("$$"):
                buf.append(lines[j])
                j += 1
            yield ("math_display", "\n".join(buf), 0)
            i = j + 1
            continue

        # heading
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            yield ("heading", m.group(2).strip(), len(m.group(1)))
            i += 1
            continue

        # horizontal rule
        if re.match(r"^-{3,}\s*$", line):
            yield ("hr", "", 0)
            i += 1
            continue

        # table (line starts with |)
        if line.strip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            yield ("table", "\n".join(lines[i:j]), 0)
            i = j
            continue

        # bullet list (- or *)
        if re.match(r"^\s*[-*]\s+", line):
            j = i
            buf = []
            while j < len(lines) and (
                re.match(r"^\s*[-*]\s+", lines[j]) or
                (lines[j].startswith("  ") and lines[j].strip())
            ):
                buf.append(lines[j])
                j += 1
            yield ("bullet_list", "\n".join(buf), 0)
            i = j
            continue

        # numbered list
        if re.match(r"^\s*\d+\.\s+", line):
            j = i
            buf = []
            while j < len(lines) and (
                re.match(r"^\s*\d+\.\s+", lines[j]) or
                (lines[j].startswith("   ") and lines[j].strip())
            ):
                buf.append(lines[j])
                j += 1
            yield ("numbered_list", "\n".join(buf), 0)
            i = j
            continue

        # blank line
        if not line.strip():
            i += 1
            continue

        # paragraph: gather until blank or block boundary
        j = i
        while j < len(lines) and lines[j].strip() and not (
            lines[j].lstrip().startswith("```") or
            re.match(r"^#{1,6}\s", lines[j]) or
            re.match(r"^\s*[-*]\s", lines[j]) or
            re.match(r"^\s*\d+\.\s", lines[j]) or
            lines[j].strip().startswith("|") or
            lines[j].strip().startswith("$$") or
            re.match(r"^-{3,}\s*$", lines[j])
        ):
            j += 1
        yield ("paragraph", " ".join(l.strip() for l in lines[i:j]), 0)
        i = j


# ---------------- Inline cleanup for speech ----------------

def strip_inline_for_speech(text: str) -> str:
    text = re.sub(r"\$\$[^$]+\$\$", " ", text)
    text = re.sub(r"\$[^$\n]+\$", " ", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = text.replace("|", " ").replace("[", "").replace("]", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_bullet_block(raw: str) -> list[str]:
    items: list[str] = []
    current: list[str] = []
    for line in raw.split("\n"):
        m = re.match(r"^\s*[-*]\s+(.*)", line)
        if m:
            if current:
                items.append(" ".join(current))
                current = []
            current.append(m.group(1))
        elif line.strip():
            current.append(line.strip())
    if current:
        items.append(" ".join(current))
    return [strip_inline_for_speech(x) for x in items if x.strip()]


# ---------------- Script construction ----------------

CHAPTER_INTRO_TEMPLATES = [
    "Next up, {title}.",
    "On to {title}.",
    "Let's move into {title}.",
    "Now, {title}.",
]


def build_script(
    md_path: pathlib.Path,
    host_voice: str,
    expert_voice: str,
    single_voice: bool,
) -> list[Segment]:
    md_text = md_path.read_text()
    segments: list[Segment] = []
    body_voice = host_voice if single_voice else expert_voice

    title_match = re.search(r"^#\s+(.+)$", md_text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else md_path.stem
    intro_title = re.sub(r"^Session\s+\d+\s*[—-]\s*", "", title)

    segments.append(Segment(
        host_voice,
        f"Welcome. This is a learning session on {intro_title}. "
        "It pairs with a PDF that has the full text, formulas, and diagrams. "
        "Let's get into it.",
        is_chapter_start=True,
        chapter_title="Intro",
    ))

    chapter_counter = 0
    skipped = {"code": 0, "svg": 0, "table": 0, "math_display": 0}

    for kind, payload, level in parse_blocks(md_text):
        if kind == "heading":
            if level == 1:
                continue
            if level == 2:
                chapter_counter += 1
                clean = strip_inline_for_speech(payload)
                template = CHAPTER_INTRO_TEMPLATES[
                    (chapter_counter - 1) % len(CHAPTER_INTRO_TEMPLATES)
                ]
                segments.append(Segment(
                    host_voice,
                    template.format(title=clean) + ".",
                    is_chapter_start=True,
                    chapter_title=clean,
                ))
            elif level == 3:
                clean = strip_inline_for_speech(payload)
                segments.append(Segment(host_voice, clean + "."))
            continue

        if kind == "paragraph":
            clean = strip_inline_for_speech(payload)
            if clean:
                segments.append(Segment(body_voice, clean))
            continue

        if kind == "bullet_list":
            items = normalize_bullet_block(payload)
            if items:
                joined = ". ".join(items)
                segments.append(Segment(body_voice, joined + "."))
            continue

        if kind == "numbered_list":
            items = []
            for line in payload.split("\n"):
                m = re.match(r"^\s*\d+\.\s+(.*)", line)
                if m:
                    items.append(strip_inline_for_speech(m.group(1)))
            items = [t for t in items if t]
            if items:
                numbered = ". ".join(f"{i+1}. {t}" for i, t in enumerate(items))
                segments.append(Segment(body_voice, numbered + "."))
            continue

        if kind in ("code", "svg", "table", "math_display"):
            skipped[kind] += 1
            continue

    segments.append(Segment(
        host_voice,
        "That's the end of this session. "
        "Code, diagrams, and formulas were skipped — those are in the PDF. "
        "Thanks for listening.",
        is_chapter_start=True,
        chapter_title="Outro",
    ))

    print(
        f"[script] {len(segments)} segments | skipped: "
        f"{skipped['code']} code, {skipped['svg']} svg, "
        f"{skipped['table']} table, {skipped['math_display']} math",
        file=sys.stderr,
    )
    return segments


# ---------------- Synthesis & assembly ----------------

async def synth_segment(voice: str, text: str, out_path: pathlib.Path,
                        rate: str = "+0%") -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(str(out_path))


def get_audio_duration(path: pathlib.Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def make_silence_mp3(duration: float, out_path: pathlib.Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi",
         "-i", "anullsrc=channel_layout=mono:sample_rate=24000",
         "-t", f"{duration}",
         "-c:a", "libmp3lame", "-b:a", "96k",
         str(out_path)],
        check=True, capture_output=True,
    )


def write_cue_sheet(cue_path: pathlib.Path, mp3_filename: str,
                    title: str, chapters: list[tuple[float, str]]) -> None:
    def fmt(t: float) -> str:
        total_frames = int(round(t * 75))
        mm = total_frames // (75 * 60)
        ss = (total_frames // 75) % 60
        ff = total_frames % 75
        return f"{mm:02d}:{ss:02d}:{ff:02d}"

    lines = [
        f'TITLE "{title}"',
        f'FILE "{mp3_filename}" MP3',
    ]
    for i, (offset, name) in enumerate(chapters, start=1):
        safe_name = name.replace('"', "'")
        lines.append(f"  TRACK {i:02d} AUDIO")
        lines.append(f'    TITLE "{safe_name}"')
        lines.append(f"    INDEX 01 {fmt(offset)}")
    cue_path.write_text("\n".join(lines) + "\n")


async def main_async(args: argparse.Namespace) -> pathlib.Path:
    md_path = pathlib.Path(args.session_md).resolve()
    if not md_path.exists():
        raise FileNotFoundError(md_path)

    extra_rules: list[tuple[str, str]] = []
    for kv in (args.pronounce or []):
        if "=" in kv:
            k, v = kv.split("=", 1)
            extra_rules.append((rf"\b{re.escape(k)}\b", v))

    segments = build_script(
        md_path,
        host_voice=args.host_voice,
        expert_voice=args.expert_voice,
        single_voice=args.single,
    )

    for seg in segments:
        seg.text = fix_pronunciation(seg.text, extra_rules)

    out_mp3 = pathlib.Path(args.out).resolve()
    out_mp3.parent.mkdir(parents=True, exist_ok=True)

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="podcast_"))
    try:
        seg_files: list[pathlib.Path] = []
        for i, seg in enumerate(segments):
            mp3 = tmp / f"seg_{i:04d}.mp3"
            await synth_segment(seg.voice, seg.text, mp3, rate=args.rate)
            seg_files.append(mp3)
            voice_tag = seg.voice.split("-")[-1].replace("Neural", "")
            preview = seg.text[:64] + ("…" if len(seg.text) > 64 else "")
            print(f"  [{i+1:>3}/{len(segments)}] {voice_tag:<10} {preview}",
                  file=sys.stderr)

        sil_short = tmp / "sil_short.mp3"
        sil_long = tmp / "sil_long.mp3"
        make_silence_mp3(args.between_pause, sil_short)
        make_silence_mp3(args.chapter_pause, sil_long)

        concat_list = tmp / "concat.txt"
        with open(concat_list, "w") as f:
            for i, seg in enumerate(segments):
                if i > 0:
                    gap_file = sil_long if seg.is_chapter_start else sil_short
                    f.write(f"file '{gap_file.absolute()}'\n")
                f.write(f"file '{seg_files[i].absolute()}'\n")

        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
             "-i", str(concat_list),
             "-c:a", "libmp3lame", "-b:a", "128k",
             str(out_mp3)],
            check=True, capture_output=True,
        )

        if not args.no_cue:
            cursor = 0.0
            chapters: list[tuple[float, str]] = []
            for i, seg in enumerate(segments):
                if i > 0:
                    cursor += args.chapter_pause if seg.is_chapter_start else args.between_pause
                if seg.is_chapter_start:
                    chapters.append((cursor, seg.chapter_title))
                cursor += get_audio_duration(seg_files[i])

            cue_path = out_mp3.with_suffix(".cue")
            write_cue_sheet(cue_path, out_mp3.name, md_path.stem, chapters)
            print(f"-> {cue_path}", file=sys.stderr)

        total = get_audio_duration(out_mp3)
        mm, ss = divmod(int(round(total)), 60)
        print(f"-> {out_mp3}  ({mm}:{ss:02d})")
        return out_mp3
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("session_md", help="Path to the session markdown file")
    p.add_argument("--out", default=None,
                   help="Output MP3 path. Default: out/podcast-<basename>.mp3")
    p.add_argument("--single", action="store_true",
                   help="Single voice (host only). Default is two-voice host/expert.")
    p.add_argument("--host-voice", default=DEFAULT_HOST_VOICE,
                   help=f"Edge-TTS host voice. Default: {DEFAULT_HOST_VOICE}")
    p.add_argument("--expert-voice", default=DEFAULT_EXPERT_VOICE,
                   help=f"Edge-TTS expert voice. Default: {DEFAULT_EXPERT_VOICE}")
    p.add_argument("--rate", default="+0%",
                   help="Speech rate, e.g. '+0%%', '-10%%', '+15%%'. Default: +0%%")
    p.add_argument("--between-pause", type=float, default=0.35,
                   help="Pause (s) between segments. Default: 0.35")
    p.add_argument("--chapter-pause", type=float, default=0.9,
                   help="Pause (s) at chapter boundaries. Default: 0.9")
    p.add_argument("--no-cue", action="store_true",
                   help="Skip the .cue chapter sheet.")
    p.add_argument("--pronounce", action="append", default=[],
                   metavar="KEY=VALUE",
                   help="Extra pronunciation rule, e.g. 'OFI=O F I'. Repeatable.")
    args = p.parse_args()
    if args.out is None:
        args.out = f"out/podcast-{pathlib.Path(args.session_md).stem}.mp3"
    return args


if __name__ == "__main__":
    args = parse_args()
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        sys.exit(130)
