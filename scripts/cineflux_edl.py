"""Pure timeline helpers for the CineFlux edit decision list integration."""

from __future__ import annotations

import math
from typing import Any


EPSILON = 1e-7


def _finite_range(start: Any, end: Any, label: str) -> tuple[float, float]:
    try:
        left, right = float(start), float(end)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} deve conter início e fim numéricos.") from error
    if not math.isfinite(left) or not math.isfinite(right) or left < 0 or right <= left:
        raise ValueError(f"Intervalo inválido em {label}: {left!r}–{right!r}.")
    return left, right


def normalize_cuts(cuts: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    """Validate and merge approved delete ranges in the selected-segment clock."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("A duração da origem deve ser positiva e finita.")
    normalized: list[dict[str, Any]] = []
    for item in cuts:
        start, end = _finite_range(item.get("start"), item.get("end"), "corte EDL")
        if end > duration + EPSILON:
            raise ValueError(f"Corte EDL {start:.3f}–{end:.3f}s ultrapassa a duração {duration:.3f}s.")
        normalized.append({
            "start": max(0.0, start),
            "end": min(duration, end),
            "reasons": list(item.get("reasons") or ([item["reason"]] if item.get("reason") else [])),
        })
    normalized.sort(key=lambda item: item["start"])
    merged: list[dict[str, Any]] = []
    for item in normalized:
        if not merged or item["start"] > merged[-1]["end"] + EPSILON:
            merged.append(item)
        else:
            merged[-1]["end"] = max(merged[-1]["end"], item["end"])
            merged[-1]["reasons"].extend(item["reasons"])
    return merged


def complement_ranges(duration: float, cuts: list[dict[str, Any]]) -> list[dict[str, float]]:
    """Return the ordered retained ranges for a sorted, normalized cut list."""
    keeps: list[dict[str, float]] = []
    cursor = 0.0
    for cut in cuts:
        start, end = float(cut["start"]), float(cut["end"])
        if start > cursor + EPSILON:
            keeps.append({"start": cursor, "end": start})
        cursor = max(cursor, end)
    if cursor < duration - EPSILON:
        keeps.append({"start": cursor, "end": duration})
    if not keeps:
        raise ValueError("A EDL remove toda a duração do trecho.")
    if any(item["end"] - item["start"] < 0.04 for item in keeps):
        raise ValueError("A EDL contém um segmento mantido menor que 40 ms.")
    return keeps


def make_timeline_map(source_start: float, keeps: list[dict[str, float]]) -> list[dict[str, float]]:
    """Map retained source-relative ranges to absolute source and output clocks."""
    result: list[dict[str, float]] = []
    timeline_start = 0.0
    for item in keeps:
        relative_start = float(item["start"])
        relative_end = float(item["end"])
        duration = relative_end - relative_start
        if duration <= 0:
            raise ValueError("A EDL contém um segmento sem duração.")
        result.append({
            "sourceSegmentStart": round(relative_start, 6),
            "sourceSegmentEnd": round(relative_end, 6),
            "sourceStart": round(source_start + relative_start, 6),
            "sourceEnd": round(source_start + relative_end, 6),
            "timelineStart": round(timeline_start, 6),
            "duration": round(duration, 6),
        })
        timeline_start += duration
    return result


def remap_interval(start: float, end: float, timeline_map: list[dict[str, float]]) -> tuple[float, float] | None:
    """Map a source-segment interval to the output clock, bridging removed gaps."""
    start, end = _finite_range(start, end, "janela temporal")
    intersections: list[tuple[float, float]] = []
    for segment in timeline_map:
        left = max(start, float(segment["sourceSegmentStart"]))
        right = min(end, float(segment["sourceSegmentEnd"]))
        if right - left <= EPSILON:
            continue
        mapped_left = float(segment["timelineStart"]) + left - float(segment["sourceSegmentStart"])
        mapped_right = float(segment["timelineStart"]) + right - float(segment["sourceSegmentStart"])
        intersections.append((mapped_left, mapped_right))
    if not intersections:
        return None
    return round(intersections[0][0], 6), round(intersections[-1][1], 6)


def remap_caption_cues(
    cues: list[dict[str, Any]], timeline_map: list[dict[str, float]],
    duration: float, hold_after: float = 0.45,
) -> list[dict[str, Any]]:
    """Retiming word cues while preserving words and splitting at removed gaps."""
    pieces: list[dict[str, Any]] = []
    for cue_index, cue in enumerate(cues):
        words = cue.get("words")
        if not isinstance(words, list):
            raise ValueError("Cue de legenda sem lista de palavras temporizadas.")
        for word in words:
            if not isinstance(word, dict):
                raise ValueError("Palavra da legenda deve ser um objeto.")
            word_start, word_end = _finite_range(word.get("start"), word.get("end"), "palavra de legenda")
            matching = next((
                (index, segment) for index, segment in enumerate(timeline_map)
                if word_start >= float(segment["sourceSegmentStart"]) - EPSILON
                and word_end <= float(segment["sourceSegmentEnd"]) + EPSILON
            ), None)
            if matching is None:
                if any(
                    word_start < float(segment["sourceSegmentEnd"]) - EPSILON
                    and float(segment["sourceSegmentStart"]) + EPSILON < word_end
                    for segment in timeline_map
                ):
                    raise ValueError(f"O corte atravessa a palavra {word.get('text', '')!r}; revise a EDL.")
                continue
            segment_index, segment = matching
            mapped_start = float(segment["timelineStart"]) + word_start - float(segment["sourceSegmentStart"])
            mapped_end = float(segment["timelineStart"]) + word_end - float(segment["sourceSegmentStart"])
            pieces.append({
                "cueIndex": cue_index,
                "segmentIndex": segment_index,
                "text": str(word.get("text", "")),
                "start": round(mapped_start, 6),
                "end": round(mapped_end, 6),
                **({"presentation": cue["presentation"]} if cue.get("presentation") else {}),
            })
    pieces.sort(key=lambda item: (item["start"], item["end"]))

    groups: list[dict[str, Any]] = []
    for piece in pieces:
        if (
            not groups
            or groups[-1]["cueIndex"] != piece["cueIndex"]
            or groups[-1]["segmentIndex"] != piece["segmentIndex"]
        ):
            groups.append({
                "cueIndex": piece["cueIndex"],
                "segmentIndex": piece["segmentIndex"],
                "words": [],
                **({"presentation": piece["presentation"]} if piece.get("presentation") else {}),
            })
        groups[-1]["words"].append({"text": piece["text"], "start": piece["start"], "end": piece["end"]})

    result: list[dict[str, Any]] = []
    for group in groups:
        words = group["words"]
        start = float(words[0]["start"])
        spoken_end = float(words[-1]["end"])
        result.append({
            "start": round(start, 6),
            "end": round(min(duration, spoken_end + hold_after), 6),
            "spokenEnd": round(spoken_end, 6),
            "words": words,
            **({"presentation": group["presentation"]} if group.get("presentation") else {}),
        })
    result.sort(key=lambda item: item["start"])
    for index, cue in enumerate(result[:-1]):
        cue["end"] = min(float(cue["end"]), float(result[index + 1]["start"]))
    return result


def build_filter_script(timeline_map: list[dict[str, float]], has_audio: bool) -> str:
    """Build a concat graph with one independent input stream per kept range.

    `apply_edl` seeks each input to its source range before decoding. Keeping
    ranges on independent inputs avoids timestamp compaction through select /
    aselect, which can emit non-monotonic audio DTS on long AAC sources.
    """
    if not timeline_map:
        raise ValueError("A linha do tempo não contém segmentos mantidos.")
    lines: list[str] = []
    for index, segment in enumerate(timeline_map):
        duration = float(segment["duration"])
        lines.append(
            f"[{index}:v:0]trim=duration={duration:.6f},setpts=PTS-STARTPTS,format=yuv420p[v{index}]"
        )
        if has_audio:
            lines.append(
                f"[{index}:a:0]atrim=duration={duration:.6f},asetpts=PTS-STARTPTS,"
                f"aresample=48000,apad=whole_dur={duration:.6f},atrim=duration={duration:.6f}[a{index}]"
            )
    if has_audio:
        joined = "".join(f"[v{index}][a{index}]" for index in range(len(timeline_map)))
        lines.append(f"{joined}concat=n={len(timeline_map)}:v=1:a=1[vout][aout]")
    else:
        joined = "".join(f"[v{index}]" for index in range(len(timeline_map)))
        lines.append(f"{joined}concat=n={len(timeline_map)}:v=1:a=0[vout]")
    return ";\n".join(lines) + "\n"

