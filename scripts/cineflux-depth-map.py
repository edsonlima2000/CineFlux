#!/usr/bin/env python3
"""Prepare and verify a small Heditor depth-map effect in a private work directory."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = (ROOT / "work/heditor-capacidades").resolve()
HEDITOR_REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"
DEPTH_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"


def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace", **kwargs)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch_model(model: Path, logs: Path, max_attempts: int = 3) -> list[dict[str, object]]:
    attempts: list[dict[str, object]] = []
    if model.is_file() and model.stat().st_size > 1_000_000:
        return [{"attempt": 0, "status": "reused", "bytes": model.stat().st_size}]
    for number in range(1, max_attempts + 1):
        partial = model.with_suffix(model.suffix + ".part")
        started = time.monotonic()
        try:
            request = urllib.request.Request(DEPTH_URL, headers={"User-Agent": "CineFlux/0.1 local capability validation"})
            with urllib.request.urlopen(request, timeout=300) as response, partial.open("wb") as stream:
                while block := response.read(1024 * 1024):
                    stream.write(block)
            if partial.stat().st_size < 1_000_000:
                raise RuntimeError(f"resposta pequena demais ({partial.stat().st_size} bytes)")
            partial.replace(model)
            record = {"attempt": number, "status": "passed", "bytes": model.stat().st_size,
                      "elapsedSeconds": round(time.monotonic() - started, 2)}
        except Exception as error:
            partial.unlink(missing_ok=True)
            record = {"attempt": number, "status": "failed", "error": f"{type(error).__name__}: {error}",
                      "elapsedSeconds": round(time.monotonic() - started, 2)}
        attempts.append(record)
        (logs / f"depth-model-attempt-{number}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if record["status"] == "passed":
            break
        if number < max_attempts:
            time.sleep(number)
    return attempts


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera uma prova de neblina baseada no mapa de profundidade do Heditor.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--source-start", type=float, default=18.5)
    parser.add_argument("--duration", type=float, default=4.5)
    parser.add_argument("--sample-fps", type=float, default=2.0)
    parser.add_argument("--model-source", type=Path, help="Modelo ONNX local já baixado; evita novo download.")
    parser.add_argument("--resume", action="store_true", help="retoma um work-dir anterior sem apagar logs")
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    work = args.work_dir.expanduser().resolve()
    if not source.is_file():
        parser.error(f"vídeo não encontrado: {source}")
    if not work.is_relative_to(WORK_ROOT):
        parser.error(f"work-dir precisa ficar sob {WORK_ROOT}")
    prior_report = None
    if work.exists():
        if not args.resume or not (work / "report.json").is_file():
            parser.error(f"preservando pasta existente; use --resume com report.json ou escolha um caminho novo: {work}")
        prior_report = json.loads((work / "report.json").read_text(encoding="utf-8"))
        old_source = prior_report.get("source", {})
        if old_source.get("path") != str(source) or float(old_source.get("sourceStart", -1)) != args.source_start or float(old_source.get("duration", -1)) != args.duration:
            parser.error("--resume exige a mesma fonte e o mesmo segmento registrados na execução anterior")
    if args.source_start < 0 or args.duration <= 0 or not 1 <= args.sample_fps <= 10:
        parser.error("source-start, duration ou sample-fps fora do intervalo permitido")

    assets = work / "composition/assets"
    logs = work / "logs"
    qa = work / "qa"
    assets.mkdir(parents=True, exist_ok=True)
    logs.mkdir(exist_ok=True)
    qa.mkdir(exist_ok=True)
    local_source = assets / "camera-hd.mp4"
    if not args.resume or not local_source.is_file():
        clip_result = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(args.source_start),
                           "-i", str(source), "-t", str(args.duration), "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", "-g", "30",
                           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(local_source)])
        if clip_result.returncode:
            raise RuntimeError(f"ffmpeg falhou ao preparar segmento: {clip_result.stderr[-1500:]}")

    heditor_home = work / "runtime"
    model = heditor_home / "assets/models/depth_anything_v2_small.onnx"
    model.parent.mkdir(parents=True, exist_ok=True)
    model_source_record = None
    if args.model_source:
        model_source = args.model_source.expanduser().resolve()
        if not model_source.is_file() or model_source.stat().st_size < 1_000_000:
            parser.error(f"modelo local inválido: {model_source}")
        if not model.exists():
            shutil.copy2(model_source, model)
        model_source_record = {"path": str(model_source), "sha256": sha256(model_source), "bytes": model_source.stat().st_size}
    os.environ["HEDITOR_HOME"] = str(heditor_home)
    download_attempts = fetch_model(model, logs)
    previous_download_attempts = ((prior_report or {}).get("model", {}).get("attempts", []))
    download_history = [*previous_download_attempts, *download_attempts]
    report: dict[str, object] = {
        "schemaVersion": 1,
        "stage": "E2",
        "effect": "depth-map-fog",
        "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"path": str(source), "sha256": sha256(source), "sourceStart": args.source_start, "duration": args.duration},
        "sampling": {"sampleFps": args.sample_fps},
        "model": {"name": "Depth Anything V2 Small ONNX", "url": DEPTH_URL,
                  "license": "Apache-2.0", "path": str(model), "source": model_source_record, "attempts": download_history},
        "runtime": {"python": sys.version.split()[0], "onnxruntime": None, "opencv": None,
                    "hyperframes": "0.9.13", "dependenciesInstalled": False},
        "outputs": {},
    }
    if not model.is_file():
        report["status"] = "blocked-model-download"
        (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Depth Anything: download falhou após {len(download_attempts)} tentativa(s); seguindo para próxima capacidade.")
        print(f"Relatório: {work / 'report.json'}")
        return 2

    report["modelSha256"] = sha256(model)
    report["modelBytes"] = model.stat().st_size
    sys.path.insert(0, str(HEDITOR_REELKIT))
    try:
        import cv2  # type: ignore[import-not-found]
        import onnxruntime as ort  # type: ignore[import-not-found]
        import depthkit as dk  # type: ignore[import-not-found]

        report["runtime"] = {**report["runtime"], "onnxruntime": ort.__version__, "opencv": cv2.__version__}
        flow_path = ROOT / "scripts/cineflux-flow.py"
        spec = importlib.util.spec_from_file_location("cineflux_flow", flow_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("não foi possível carregar o verificador de sincronismo do CineFlux")
        flow = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = flow
        spec.loader.exec_module(flow)
        inference_attempts: list[dict[str, object]] = []
        for attempt in range(1, 4):
            labeled = work / "previews/depth-fog-preview.mp4"
            for stale in (assets / "depth.mp4", assets / ".depth-lowfps.mp4", assets / "depth-still.png",
                          assets / "camera-fog.mp4", qa / "depth-sheet.jpg", labeled):
                stale.unlink(missing_ok=True)
            started = time.monotonic()
            try:
                depth_name = dk.depth_map(work, video="camera-hd.mp4", out="depth.mp4", fps=args.sample_fps, size=518, ema=0.5)
                fog_name = dk.depth_look(work, "fog", "eq=brightness=-0.25:saturation=0.4,gblur=sigma=6",
                                         "curves=all='0/0 0.55/0.2 1/1'")
                probe = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(assets / fog_name)])
                if probe.returncode:
                    raise RuntimeError(f"ffprobe da saída fog falhou: {probe.stderr[-1000:]}")
                probe_json = json.loads(probe.stdout)
                video = next(stream for stream in probe_json["streams"] if stream["codec_type"] == "video")
                if int(video["width"]) != 1080 or int(video["height"]) != 1920:
                    raise RuntimeError("dimensões de camera-fog fora do esperado 1080×1920")

                labeled.parent.mkdir(parents=True, exist_ok=True)
                filter_text = ("drawbox=x=60:y=1130:w=960:h=82:color=black@0.78:t=fill,"
                               "drawtext=font='Arial':text='EFEITO EM TESTE - PROFUNDIDADE':fontcolor=white:fontsize=32:"
                               "x=(w-text_w)/2:y=1153:box=0")
                render = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(assets / fog_name), "-i", str(local_source),
                              "-vf", filter_text, "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "veryfast",
                              "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                              "-shortest", "-movflags", "+faststart", str(labeled)])
                if render.returncode:
                    raise RuntimeError(f"render final do teste falhou: {render.stderr[-1500:]}")

                audio_sync = flow.measure_audio_sync(local_source, labeled,
                    {"sourceSegment": {"sourceStart": 0.0, "duration": args.duration}}, qa)
                decode = run(["ffmpeg", "-v", "error", "-xerror", "-i", str(labeled), "-f", "null", "-"])
                if decode.returncode:
                    raise RuntimeError(f"decode integral falhou: {decode.stderr[-1000:]}")
                result_probe = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(labeled)])
                if result_probe.returncode:
                    raise RuntimeError(f"ffprobe da prévia falhou: {result_probe.stderr[-1000:]}")
                result_json = json.loads(result_probe.stdout)
                result_video = next(stream for stream in result_json["streams"] if stream["codec_type"] == "video")
                result_audio = next((stream for stream in result_json["streams"] if stream["codec_type"] == "audio"), None)
                if result_audio is None:
                    raise RuntimeError("narração original ausente na prova")
                if abs(float(result_json["format"]["duration"]) - args.duration) > 0.12:
                    raise RuntimeError("duração da prova diverge do segmento de origem")
                inference_attempts.append({"attempt": attempt, "status": "passed", "elapsedSeconds": round(time.monotonic() - started, 2)})
                report["inferenceSeconds"] = round(time.monotonic() - started, 2)
                report["outputs"] = {"depthMap": str(assets / depth_name), "fogVideo": str(assets / fog_name),
                                      "preview": str(labeled), "depthSheet": str(qa / "depth-sheet.jpg"),
                                      "depthStill": str(assets / "depth-still.png"), "probe": result_json,
                                      "audioSync": audio_sync, "decodeExit": decode.returncode}
                report["status"] = "passed"
                break
            except Exception as error:
                row = {"attempt": attempt, "status": "failed", "error": f"{type(error).__name__}: {error}",
                       "elapsedSeconds": round(time.monotonic() - started, 2)}
                inference_attempts.append(row)
                (logs / f"depth-inference-attempt-{attempt}.json").write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if attempt < 3:
                    time.sleep(attempt)
        report["inferenceAttempts"] = inference_attempts
        if report.get("status") != "passed":
            report["status"] = "failed-after-3-inference-attempts"
            (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print("Depth-map render falhou após três tentativas; relatório preservado e próxima capacidade liberada.")
            print(f"Relatório: {work / 'report.json'}")
            return 2
    except Exception as error:
        report["status"] = "failed-initialization-or-import"
        report["error"] = f"{type(error).__name__}: {error}"
        (logs / "depth-inference-error.log").write_text(report["error"] + "\n", encoding="utf-8")
        (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        raise

    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Mapa de profundidade: {report['status']}")
    print(f"Prévia: {labeled}")
    print(f"Relatório: {work / 'report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
