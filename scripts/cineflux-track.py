#!/usr/bin/env python3
"""Run Heditor's point tracker on a source segment without installing packages."""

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


ROOT = Path(__file__).resolve().parents[1]
HEDITOR_REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"
WORK_ROOT = (ROOT / "work").resolve()


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Rastreia pontos em um clipe local usando Heditor/OpenCV.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--source-start", type=float, default=18.5)
    parser.add_argument("--duration", type=float, default=4.5)
    parser.add_argument("--fps", type=float, default=15.0)
    parser.add_argument("--point", action="append", required=True, help="Coordenada em pixels x,y na fonte; repetível.")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    work = args.work_dir.expanduser().resolve()
    if not source.is_file():
        parser.error(f"vídeo não encontrado: {source}")
    if not work.is_relative_to(WORK_ROOT):
        parser.error(f"work-dir precisa ficar sob {WORK_ROOT}")
    if work.exists():
        parser.error(f"preservando pasta existente; escolha um caminho novo: {work}")
    if args.source_start < 0 or args.duration <= 0 or not 1 <= args.fps <= 30:
        parser.error("source-start/duration/fps fora do intervalo permitido")

    points: list[list[float]] = []
    for token in args.point:
        try:
            x, y = (float(part.strip()) for part in token.split(",", maxsplit=1))
        except (ValueError, TypeError):
            parser.error(f"coordenada inválida: {token!r}; use x,y")
        points.append([x, y])

    probe_run = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                     "-show_entries", "format=duration", "-of", "json", str(source)])
    if probe_run.returncode:
        raise RuntimeError(f"ffprobe falhou: {probe_run.stderr[-1000:]}")
    source_probe = json.loads(probe_run.stdout)
    stream = source_probe["streams"][0]
    width, height = int(stream["width"]), int(stream["height"])
    source_duration = float(source_probe["format"]["duration"])
    if args.source_start + args.duration > source_duration + 0.02:
        parser.error("segmento solicitado ultrapassa a duração da fonte")
    if any(x < 0 or y < 0 or x >= width or y >= height for x, y in points):
        parser.error(f"ponto precisa estar dentro do quadro {width}x{height}")

    assets = work / "composition/assets"
    qa = work / "qa"
    assets.mkdir(parents=True)
    qa.mkdir()
    clip = assets / "camera-hd.mp4"
    clip_run = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{args.source_start:.4f}",
                    "-i", str(source), "-t", f"{args.duration:.4f}", "-map", "0:v:0", "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", f"{args.fps:.6f}",
                    "-g", "30", "-movflags", "+faststart", str(clip)])
    if clip_run.returncode:
        raise RuntimeError(f"ffmpeg falhou ao preparar o segmento: {clip_run.stderr[-1500:]}")

    os.environ["HEDITOR_HOME"] = str(work / "runtime")
    sys.path.insert(0, str(HEDITOR_REELKIT))
    try:
        import depthkit as dk  # type: ignore[import-not-found]

        raw = dk.track_points(work, 0.0, points, t1=args.duration, video="camera-hd.mp4", step=1 / args.fps,
                              out=str(qa / "track-raw.json"))
        for frame in raw:
            frame["sourceTime"] = round(args.source_start + frame["t"], 3)
        summaries = []
        for point_index, point in enumerate(points):
            valid = [frame["pts"][point_index] for frame in raw if frame["ok"][point_index]]
            deltas = [((xy[0] - point[0]) ** 2 + (xy[1] - point[1]) ** 2) ** 0.5 for xy in valid]
            summaries.append({
                "point": point,
                "validFrames": len(valid),
                "totalFrames": len(raw),
                "validPercent": round(100 * len(valid) / max(1, len(raw)), 2),
                "maxDisplacementPx": round(max(deltas, default=0.0), 2),
                "lastValidPoint": valid[-1] if valid else None,
            })
        for frame in raw:
            frame["stagePoints"] = [list(dk.to_stage(pt, (width, height), (0, 0, width, height))) for pt in frame["pts"]]
        report = {
            "schemaVersion": 1,
            "status": "passed" if raw and all(item["validPercent"] >= 90 for item in summaries) else "needs-review",
            "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": {"path": str(source), "sha256": sha256(source), "width": width, "height": height,
                       "sourceStart": args.source_start, "duration": args.duration, "fps": args.fps},
            "tracker": "Heditor depthkit.track_points / OpenCV pyramidal Lucas-Kanade",
            "dependenciesInstalled": False,
            "frames": len(raw),
            "points": summaries,
        }
        (qa / "track.json").write_text(json.dumps({"frames": raw}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (work / "README.md").write_text(
            "# Prova de tracking por pontos\n\n"
            f"Fonte: `{source}`; segmento `{args.source_start:.2f}–{args.source_start + args.duration:.2f}s`.\n\n"
            "O ponto é escolhido manualmente em pixels da imagem de origem. Lucas–Kanade acompanha o ponto quadro a quadro; "
            "isto não é detecção automática de rosto/objeto nem prova de tracking de múltiplos avatares. Confira `report.json` "
            "e `qa/track.json` antes de prender textos ou planos à trajetória.\n",
            encoding="utf-8",
        )
        print(f"Tracking: {report['status']} ({len(raw)} quadros)")
        print(f"Relatório: {work / 'report.json'}")
        print(f"Trajetória: {qa / 'track.json'}")
        print(json.dumps(summaries, ensure_ascii=False))
        return 0 if report["status"] == "passed" else 2
    except Exception as error:
        report = {"schemaVersion": 1, "status": "failed", "error": f"{type(error).__name__}: {error}",
                  "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "source": {"path": str(source), "sha256": sha256(source)}, "dependenciesInstalled": False}
        (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
