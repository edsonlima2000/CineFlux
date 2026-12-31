#!/usr/bin/env python3
"""Render a depth look from an existing Heditor map, without rerunning model inference."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = (ROOT / "work/heditor-capacidades").resolve()
REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description="Aplica look FFmpeg sobre mapa Heditor já calculado.")
    parser.add_argument("--work-dir", required=True, type=Path)
    args = parser.parse_args()
    work = args.work_dir.expanduser().resolve()
    if not work.is_relative_to(WORK_ROOT):
        parser.error(f"work-dir precisa ficar sob {WORK_ROOT}")
    assets, qa, logs = work / "composition/assets", work / "qa", work / "logs"
    source = assets / "camera-hd.mp4"
    depth = assets / "depth.mp4"
    if not source.is_file() or not depth.is_file():
        parser.error("work-dir precisa conter camera-hd.mp4 e depth.mp4")
    os.environ["HEDITOR_HOME"] = str(work / "runtime")
    sys.path.insert(0, str(REELKIT))
    import depthkit as dk  # type: ignore[import-not-found]

    flow_path = ROOT / "scripts/cineflux-flow.py"
    spec = importlib.util.spec_from_file_location("cineflux_flow", flow_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("não foi possível carregar o verificador de sincronismo")
    flow = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = flow
    spec.loader.exec_module(flow)

    records = []
    chosen = None
    for attempt in range(1, 4):
        started = time.monotonic()
        name = f"fog-v2-attempt-{attempt}"
        fog = assets / f"camera-{name}.mp4"
        preview = work / f"previews/depth-{name}.mp4"
        try:
            dk.depth_look(work, name, "colorbalance=rs=-0.02:gs=0:bs=0.12,eq=brightness=0.12:saturation=0.58,gblur=sigma=8",
                          "curves=all='0/0 0.32/0.02 0.40/0.75 1/1'")
            preview.parent.mkdir(parents=True, exist_ok=True)
            label_filter = ("drawbox=x=60:y=1130:w=960:h=82:color=black@0.78:t=fill,"
                            "drawtext=font='Arial':text='EFEITO EM TESTE - FOG DE PROFUNDIDADE':fontcolor=white:fontsize=32:"
                            "x=(w-text_w)/2:y=1153:box=0")
            render = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(fog), "-i", str(source),
                          "-vf", label_filter, "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                          "-shortest", "-movflags", "+faststart", str(preview)])
            if render.returncode:
                raise RuntimeError(f"FFmpeg render falhou: {render.stderr[-1200:]}")
            audio_sync = flow.measure_audio_sync(source, preview,
                {"sourceSegment": {"sourceStart": 0.0, "duration": 4.5}}, qa)
            probe = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(preview)])
            if probe.returncode:
                raise RuntimeError(f"FFprobe falhou: {probe.stderr[-1200:]}")
            probe_json = json.loads(probe.stdout)
            video = next(s for s in probe_json["streams"] if s["codec_type"] == "video")
            audio = next((s for s in probe_json["streams"] if s["codec_type"] == "audio"), None)
            if int(video["width"]) != 1080 or int(video["height"]) != 1920 or audio is None:
                raise RuntimeError("FFprobe não confirmou 1080×1920 e áudio")
            decode = run(["ffmpeg", "-v", "error", "-xerror", "-i", str(preview), "-f", "null", "-"])
            if decode.returncode:
                raise RuntimeError(f"decode completo falhou: {decode.stderr[-1200:]}")
            chosen = {"look": name, "fogVideo": str(fog), "preview": str(preview), "probe": probe_json,
                      "audioSync": audio_sync, "decodeExit": decode.returncode}
            records.append({"attempt": attempt, "status": "passed", "elapsedSeconds": round(time.monotonic() - started, 2)})
            break
        except Exception as error:
            records.append({"attempt": attempt, "status": "failed", "error": f"{type(error).__name__}: {error}",
                            "elapsedSeconds": round(time.monotonic() - started, 2)})
            (logs / f"depth-look-attempt-{attempt}.json").write_text(json.dumps(records[-1], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = {"createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": "passed" if chosen else "failed",
              "description": "V02 protege melhor o apresentador e introduz matiz/claridade no plano distante.",
              "attempts": records, "output": chosen}
    (work / "depth-look-v02-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if chosen:
        root_report_path = work / "report.json"
        root_report = json.loads(root_report_path.read_text(encoding="utf-8"))
        root_report.setdefault("visualReview", {})["v01"] = "Sujeito foi suavizado em excesso; amostra preservada."
        root_report["visualReview"]["v02"] = "Look corrigido para proteger melhor o rosto e colorir o plano distante; conferir visualmente."
        root_report.setdefault("lookVersions", []).append(result)
        root_report_path.write_text(json.dumps(root_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Look de profundidade V02: aprovado tecnicamente; {chosen['preview']}")
        return 0
    print(f"Look V02 falhou após {len(records)} tentativas; evidência: {work / 'depth-look-v02-report.json'}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
