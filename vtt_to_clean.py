#!/usr/bin/env python3
"""
vtt_to_clean.py

Converts raw WebVTT transcripts into clean, consolidated,
speaker-attributed text suitable for LLM processing.

Usage:
    python vtt_to_clean.py input.vtt [output.txt]
"""

import re
import sys
from dataclasses import dataclass


@dataclass
class Segment:
    start_seconds: float
    start_display: str
    speaker: str
    text: str


# ── Configuration ───────────────────────────────────────────────────

BACKCHANNEL_WORDS = {
    "mhm", "mm-hmm", "mmhmm", "mm", "hmm", "hm",
    "yeah", "yep", "yes", "yea",
    "ok", "okay",
    "uh-huh", "uh huh", "uhuh",
    "right", "sure", "hi",
    "no", "nah",
    "um", "uh", "oh", "ah",
}

MAX_BACKCHANNEL_WORDS = 4

# ── Helpers ─────────────────────────────────────────────────────────

def _ts_to_seconds(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def _ts_display(ts: str) -> str:
    h, m, rest = ts.strip().split(":")
    return f"[{int(h):02d}:{int(m):02d}:{int(float(rest)):02d}]"


def _simplify_name(full: str) -> str:
    """'Courson, Josephine' → 'Josephine'
       'Alvarez, Carlos (TR Product)' → 'Carlos'"""
    name = re.sub(r"\s*\([^)]*\)", "", full).strip()
    if "," in name:
        return name.split(",", 1)[1].strip()
    return name


def _is_backchannel(text: str) -> bool:
    words = re.sub(r"[.,!?;:\-''\"]+", " ", text.lower()).split()
    if not words or len(words) > MAX_BACKCHANNEL_WORDS:
        return False
    return all(w in BACKCHANNEL_WORDS for w in words)


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    return text


# ── Parsing ─────────────────────────────────────────────────────────

def parse_vtt(text: str) -> list[Segment]:
    segments: list[Segment] = []

    for block in re.split(r"\n\n+", text):
        lines = block.strip().splitlines()

        # find the timestamp line
        ts_idx = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ts_idx is None:
            continue

        m = re.match(
            r"(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})",
            lines[ts_idx],
        )
        if not m:
            continue

        raw = " ".join(lines[ts_idx + 1:]).strip()
        if not raw:
            continue

        # extract speaker from <v Name>...</v> tags
        sm = re.search(r"<v\s+([^>]+)>", raw)
        speaker = _simplify_name(sm.group(1)) if sm else "Unknown"
        body = re.sub(r"</?v[^>]*>", "", raw).strip()
        if not body:
            continue

        segments.append(Segment(
            start_seconds=_ts_to_seconds(m.group(1)),
            start_display=_ts_display(m.group(1)),
            speaker=speaker,
            text=body,
        ))

    segments.sort(key=lambda s: s.start_seconds)
    return segments


# ── Backchannel removal ────────────────────────────────────────────

def _remove_backchannels(segments: list[Segment]) -> list[Segment]:
    """
    Drop short backchannel utterances that interrupt another speaker's turn.
    Only removed when the nearest *substantive* segments on both sides
    belong to a different speaker (i.e. it's an interjection mid-turn).
    """
    keep = [True] * len(segments)

    for i, seg in enumerate(segments):
        if not _is_backchannel(seg.text):
            continue

        # nearest substantive neighbour on each side
        prev_spk = next(
            (segments[j].speaker for j in range(i - 1, -1, -1)
             if not _is_backchannel(segments[j].text)),
            None,
        )
        next_spk = next(
            (segments[j].speaker for j in range(i + 1, len(segments))
             if not _is_backchannel(segments[j].text)),
            None,
        )

        if (prev_spk and next_spk
                and prev_spk == next_spk
                and prev_spk != seg.speaker):
            keep[i] = False

    return [s for s, k in zip(segments, keep) if k]


# ── Consolidation ──────────────────────────────────────────────────

def consolidate(segments: list[Segment], *, drop_backchannels: bool = True) -> list[Segment]:
    if drop_backchannels:
        segments = _remove_backchannels(segments)

    merged: list[Segment] = []
    for seg in segments:
        if merged and merged[-1].speaker == seg.speaker:
            merged[-1].text += " " + seg.text
        else:
            merged.append(Segment(
                start_seconds=seg.start_seconds,
                start_display=seg.start_display,
                speaker=seg.speaker,
                text=seg.text,
            ))
    return merged


# ── Public API ─────────────────────────────────────────────────────

def convert(vtt_text: str, *, drop_backchannels: bool = True) -> str:
    segments = parse_vtt(vtt_text)
    merged = consolidate(segments, drop_backchannels=drop_backchannels)
    return "\n\n".join(
        f"{seg.start_display} {seg.speaker}: {_clean(seg.text)}"
        for seg in merged
    )


# ── CLI ────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python vtt_to_clean.py <input.vtt> [output.txt]")
        print("       --keep-backchannels   preserve mhm/yeah/ok interjections")
        sys.exit(1)

    drop_bc = "--keep-backchannels" not in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("--")]

    with open(files[0], encoding="utf-8") as f:
        vtt = f.read()

    result = convert(vtt, drop_backchannels=drop_bc)

    if len(files) >= 2:
        with open(files[1], "w", encoding="utf-8") as f:
            f.write(result)
        print(f"✓ Saved to {files[1]}")
    else:
        print(result)


if __name__ == "__main__":
    with open("P02_transcript.vtt", encoding="utf-8") as f:
        vtt = f.read()

    result = convert(vtt, drop_backchannels=True)

    with open("P02_clean.txt", "w", encoding="utf-8") as f:
        f.write(result)

    print("✓ Done! Check P01_clean.txt")