#!/usr/bin/env python3
"""Prepare an internal CineFlux depth sequence from Heditor's cached depth map."""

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
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = (ROOT / "work/heditor-capacidades").resolve()
REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"
DEPTH_MODEL_SHA256 = "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command: list[str], timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def load_depthkit(work: Path) -> Any:
    os.environ["HEDITOR_HOME"] = str(work / "runtime")
    sys.path.insert(0, str(REELKIT))
    import depthkit  # type: ignore[import-not-found]

    if Path(depthkit.__file__).resolve() != (REELKIT / "depthkit.py").resolve():
        raise RuntimeError(f"depthkit veio de caminho inesperado: {depthkit.__file__}")
    return depthkit


def find_cached_map(source_hash: str, source_start: float, duration: float, sample_fps: float) -> tuple[Path, dict[str, Any]] | None:
    for report_path in WORK_ROOT.rglob("report.json"):
        if report_path.parent.name == "logs":
            continue
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            source = report.get("source", {})
            sampling = report.get("sampling", {})
            old_fps = sampling.get("sampleFps")
            sample_matches = old_fps is not None and abs(float(old_fps) - sample_fps) <= 1e-6
            if old_fps is None:
                # The original reviewed V02 map predates explicit sampling metadata;
                # docs/configuracao.md records that run as 2 fps.
                sample_matches = abs(sample_fps - 2.0) <= 1e-6 and "--sample-fps 2" in (ROOT / "docs/configuracao.md").read_text(encoding="utf-8")
            if (report.get("status") != "passed" or source.get("sha256") != source_hash
                    or abs(float(source.get("sourceStart", -1)) - source_start) > 1e-6
                    or abs(float(source.get("duration", -1)) - duration) > 1e-6 or not sample_matches):
                continue
            model = report.get("model", {})
            model_hash = report.get("modelSha256") or next((item.get("sha256") for item in model.get("attempts", []) if item.get("sha256")), None)
            if model_hash != DEPTH_MODEL_SHA256:
                continue
            assets = report_path.parent / "composition/assets"
            if (assets / "camera-hd.mp4").is_file() and (assets / "depth.mp4").is_file():
                report["modelSha256"] = model_hash
                return report_path.parent, report
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return None


def probe(path: Path) -> dict[str, Any]:
    result = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    if result.returncode:
        raise RuntimeError(f"FFprobe falhou para {path}: {result.stderr[-1200:]}")
    return json.loads(result.stdout)


def create_scene_reconstruction(work: Path, edge_path: Path, source_path: Path) -> Path:
    output = work / "composition/assets/camera-a05-scene-reconstruction.mp4"
    graph = (
        "[0:v]trim=start=0:duration=0.6,setpts=PTS-STARTPTS,fps=30,setsar=1,"
        "eq=brightness=-0.32:saturation=0.15,"
        "drawgrid=width=90:height=90:thickness=2:color=0x43E9F5@0.82[grid];"
        "[1:v]trim=start=0:duration=0.6,setpts=PTS-STARTPTS,fps=30,setsar=1[contours];"
        "[0:v]trim=start=0:duration=1.1,setpts=PTS-STARTPTS,fps=30,setsar=1[live];"
        "[grid][contours]xfade=transition=fade:duration=0.1:offset=0.5[grid_to_contours];"
        "[grid_to_contours][live]xfade=transition=fade:duration=0.1:offset=1.0,format=yuv420p[v]"
    )
    result = run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source_path), "-i", str(edge_path),
        "-filter_complex", graph, "-map", "[v]", "-an", "-t", "2.1", "-c:v", "libx264",
        "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ])
    if result.returncode:
        raise RuntimeError(f"A transição grade/contornos/cenário falhou: {result.stderr[-1600:]}")
    return output


def create_sequence(work: Path, fog: Path, edge: Path, dots: Path, scene: Path, duration: float) -> Path:
    output = work / "composition/assets/depth-sequence.mp4"
    if abs(duration - 4.5) > 1e-6:
        raise ValueError("A sequência A05 foi validada para um segmento de 4,5 s.")
    graph = (
        "[0:v]trim=start=0:duration=1,setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[fog];"
        "[1:v]trim=start=0:duration=1,setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[edges];"
        "[2:v]trim=start=0:duration=1,setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[cloud];"
        "[3:v]trim=start=0:duration=2.1,setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[scene];"
        "[fog][edges]xfade=transition=fade:duration=0.2:offset=0.8[fog_edges];"
        "[fog_edges][cloud]xfade=transition=fade:duration=0.2:offset=1.6[with_cloud];"
        "[with_cloud][scene]xfade=transition=fade:duration=0.2:offset=2.4,format=yuv420p[v]"
    )
    result = run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(fog), "-i", str(edge), "-i", str(dots), "-i", str(scene),
        "-filter_complex", graph, "-map", "[v]", "-an", "-t", str(duration), "-c:v", "libx264", "-preset", "medium",
        "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ])
    if result.returncode:
        raise RuntimeError(f"A sequência A05 falhou: {result.stderr[-1600:]}")
    decode = run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output), "-f", "null", "-"])
    if decode.returncode:
        raise RuntimeError(f"Decode completo da sequência falhou: {decode.stderr[-1200:]}")
    stream = next((item for item in probe(output).get("streams", []) if item.get("codec_type") == "video"), None)
    if (not stream or int(stream.get("width", 0)) != 1080 or int(stream.get("height", 0)) != 1920
            or abs(float(stream.get("avg_frame_rate", "0/1").split("/")[0]) / float(stream.get("avg_frame_rate", "0/1").split("/")[1]) - 30) > 1e-6
            or abs(float(probe(output)["format"]["duration"]) - duration) > 0.08):
        raise RuntimeError("A saída da sequência não corresponde a 1080×1920/30 fps/4,5 s.")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Integra fog, contorno por profundidade, nuvem de pontos e reconstrução em um vídeo CineFlux.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--source-start", required=True, type=float)
    parser.add_argument("--duration", required=True, type=float)
    parser.add_argument("--sample-fps", default=2.0, type=float)
    parser.add_argument("--model-source", type=Path)
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    work = args.work_dir.expanduser().resolve()
    if not source.is_file() or not work.is_relative_to(WORK_ROOT):
        parser.error("source precisa existir e work-dir precisa ficar em work/heditor-capacidades")
    if args.duration <= 0 or not 1 <= args.sample_fps <= 10:
        parser.error("duration/sample-fps fora do intervalo suportado")
    work.mkdir(parents=True, exist_ok=True)
    assets = work / "composition/assets"
    assets.mkdir(parents=True, exist_ok=True)
    source_hash = sha256(source)
    report_path = work / "depth-sequence-report.json"
    identity = {"sourceSha256": source_hash, "sourceStart": args.source_start, "duration": args.duration,
                "sampleFps": args.sample_fps, "look": "depth-sequence-v1", "modelSha256": DEPTH_MODEL_SHA256}
    if report_path.is_file():
        try:
            existing = json.loads(report_path.read_text(encoding="utf-8"))
            if existing.get("status") == "passed" and existing.get("identity") == identity and Path(existing["output"]["sequenceVideo"]).is_file():
                print(json.dumps({"status": "passed", "report": str(report_path), "reused": True}))
                return 0
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            pass

    cached = find_cached_map(source_hash, args.source_start, args.duration, args.sample_fps)
    map_work: Path
    source_work: Path
    map_report: dict[str, Any]
    map_reused = cached is not None
    if cached:
        map_work, map_report = cached
        source_work = map_work
        for name in ("camera-hd.mp4", "depth.mp4"):
            shutil.copy2(map_work / "composition/assets" / name, assets / name)
        model_path = Path(map_report.get("model", {}).get("path", ""))
        local_model = work / "runtime/assets/models/depth_anything_v2_small.onnx"
        if model_path.is_file() and sha256(model_path) == DEPTH_MODEL_SHA256:
            local_model.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(model_path, local_model)
        map_work = work
        map_report = {**map_report, "modelSha256": DEPTH_MODEL_SHA256, "reusedFrom": str(cached[0])}
        (work / "report.json").write_text(json.dumps(map_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        source_work = work
        map_command = [sys.executable, str(ROOT / "scripts/cineflux-depth-map.py"), "--source", str(source), "--work-dir", str(work),
                       "--source-start", str(args.source_start), "--duration", str(args.duration), "--sample-fps", str(args.sample_fps)]
        if args.model_source:
            map_command.extend(["--model-source", str(args.model_source.expanduser().resolve())])
        process = run(map_command, timeout=7200)
        if process.returncode:
            raise RuntimeError(f"Mapa de profundidade falhou: {process.stdout[-1200:]} {process.stderr[-1200:]}")
        map_report = json.loads((work / "report.json").read_text(encoding="utf-8"))
        if map_report.get("status") != "passed" or map_report.get("modelSha256") != DEPTH_MODEL_SHA256:
            raise RuntimeError("O mapa não passou ou foi gerado por um modelo diferente do hash aprovado.")
        v2_report = work / "depth-look-v02-report.json"
        if not v2_report.is_file() or json.loads(v2_report.read_text(encoding="utf-8")).get("status") != "passed":
            process = run([sys.executable, str(ROOT / "scripts/cineflux-depth-look.py"), "--work-dir", str(work)], timeout=3600)
            if process.returncode:
                raise RuntimeError(f"Look fog-v2 falhou: {process.stdout[-1000:]} {process.stderr[-1000:]}")

    depthkit = load_depthkit(work)
    fog_path = assets / "camera-a05-fog-v2.mp4"
    old_v2 = None
    look_report_path = source_work / "depth-look-v02-report.json"
    if look_report_path.is_file():
        try:
            old_v2 = Path(json.loads(look_report_path.read_text(encoding="utf-8"))["output"]["fogVideo"])
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            old_v2 = None
    if old_v2 and old_v2.is_file():
        shutil.copy2(old_v2, fog_path)
    else:
        depthkit.depth_look(work, "a05-fog-v2", "colorbalance=rs=-0.02:gs=0:bs=0.12,eq=brightness=0.12:saturation=0.58,gblur=sigma=8",
                            "curves=all='0/0 0.32/0.02 0.40/0.75 1/1'", video="camera-hd.mp4", depth="depth.mp4")
        if not fog_path.is_file():
            raise RuntimeError("Heditor não gerou fog-v2 para a sequência A05.")

    started = time.monotonic()
    edge_name = depthkit.edge_look(work, name="a05-depth-contours", color="#42E8F5", source="depth", glow=2,
                                   keep_person=False, dim=0.07, video="camera-hd.mp4", depth="depth.mp4")
    edge_path = assets / edge_name
    dots_name, points_per_frame = depthkit.dots_look(work, name="a05-point-cloud", color="#FF4FD8", step=18,
                                                      keep_person=False, near_boost=1.6, video="camera-hd.mp4", depth="depth.mp4")
    dots_path = assets / dots_name
    scene_path = create_scene_reconstruction(work, edge_path, assets / "camera-hd.mp4")
    sequence_path = create_sequence(work, fog_path, edge_path, dots_path, scene_path, args.duration)
    elapsed = round(time.monotonic() - started, 2)
    report = {
        "status": "passed", "identity": identity, "source": {"path": str(source), "sha256": source_hash},
        "depthMap": {"reused": map_reused, "origin": str(cached[0]) if cached else str(work),
                     "modelSha256": DEPTH_MODEL_SHA256, "modelBytes": map_report.get("modelBytes"),
                     "inferenceSeconds": map_report.get("inferenceSeconds"),
                     "depthMapSha256": sha256(assets / "depth.mp4")},
        "components": {
            "fogV2": {"video": str(fog_path), "sha256": sha256(fog_path), "source": "reused reviewed V02" if old_v2 else "Heditor depth_look"},
            "depthContours": {"video": str(edge_path), "sha256": sha256(edge_path), "implementation": "Heditor depthkit.edge_look(source=depth)"},
            "pointCloud": {"video": str(dots_path), "sha256": sha256(dots_path), "implementation": "Heditor depthkit.dots_look",
                           "stepPx": 18, "pointsPerFrame": int(points_per_frame)},
            "sceneReconstruction": {"video": str(scene_path), "sha256": sha256(scene_path),
                                    "stages": ["grade", "contornos", "cenário original"], "transitionSeconds": 0.1},
        },
        "output": {"sequenceVideo": str(sequence_path), "sequenceSha256": sha256(sequence_path),
                   "bytes": sequence_path.stat().st_size, "probe": probe(sequence_path), "decodeExit": 0},
        "modelSha256": DEPTH_MODEL_SHA256,
        "modelBytes": map_report.get("modelBytes"),
        "inferenceSeconds": map_report.get("inferenceSeconds"),
        "processingSeconds": elapsed, "dependenciesInstalled": False, "lockfilesChanged": False,
        "license": "Depth Anything V2 Small ONNX Apache-2.0; Heditor ReelKit vendored code MIT",
        "privacy": "private-user-media; not distributable",
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "report": str(report_path), "reusedDepthMap": map_reused,
                      "pointsPerFrame": int(points_per_frame), "sequenceSha256": report["output"]["sequenceSha256"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
