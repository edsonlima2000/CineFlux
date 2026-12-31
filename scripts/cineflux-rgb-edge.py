#!/usr/bin/env python3
"""Prepare an Heditor RGB edge-look video segment with the existing local stack."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = (ROOT / "work/cineflux-flow").resolve()
HEDITOR_REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(path: Path) -> dict[str, Any]:
    result = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    if result.returncode:
        raise RuntimeError(f"FFprobe falhou para {path}: {result.stderr[-1200:]}")
    return json.loads(result.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-start", required=True, type=float)
    parser.add_argument("--duration", required=True, type=float)
    parser.add_argument("--fps", required=True, type=float)
    parser.add_argument("--color", default="#B46CFF")
    parser.add_argument("--glow", type=float, default=3.0)
    parser.add_argument("--dim", type=float, default=0.12)
    parser.add_argument("--keep-person", action="store_true")
    parser.add_argument("--matte", type=Path)
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    work = args.work_dir.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not source.is_file() or not output.is_relative_to(WORK_ROOT) or not work.is_relative_to(WORK_ROOT):
        parser.error("fonte deve existir; work-dir e output devem ficar dentro de work/cineflux-flow")
    if output == source or not re_full_hex(args.color):
        parser.error("output não pode sobrescrever a origem e color deve ser #RRGGBB")
    if args.source_start < 0 or args.duration <= 0 or not 1 <= args.fps <= 30:
        parser.error("source-start/duration/fps fora do intervalo permitido")
    if not 0 <= args.glow <= 20 or not 0 <= args.dim <= 1:
        parser.error("glow deve estar entre 0 e 20; dim entre 0 e 1")
    if args.keep_person and (args.matte is None or not args.matte.expanduser().is_file()):
        parser.error("--keep-person requer --matte com um vídeo de matte existente")

    source_probe = probe(source)
    stream = next((item for item in source_probe.get("streams", []) if item.get("codec_type") == "video"), None)
    if not stream:
        parser.error("a fonte não contém vídeo")
    source_duration = float(source_probe["format"]["duration"])
    if args.source_start + args.duration > source_duration + 0.02:
        parser.error("o segmento solicitado ultrapassa a duração da fonte")

    assets = work / "composition/assets"
    assets.mkdir(parents=True, exist_ok=True)
    clip = assets / "camera-hd.mp4"
    clip_result = run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{args.source_start:.4f}",
        "-i", str(source), "-t", f"{args.duration:.4f}", "-map", "0:v:0", "-an", "-vf", f"fps={args.fps:.6f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", f"{args.fps:.6f}",
        "-movflags", "+faststart", str(clip),
    ])
    if clip_result.returncode:
        raise RuntimeError(f"FFmpeg falhou ao preparar o trecho: {clip_result.stderr[-1600:]}")

    matte_copy = None
    if args.keep_person:
        matte_source = args.matte.expanduser().resolve()
        matte_copy = assets / "matte-person.mp4"
        shutil.copy2(matte_source, matte_copy)

    # An interrupted writer can leave a newer but incomplete file that Heditor's
    # timestamp cache would otherwise reuse. Only this helper owns this workdir.
    (assets / "camera-rgb-edges.mp4").unlink(missing_ok=True)

    os.environ["HEDITOR_HOME"] = str(work / "runtime")
    sys.path.insert(0, str(HEDITOR_REELKIT))
    import depthkit as dk  # type: ignore[import-not-found]

    output_name = dk.edge_look(
        work, name="rgb-edges", color=args.color, source="rgb", glow=args.glow,
        keep_person=args.keep_person, dim=args.dim, video="camera-hd.mp4",
        matte="matte-person.mp4",
    )
    generated = assets / output_name
    if not generated.is_file():
        raise RuntimeError("depthkit.edge_look não gerou o vídeo esperado")
    output.parent.mkdir(parents=True, exist_ok=True)
    if generated.resolve() != output:
        shutil.copy2(generated, output)

    clip_probe = probe(clip)
    output_probe = probe(output)
    clip_stream = next(item for item in clip_probe["streams"] if item.get("codec_type") == "video")
    out_stream = next(item for item in output_probe["streams"] if item.get("codec_type") == "video")
    clip_duration = float(clip_probe["format"]["duration"])
    output_duration = float(output_probe["format"]["duration"])
    duration_tolerance = max(0.04, 2.0 / args.fps)
    if (int(out_stream["width"]) != int(clip_stream["width"])
            or int(out_stream["height"]) != int(clip_stream["height"])
            or abs(output_duration - clip_duration) > duration_tolerance):
        raise RuntimeError("O vídeo RGB não preservou dimensões ou duração do trecho de entrada.")
    if any(item.get("codec_type") == "audio" for item in output_probe["streams"]):
        raise RuntimeError("O processador de efeito RGB gerou áudio; a narração deve permanecer no track original CineFlux.")
    report = {
        "schemaVersion": 1,
        "status": "passed",
        "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "implementation": "vendor/heditor/skills/heditor/scripts/reelkit/depthkit.py::edge_look(source=rgb)",
        "license": "Heditor MIT; existing OpenCV/FFmpeg local installations",
        "dependenciesInstalled": False,
        "config": {"color": args.color, "glow": args.glow, "dim": args.dim, "keepPerson": args.keep_person},
        "source": {"sha256": sha256(source), "sourceStart": args.source_start, "duration": args.duration},
        "inputClip": {
            "sha256": sha256(clip), "width": int(clip_stream["width"]),
            "height": int(clip_stream["height"]), "duration": clip_duration,
        },
        "output": {"path": str(output), "sha256": sha256(output), "sizeBytes": output.stat().st_size,
                   "width": int(out_stream["width"]), "height": int(out_stream["height"]),
                   "frameRate": out_stream.get("avg_frame_rate"), "duration": output_duration,
                   "audioStreams": sum(1 for item in output_probe["streams"] if item.get("codec_type") == "audio")},
        "matte": {"used": args.keep_person, "sourceSha256": sha256(matte_copy) if matte_copy else None},
    }
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


def re_full_hex(value: str) -> bool:
    import re
    return re.fullmatch(r"#[0-9a-fA-F]{6}", value) is not None


if __name__ == "__main__":
    raise SystemExit(main())
