#!/usr/bin/env python3
"""First local, versioned CineFlux editing workflow (Windows + HyperFrames)."""

from __future__ import annotations

import argparse
import copy
import hashlib
import html
from html.parser import HTMLParser
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cineflux_edl import (
    build_filter_script as build_edl_filter_script,
    complement_ranges as edl_complement_ranges,
    make_timeline_map as make_edl_timeline_map,
    normalize_cuts as normalize_edl_cuts,
    remap_caption_cues as remap_edl_caption_cues,
    remap_interval as remap_edl_interval,
)
from cineflux_edl_commands import (
    apply_edl as _cmd_apply_edl,
    propose_edl as _cmd_propose_edl,
    review_edl as _cmd_review_edl,
    revert_edl as _cmd_revert_edl,
)


ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = (ROOT / "work/cineflux-flow").resolve()
BUNDLED_NODE = ROOT / "runtime/node-v22.23.5-win-x64/node.exe"
TEMPLATE = ROOT / "effects/templates/cineflux-flow.html"
RUNTIME = ROOT / "effects/runtime.js"
STYLE_PRESETS = ROOT / "effects/presets/heditor-49"
NODE_MODULES = (
    Path(os.environ["CINEFLUX_NODE_MODULES"]).expanduser().resolve()
    if os.environ.get("CINEFLUX_NODE_MODULES")
    else ROOT / "node_modules"
)
HYPERFRAMES_CLI = NODE_MODULES / "hyperframes/bin/hyperframes.mjs"
GSAP = NODE_MODULES / "gsap/dist/gsap.min.js"
MORPH_SVG_PLUGIN = NODE_MODULES / "gsap/dist/MorphSVGPlugin.min.js"
MOTION_PATH_PLUGIN = NODE_MODULES / "gsap/dist/MotionPathPlugin.min.js"
SPLIT_TEXT_PLUGIN = NODE_MODULES / "gsap/dist/SplitText.min.js"
DRAW_SVG_PLUGIN = NODE_MODULES / "gsap/dist/DrawSVGPlugin.min.js"
TEXT_PLUGIN = NODE_MODULES / "gsap/dist/TextPlugin.min.js"
MOTION_EASE_PLUGINS = {
    "CustomEase.min.js": NODE_MODULES / "gsap/dist/CustomEase.min.js",
    "CustomBounce.min.js": NODE_MODULES / "gsap/dist/CustomBounce.min.js",
    "CustomWiggle.min.js": NODE_MODULES / "gsap/dist/CustomWiggle.min.js",
    "EasePack.min.js": NODE_MODULES / "gsap/dist/EasePack.min.js",
}
GSAP_PHYSICS_PLUGINS = {
    "Physics2DPlugin.min.js": NODE_MODULES / "gsap/dist/Physics2DPlugin.min.js",
    "PhysicsPropsPlugin.min.js": NODE_MODULES / "gsap/dist/PhysicsPropsPlugin.min.js",
}
MIN_NODE_VERSION = (22, 19, 0)
MAX_NODE_VERSION_EXCLUSIVE = (23, 0, 0)
HEDITOR_MATTE_SCRIPT = ROOT / "scripts/heditor-matte.ps1"
HEDITOR_MATTE_SOURCE = ROOT / "vendor/heditor"
HEDITOR_MATTE_HOME = ROOT / "assets/heditor-data"
HEDITOR_MATTE_MODEL = HEDITOR_MATTE_HOME / "assets/models/selfie_multiclass_256x256.tflite"
HEDITOR_HAND_MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
HEDITOR_DEPTH_MODEL_SHA256 = "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"
DESIGN_FILE = ROOT / "effects/templates/cineflux-flow-DESIGN.md"
SVG_PATH_DATA = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9eE+.,\-\s]+")
SVG_MORPH_EASES = {"power1.inOut", "power2.inOut", "power2.out", "sine.inOut"}
EFFECT_LABELS = {
    "digital-punch-in": "ZOOM DIGITAL",
    "digital-rack-focus": "FOCO DIGITAL · SIMULAÇÃO",
    "animated-cards": "CARTÕES ANIMADOS · TESTE",
    "phone-counters": "CELULAR COM CONTADORES",
    "floating-notification": "NOTIFICAÇÃO FLUTUANTE · TESTE",
    "css-3d-card": "CARTÃO 3D CSS · TESTE",
    "newspaper-headline": "MANCHETE EDITORIAL · TESTE",
    "orbit-animation": "ÓRBITA DE ELEMENTOS · TESTE",
    "time-lapse-dawn": "TIME-LAPSE · TESTE",
    "letter-by-letter-title": "TÍTULO LETRA A LETRA · TESTE",
    "title-zoom": "ZOOM TIPOGRÁFICO · TESTE",
    "video-inset-morph": "VÍDEO INSET MORPH · TESTE",
    "proof-window-layout": "JANELA DE PROVA · TESTE",
    "proof-fullscreen-layout": "PROVA EM TELA CHEIA · TESTE",
    "motion-path": "MOTION PATH · TESTE",
    "gsap-ease-pack": "CURVAS GSAP · TESTE",
    "gsap-physics-2d": "FÍSICA GSAP 2D · TESTE",
    "deterministic-scramble-text": "M08 · TEXTO EMBARALHADO · TESTE",
    "svg-motion": "DESENHO SVG · TESTE",
    "gsap-text-plugin": "M06 · TEXTPLUGIN · TESTE",
    "parallax-2p5d": "PARALLAX 2.5D · TESTE",
    "ai-reveal-split": "REVELAÇÃO SPLIT/WIPE · TESTE",
    "kinetic-stamp": "CARIMBO ANIMADO · TESTE",
    "whip-pan-burst": "WHIP PAN SIMULADO · TESTE",
    "reticle-zoom": "ZOOM GRADUAL COM MIRA · TESTE",
    "crt-monitor-frame": "MOLDURA CRT · TESTE",
    "crt-channel-switch": "TROCA DE CANAL CRT · TESTE",
    "runway-clearance": "LIBERAÇÃO DE PISTA · TESTE",
    "data-exit-declaration": "DECLARAÇÃO DE SAÍDA · TESTE",
    "data-inspection": "INSPECTION · TESTE",
    "data-route": "DATA ROUTE · TESTE",
    "crt-role-tint": "TINTA FOSFORESCENTE · TESTE",
    "crt-power-off-cta": "CRT POWER-OFF · TESTE",
    "split-flap-board": "SPLIT-FLAP · TESTE",
    "svg-morph": "MORPH SVG",
    "point-tracking-overlay": "TRACKING DE PONTO",
    "hand-tracking-overlay": "A04 · TRACKING DE MÃOS",
    "plane-mapped-text": "D02 · PLANO MAPEADO",
    "depth-map-look": "FOG DE PROFUNDIDADE",
    "depth-photo-parallax": "D16 · PARALLAX DE FOTO POR PROFUNDIDADE",
    "rgb-edge-look": "D07 · CONTORNO RGB · TESTE",
    "threejs-product-occlusion": "A07 · PRODUTO 3D + OCLUSÃO",
    "threejs-physics-scene": "CENA 3D COM FÍSICA",
    "audio-reactive-visualizer": "A09 · ENERGIA REAL DA VOZ + ECG ILUSTRATIVO",
    "text-behind-subject": "TEXTO ATRÁS DA PESSOA",
    "subject-background-reveal": "D13 · REVELAÇÃO DO FUNDO",
    "kinetic-captions": "LEGENDAS CINÉTICAS",
}
HYPERFRAMES_CONFIG = {
    "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
    "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
    "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
}

# Effects that write the same visual property on the video layer cannot run at
# the same time. Disjoint intervals remain composable and keep a single source.
OVERLAPPING_EFFECT_CONFLICTS = {
    frozenset(("digital-punch-in", "reticle-zoom")): "Ambos alteram a escala do palco de vídeo.",
    frozenset(("digital-punch-in", "whip-pan-burst")): "Ambos transformam o palco de vídeo.",
    frozenset(("reticle-zoom", "whip-pan-burst")): "Ambos transformam o palco de vídeo.",
    frozenset(("digital-rack-focus", "whip-pan-burst")): "Ambos aplicam filtro ao palco de vídeo.",
    frozenset(("video-inset-morph", "proof-window-layout")): "Ambos transformam o palco de vídeo e sua janela.",
    frozenset(("video-inset-morph", "proof-fullscreen-layout")): "A janela lateral e a prova em tela cheia controlam o mesmo palco.",
    frozenset(("proof-window-layout", "proof-fullscreen-layout")): "Os dois layouts controlam o mesmo palco e não podem ficar ativos juntos.",
    frozenset(("depth-map-look", "rgb-edge-look")): "Ambos substituem o vídeo-base por um arquivo de look pré-processado.",
}
DOM_ID_CONFLICTS = {
    frozenset(("crt-power-off-cta", "split-flap-board")): "O CRT power-off já contém seu letreiro split-flap.",
}
EFFECT_INSTANCE_ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
# These effects own one full-frame, preprocessed asset/scene per job. Repeating
# the adapter would replace that shared asset rather than create an independent
# timeline instance; consolidate their cues into one configuration instead.
NON_REPEATABLE_EFFECT_IDS = {"depth-map-look", "depth-photo-parallax", "rgb-edge-look", "threejs-physics-scene", "threejs-product-occlusion"}
SUPPORTED_VIDEO = {".mp4"}
SUPPORTED_AUDIO = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav"}
BRAND_MARKERS = re.compile(r"CINEFLUX|VINEFLUX|EFEITO\s+EM\s+TESTE", re.I)


class _RenderedText(HTMLParser):
    """Collect visible body text, excluding code and document metadata."""

    _ignored = {"head", "script", "style", "title", "noscript", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.ignore_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "body":
            self.in_body = True
        if tag in self._ignored:
            self.ignore_depth += 1
        if any(key.lower() == "hidden" for key, _ in attrs):
            self.ignore_depth += 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._ignored and self.ignore_depth:
            self.ignore_depth -= 1
        if tag == "body":
            self.in_body = False

    def handle_data(self, data: str) -> None:
        if self.in_body and not self.ignore_depth:
            self.parts.append(data)


def visible_text(markup: str) -> str:
    parser = _RenderedText()
    parser.feed(markup)
    return " ".join(parser.parts)


def assert_no_visible_brand_or_test_label(markup: str) -> None:
    if BRAND_MARKERS.search(visible_text(markup)):
        raise ValueError("A composição final ainda contém texto visível de marca ou de teste.")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def resolve_style_preset(selector: str) -> tuple[Path, dict[str, Any]]:
    token = selector.strip().casefold()
    if not token:
        raise ValueError("Informe o slug do estilo ou o ID ST01–ST49.")
    matches = []
    for path in sorted(STYLE_PRESETS.glob("*.json")):
        profile = read_json(path)
        identifiers = {path.stem.casefold()}
        for key in ("id", "taskId"):
            value = profile.get(key)
            if isinstance(value, str):
                identifiers.add(value.casefold())
        if token in identifiers:
            matches.append((path, profile))
    if not matches:
        raise ValueError(f"Preset Heditor não encontrado: {selector}. Consulte effects/presets/heditor-49/.")
    if len(matches) != 1:
        raise ValueError(f"O identificador de preset é ambíguo: {selector}.")
    path, profile = matches[0]
    if profile.get("id") != path.stem:
        raise ValueError(f"O ID do perfil não corresponde ao nome do arquivo: {path.relative_to(ROOT)}.")
    task_id = profile.get("taskId")
    if not isinstance(task_id, str) or not re.fullmatch(r"ST\d{2}", task_id):
        raise ValueError(f"ID de estilo inválido no perfil: {path.relative_to(ROOT)}.")
    source_ref = profile.get("source", {}).get("path")
    if source_ref and not (ROOT / source_ref).is_file():
        raise FileNotFoundError(f"A referência Heditor do preset está ausente: {source_ref}")
    return path, profile


def style_preset_selection(selector: str | None) -> dict[str, str] | None:
    if selector is None:
        return None
    path, profile = resolve_style_preset(selector)
    return {
        "id": profile["id"],
        "taskId": profile["taskId"],
        "name": profile["name"],
        "profilePath": path.relative_to(ROOT).as_posix(),
    }


def inline_json(value: Any) -> str:
    """Serialize data for an inline script without allowing an HTML </script> escape."""
    encoded = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    return encoded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def load_caption_cues(path: Path, source_start: float, clip_duration: float,
                      timebase: str, hold_after: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("O arquivo de legendas excede o limite local de 5 MB.")
    raw = path.read_text(encoding="utf-8-sig")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        match = re.fullmatch(r"\s*window\.CAPTION_CUES\s*=\s*(\[[\s\S]*\])\s*;?\s*", raw)
        if not match:
            raise ValueError("Legendas devem ser um array JSON ou um literal window.CAPTION_CUES, sem código executável.")
        payload = json.loads(match.group(1))
    if not isinstance(payload, list):
        raise ValueError("O arquivo de legendas deve conter um array de cues.")
    if timebase not in ("source", "segment"):
        raise ValueError("A base temporal das legendas deve ser source ou segment.")
    if not math.isfinite(hold_after) or not 0 <= hold_after <= 1.5:
        raise ValueError("captionHold deve ficar entre 0 e 1,5 s.")
    time_offset = source_start if timebase == "source" else 0.0
    clip_start, clip_end = time_offset, time_offset + clip_duration
    spoken_cues: list[dict[str, Any]] = []
    for cue in payload:
        if not isinstance(cue, dict):
            raise ValueError("Cada cue de legenda deve ser um objeto.")
        presentation = cue.get("presentation")
        if presentation is not None and presentation not in ("kinetic", "outline", "panel"):
            raise ValueError("presentation de legenda aceita kinetic, outline ou panel.")
        try:
            cue_start = float(cue.get("start", -1))
            cue_end = float(cue.get("end", -1))
        except (TypeError, ValueError) as error:
            raise ValueError("Os tempos do cue devem ser numéricos.") from error
        if not math.isfinite(cue_start) or not math.isfinite(cue_end):
            raise ValueError("Os tempos do cue devem ser finitos.")
        if cue_end <= clip_start or cue_start >= clip_end:
            continue
        words = cue.get("words")
        if not isinstance(words, list):
            raise ValueError("Cada cue selecionado deve ter uma lista words temporizada.")
        selected_words: list[dict[str, Any]] = []
        for word in words:
            if not isinstance(word, dict) or not isinstance(word.get("text"), str):
                raise ValueError("Cada palavra temporizada deve ter text, start e end.")
            try:
                word_start, word_end = float(word.get("start", -1)), float(word.get("end", -1))
            except (TypeError, ValueError) as error:
                raise ValueError("Os tempos das palavras devem ser numéricos.") from error
            if not all(math.isfinite(value) for value in (word_start, word_end)) or word_end < word_start:
                raise ValueError("Intervalo inválido em uma palavra da transcrição.")
            if word_start < clip_start - 1e-6 or word_end > clip_end + 1e-6:
                continue
            selected_words.append({
                "text": word["text"], "start": max(0.0, word_start - time_offset),
                "end": max(0.0, word_end - time_offset),
            })
        if not selected_words:
            continue
        spoken_cues.append({
            "start": selected_words[0]["start"],
            "spokenEnd": selected_words[-1]["end"],
            "words": selected_words,
            **({"presentation": presentation} if presentation is not None else {}),
        })
    if not spoken_cues:
        raise ValueError("Nenhum cue do arquivo está dentro do trecho selecionado.")
    selected: list[dict[str, Any]] = []
    for index, cue in enumerate(spoken_cues):
        next_start = spoken_cues[index + 1]["start"] if index + 1 < len(spoken_cues) else clip_duration
        display_end = min(clip_duration, next_start, cue["spokenEnd"] + hold_after)
        selected.append({
            "start": cue["start"], "end": max(cue["spokenEnd"], display_end),
            "spokenEnd": cue["spokenEnd"], "words": cue["words"],
            **({"presentation": cue["presentation"]} if "presentation" in cue else {}),
        })
    return selected, {
        "fileName": path.name, "sha256": sha256(path), "timebase": timebase,
        "sourceStart": source_start, "holdAfterSeconds": hold_after,
    }


def run_command(command: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, cwd=str(cwd) if cwd else None, env=env, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", check=False,
    )


def ffprobe(path: Path) -> dict[str, Any]:
    process = run_command([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ])
    if process.returncode:
        raise RuntimeError(f"FFprobe falhou em {path}: {process.stdout[-2000:]}")
    return json.loads(process.stdout)


def duration_of(probe: dict[str, Any]) -> float:
    value = probe.get("format", {}).get("duration")
    if value is None or not math.isfinite(float(value)):
        raise ValueError("O arquivo não informa uma duração válida.")
    return float(value)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for block in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def editing_profile_record(enabled: bool) -> dict[str, str] | None:
    if not enabled:
        return None
    personal_path = ROOT / "work/perfil-pessoal-local.md"
    path = personal_path if personal_path.is_file() else ROOT / ".agents/skills/cineflux/meu-estilo.md"
    if not path.is_file():
        raise FileNotFoundError(
            "O perfil .agents/skills/cineflux/meu-estilo.md não foi encontrado. "
            "Restaure o perfil editável ou omita --use-editing-profile."
        )
    content = path.read_text(encoding="utf-8")
    pattern = re.search(r"(?m)^##\s+Padrão:\s*(.+?)\s*$", content)
    return {
        "name": "Meu estilo",
        "pattern": pattern.group(1).strip() if pattern else "Perfil editável CineFlux",
        "source": path.relative_to(ROOT).as_posix(),
        "sha256": sha256(path),
    }


def project_asset(project: Path, relative: str, description: str) -> Path:
    candidate = (project / relative).resolve()
    if not candidate.is_relative_to(project.resolve()):
        raise ValueError(f"Caminho de {description} precisa permanecer dentro do trabalho.")
    return candidate


def timeline_source(project: Path, job: dict[str, Any]) -> Path:
    """Return the active timeline media while retaining job['source'] as the original."""
    relative = job.get("renderSource") or job.get("source", "")
    return project_asset(project, str(relative), "mídia da linha do tempo")


def inspect_user_music(source_value: str, *, gain_db: float = -24.0,
                       fade_in: float = 0.4, fade_out: float = 0.8, loop: bool = True) -> dict[str, Any]:
    source = Path(source_value).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Faixa de música fornecida não encontrada: {source}")
    if source.suffix.lower() not in SUPPORTED_AUDIO:
        raise ValueError(f"Formato de música não suportado: {source.suffix}. Use AAC, FLAC, M4A, MP3, OGG ou WAV.")
    source_probe = ffprobe(source)
    if not any(stream.get("codec_type") == "audio" for stream in source_probe.get("streams", [])):
        raise ValueError("O arquivo fornecido não contém uma faixa de áudio.")
    if not math.isfinite(gain_db) or not -60 <= gain_db <= 6:
        raise ValueError("O ganho da música deve ficar entre -60 e +6 dB.")
    if any(not math.isfinite(value) or not 0 <= value <= 10 for value in (fade_in, fade_out)):
        raise ValueError("Fade-in e fade-out devem ficar entre 0 e 10 segundos.")
    return {
        "source": source,
        "sha256": sha256(source),
        "providedFileName": source.name,
        "gainDb": float(gain_db),
        "fadeInSeconds": float(fade_in),
        "fadeOutSeconds": float(fade_out),
        "loop": bool(loop),
        "durationSeconds": duration_of(source_probe),
    }


def prepare_user_music(project: Path, inspected: dict[str, Any]) -> dict[str, Any]:
    source = Path(inspected["source"])
    destination_dir = project / "assets" / "music"
    destination_dir.mkdir(parents=True, exist_ok=True)
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "-", source.stem).strip(".-_")[:48] or "track"
    destination = destination_dir / f"{inspected['sha256'][:12]}-{safe_stem}{source.suffix.lower()}"
    if not destination.exists():
        shutil.copy2(source, destination)
    return {
        "path": destination.relative_to(project).as_posix(),
        "sha256": inspected["sha256"],
        "providedFileName": inspected["providedFileName"],
        "gainDb": inspected["gainDb"],
        "fadeInSeconds": inspected["fadeInSeconds"],
        "fadeOutSeconds": inspected["fadeOutSeconds"],
        "loop": inspected["loop"],
        "durationSeconds": inspected["durationSeconds"],
    }


def ensure_project_path(value: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(WORK_ROOT):
        raise ValueError(f"O trabalho deve ficar dentro de {WORK_ROOT}.")
    return candidate


def inspect_source(source: Path, project: Path, start: float, length: float) -> dict[str, Any]:
    probe = ffprobe(source)
    total = duration_of(probe)
    if start < 0 or length <= 0 or start + length > total + 0.02:
        raise ValueError(f"Trecho {start:.3f}–{start + length:.3f}s fora da fonte ({total:.3f}s).")
    video = next((stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"), None)
    if not video:
        raise ValueError("A fonte não contém vídeo.")
    assets = project / "assets"
    analysis = project / "analysis"
    assets.mkdir(parents=True)
    analysis.mkdir(parents=True)
    local_source = assets / ("source" + source.suffix.lower())
    if local_source.suffix != ".mp4":
        local_source = assets / "source.mp4"
    shutil.copy2(source, local_source)
    # The composition uses the conventional source.mp4 asset name.
    if local_source.name != "source.mp4":
        raise AssertionError("O nome da mídia de composição deveria ser source.mp4.")

    probe_local = ffprobe(local_source)
    manifest = {
        "sourceName": source.name,
        "sourcePath": str(source),
        "sourceSizeBytes": source.stat().st_size,
        "sourceSha256": sha256(source),
        "localCopySha256": sha256(local_source),
        "localCopy": "assets/source.mp4",
        "probe": probe_local,
        "selectedSegment": {"sourceStart": start, "duration": length},
        "createdAt": utc_now(),
    }
    write_json(analysis / "source-manifest.json", manifest)
    write_json(analysis / "source-probe.json", probe_local)

    frame_dir = analysis / "frames"
    frame_dir.mkdir()
    relative_times = sorted({min(length - 0.1, max(0.1, length * part)) for part in (0.08, 0.5, 0.92)})
    for index, relative_time in enumerate(relative_times, 1):
        frame_path = frame_dir / f"frame-{index:02d}-source-{start + relative_time:.2f}s.jpg"
        process = run_command([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start + relative_time:.4f}",
            "-i", str(source), "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "2", str(frame_path),
        ])
        (frame_dir / f"frame-{index:02d}.log").write_text(process.stdout, encoding="utf-8")
        if process.returncode or not frame_path.is_file():
            raise RuntimeError(f"Falha ao extrair quadro de revisão em {start + relative_time:.2f}s: {process.stdout}")
    return {"probe": probe_local, "source": local_source, "manifest": manifest}


def initial_job(
    local_source: Path,
    source_start: float,
    length: float,
    args: argparse.Namespace,
    style_preset: dict[str, str] | None = None,
    editing_profile: dict[str, str] | None = None,
) -> dict[str, Any]:
    audio_present = any(
        stream.get("codec_type") == "audio" for stream in ffprobe(local_source).get("streams", [])
    )
    return {
        "schemaVersion": 1,
        "projectId": args.project_id,
        "revision": 1,
        "request": args.request,
        "stylePreset": style_preset,
        "editingProfile": editing_profile,
        "source": "assets/source.mp4",
        "sourceSegment": {"sourceStart": source_start, "duration": length, "timelineStart": 0.0},
        "profile": {"width": args.width, "height": args.height, "fps": args.fps},
        "audio": {
            "preserveOriginalNarration": audio_present,
            "mix": "original-source-once",
            "backgroundMusic": None,
        },
        "effects": [] if args.no_effect else [{
            "id": "digital-punch-in",
            "label": "ZOOM DIGITAL",
            "timelineStart": args.effect_start,
            "duration": args.effect_duration,
            "peakScale": args.scale,
            "settleScale": args.settle_scale,
            "focus": {"x": args.focus_x, "y": args.focus_y},
            "reason": "Demonstrar o punch-in digital com intensidade revisável.",
        }],
        "testLabelInPreview": False,
        "projectBrandingInExport": False,
        "revisionHistory": [],
    }


def load_job(project: Path) -> dict[str, Any]:
    job_path = project / "job.json"
    if not job_path.is_file():
        raise FileNotFoundError(f"Não encontrei {job_path}; execute o comando init primeiro.")
    job = read_json(job_path)
    validate_job(project, job)
    return job


def validate_job(project: Path, job: dict[str, Any]) -> None:
    if job.get("schemaVersion") != 1:
        raise ValueError("schemaVersion de job.json não suportado.")
    style_preset = job.get("stylePreset")
    if style_preset is not None:
        if not isinstance(style_preset, dict) or not isinstance(style_preset.get("id"), str):
            raise ValueError("stylePreset deve identificar um perfil Heditor pelo slug.")
        preset_path, preset = resolve_style_preset(style_preset["id"])
        expected_path = preset_path.relative_to(ROOT).as_posix()
        if (
            style_preset.get("taskId") != preset.get("taskId")
            or style_preset.get("name") != preset.get("name")
            or style_preset.get("profilePath") != expected_path
        ):
            raise ValueError("stylePreset em job.json não corresponde ao perfil Heditor local.")
    editing_profile = job.get("editingProfile")
    if editing_profile is not None:
        if not isinstance(editing_profile, dict) or any(
            not isinstance(editing_profile.get(key), str) or not editing_profile[key].strip()
            for key in ("name", "pattern", "source", "sha256")
        ):
            raise ValueError("editingProfile deve registrar nome, padrão, origem e SHA-256 ou ser null.")
        profile_source = Path(editing_profile["source"])
        if profile_source.is_absolute() or ".." in profile_source.parts:
            raise ValueError("A origem de editingProfile deve ser um caminho relativo dentro do projeto.")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", editing_profile["sha256"]):
            raise ValueError("SHA-256 de editingProfile inválido.")
    source = project_asset(project, str(job.get("source", "")), "mídia original")
    if not source.is_file():
        raise FileNotFoundError(f"A cópia local da fonte está ausente: {source}")
    active_source = timeline_source(project, job)
    if not active_source.is_file():
        raise FileNotFoundError(f"A mídia ativa da linha do tempo está ausente: {active_source}")
    clip = job.get("sourceSegment", {})
    source_start = float(clip.get("sourceStart", -1))
    length = float(clip.get("duration", 0))
    if source_start < 0 or length <= 0 or source_start + length > duration_of(ffprobe(active_source)) + 0.02:
        raise ValueError("sourceSegment não cabe na mídia ativa da linha do tempo.")
    profile = job.get("profile", {})
    if int(profile.get("width", 0)) <= 0 or int(profile.get("height", 0)) <= 0 or int(profile.get("fps", 0)) not in (24, 25, 30, 60):
        raise ValueError("Perfil de saída inválido; FPS aceitos: 24, 25, 30 ou 60.")
    audio = job.get("audio", {})
    if not isinstance(audio, dict) or audio.get("mix") != "original-source-once":
        raise ValueError("A configuração de áudio deve preservar a narração original uma única vez.")
    music = audio.get("backgroundMusic")
    if music is not None:
        if not isinstance(music, dict):
            raise ValueError("backgroundMusic deve ser um objeto JSON ou null.")
        music_path = project_asset(project, str(music.get("path", "")), "faixa musical")
        if not music_path.is_file():
            raise FileNotFoundError(f"Faixa de música do trabalho ausente: {music_path}")
        if music_path.suffix.lower() not in SUPPORTED_AUDIO:
            raise ValueError("Formato da faixa de música do trabalho não é suportado.")
        if music.get("sha256") != sha256(music_path):
            raise ValueError("A faixa de música mudou desde que foi copiada para o trabalho.")
        music_probe = ffprobe(music_path)
        if not any(stream.get("codec_type") == "audio" for stream in music_probe.get("streams", [])):
            raise ValueError("A faixa de música configurada não contém áudio.")
        if not math.isclose(float(music.get("durationSeconds", -1)), duration_of(music_probe), abs_tol=0.05):
            raise ValueError("A duração registrada da faixa de música diverge do arquivo local.")
        try:
            gain_db = float(music.get("gainDb", -24))
            fade_in = float(music.get("fadeInSeconds", 0.4))
            fade_out = float(music.get("fadeOutSeconds", 0.8))
        except (TypeError, ValueError) as error:
            raise ValueError("Ganho e fades da música devem ser numéricos.") from error
        if not math.isfinite(gain_db) or not -60 <= gain_db <= 6:
            raise ValueError("O ganho da música deve ficar entre -60 e +6 dB.")
        if any(not math.isfinite(value) or not 0 <= value <= 10 for value in (fade_in, fade_out)):
            raise ValueError("Fade-in e fade-out devem ficar entre 0 e 10 segundos.")
        if not isinstance(music.get("loop"), bool):
            raise ValueError("loop da música deve ser true ou false.")
        if fade_in > length or fade_out > length:
            raise ValueError("Os fades da música não podem ultrapassar a duração do trecho.")
    effects = job.get("effects", [])
    if not isinstance(effects, list) or any(not isinstance(item, dict) for item in effects):
        raise ValueError("effects deve ser uma lista de objetos de efeito.")
    sequence_windows = job.get("sequenceWindows", [])
    sequence_by_id: dict[str, tuple[float, float]] = {}
    if not isinstance(sequence_windows, list):
        raise ValueError("sequenceWindows deve ser uma lista de janelas de assinatura.")
    previous_sequence_end = 0.0
    for window in sequence_windows:
        if not isinstance(window, dict):
            raise ValueError("Cada sequenceWindow deve ser um objeto JSON.")
        signature_id = window.get("signatureId")
        try:
            window_start = float(window.get("start", -1))
            window_duration = float(window.get("duration", 0))
        except (TypeError, ValueError) as error:
            raise ValueError("Os tempos de sequenceWindows devem ser numéricos.") from error
        window_end = window_start + window_duration
        if not isinstance(signature_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", signature_id):
            raise ValueError("Cada sequenceWindow precisa de signatureId único e válido.")
        if signature_id in sequence_by_id:
            raise ValueError("signatureId precisa ser único em sequenceWindows.")
        if not math.isfinite(window_start) or not math.isfinite(window_duration) or window_start < previous_sequence_end - 1e-6 or window_duration <= 0 or window_end > length + 1e-6:
            raise ValueError("As sequenceWindows devem ser válidas, ordenadas e sem sobreposição dentro do trecho.")
        sequence_by_id[signature_id] = (window_start, window_end)
        previous_sequence_end = window_end
    if sequence_by_id:
        for item in effects:
            signature_id = item.get("signatureId")
            if signature_id not in sequence_by_id:
                raise ValueError("Todo efeito de um job sequencial deve apontar para uma sequenceWindow existente.")
            window_start, window_end = sequence_by_id[str(signature_id)]
            try:
                effect_start = float(item.get("timelineStart", -1))
                effect_end = effect_start + float(item.get("duration", 0))
            except (TypeError, ValueError) as error:
                raise ValueError("Os tempos dos efeitos sequenciais devem ser numéricos.") from error
            if effect_start < window_start - 1e-6 or effect_end > window_end + 1e-6:
                raise ValueError(f"O efeito {item.get('id')} excede a janela {signature_id}.")
    effect_ids = [item.get("id") for item in effects]
    if any(not isinstance(effect_id, str) for effect_id in effect_ids):
        raise ValueError("Cada efeito precisa de um ID textual registrado.")
    instance_ids = [item.get("instanceId") for item in effects if item.get("instanceId") is not None]
    if any(not isinstance(instance_id, str) or not EFFECT_INSTANCE_ID_PATTERN.fullmatch(instance_id) for instance_id in instance_ids):
        raise ValueError("instanceId deve começar com letra e conter até 32 letras, números, hífen ou sublinhado.")
    if len(instance_ids) != len(set(instance_ids)):
        raise ValueError("instanceId precisa ser único em todo o job.")
    effect_counts: dict[str, int] = {}
    for effect_id in effect_ids:
        effect_counts[effect_id] = effect_counts.get(effect_id, 0) + 1
    for repeated_id, count in effect_counts.items():
        if count < 2:
            continue
        if repeated_id in NON_REPEATABLE_EFFECT_IDS:
            raise ValueError(
                f"{repeated_id} usa um artefato global por job; consolide as ocorrências em uma única instância."
            )
        repeated = [item for item in effects if item.get("id") == repeated_id]
        if any(not item.get("instanceId") for item in repeated):
            raise ValueError(f"Ao repetir {repeated_id}, cada ocorrência precisa de instanceId próprio.")
        try:
            windows = sorted(
                (float(item.get("timelineStart", -1)), float(item.get("timelineStart", -1)) + float(item.get("duration", 0)), item["instanceId"])
                for item in repeated
            )
        except (TypeError, ValueError) as error:
            raise ValueError(f"As janelas temporais das instâncias {repeated_id} devem ser numéricas.") from error
        for previous, current in zip(windows, windows[1:]):
            if intervals_overlap(previous[0], previous[1], current[0], current[1]):
                raise ValueError(
                    f"As instâncias {repeated_id} ({previous[2]}, {current[2]}) se sobrepõem; "
                    "use janelas sequenciais ou consolide-as em uma configuração com eventos."
                )
    if not effects:
        if sequence_by_id:
            raise ValueError("Um job sem efeitos não pode declarar sequenceWindows.")
        return
    if len(effects) > 1:
        for left_index, left in enumerate(effects):
            for right in effects[left_index + 1:]:
                dom_conflict = DOM_ID_CONFLICTS.get(frozenset((left.get("id"), right.get("id"))))
                if dom_conflict:
                    left_start = float(left.get("timelineStart", -1))
                    left_end = left_start + float(left.get("duration", 0))
                    right_start = float(right.get("timelineStart", -1))
                    right_end = right_start + float(right.get("duration", 0))
                    overlaps = intervals_overlap(left_start, left_end, right_start, right_end)
                    isolated = bool(left.get("instanceId")) and bool(right.get("instanceId"))
                    if not overlaps and isolated:
                        continue
                    raise ValueError(
                        f"Combinação incompatível: {left.get('id')} + {right.get('id')}. {dom_conflict} "
                        "Instâncias só podem ser sequenciais quando ambas têm instanceId próprio."
                    )
        for left_index, left in enumerate(effects):
            left_start = float(left.get("timelineStart", -1))
            left_end = left_start + float(left.get("duration", 0))
            for right in effects[left_index + 1:]:
                conflict = OVERLAPPING_EFFECT_CONFLICTS.get(frozenset((left.get("id"), right.get("id"))))
                if not conflict:
                    continue
                right_start = float(right.get("timelineStart", -1))
                right_end = right_start + float(right.get("duration", 0))
                if intervals_overlap(left_start, left_end, right_start, right_end):
                    raise ValueError(
                        f"Combinação incompatível no intervalo: {left.get('id')} + {right.get('id')}. {conflict}"
                    )
        for item in effects:
            single_effect_job = {**job, "effects": [item]}
            validate_job(project, single_effect_job)
        return
    effect = effects[0]
    effect_id = effect.get("id")
    if effect_id not in EFFECT_LABELS:
        raise ValueError(f"Efeito não disponível no fluxo local: {effect_id!r}.")
    start = float(effect.get("timelineStart", -1))
    effect_duration = float(effect.get("duration", 0))
    min_duration = 0.4 if effect_id == "digital-punch-in" else 0.2
    if (not math.isfinite(start) or start < 0 or not math.isfinite(effect_duration)
            or effect_duration < min_duration or not interval_fits_timeline(start, effect_duration, length)):
        raise ValueError("Intervalo do efeito fora da linha do tempo.")
    effect_label = effect.get("label", EFFECT_LABELS[effect_id])
    if not isinstance(effect_label, str) or not effect_label.strip() or len(effect_label) > 64:
        raise ValueError("O rótulo do efeito deve ter de 1 a 64 caracteres.")
    if effect_id == "digital-punch-in":
        peak = float(effect.get("peakScale", 0))
        settle = float(effect.get("settleScale", 0))
        focus = effect.get("focus", {})
        if not (1.01 <= peak <= 1.3 and 1 <= settle <= peak):
            raise ValueError("Escala do punch-in fora do intervalo validado (1.01–1.30).")
        if any(not 0 <= float(focus.get(axis, -1)) <= 100 for axis in ("x", "y")):
            raise ValueError("Ponto focal precisa estar normalizado entre 0 e 100.")
        return

    if effect_id == "digital-rack-focus":
        try:
            blur_radius = float(effect.get("blurRadius", 2.2))
            focus_duration = float(effect.get("focusDuration", 0.18))
        except (TypeError, ValueError) as error:
            raise ValueError("blurRadius e focusDuration devem ser numéricos.") from error
        if not math.isfinite(blur_radius) or not 0.5 <= blur_radius <= 16:
            raise ValueError("blurRadius deve ficar entre 0,5 e 16 px para a simulação local.")
        if not math.isfinite(focus_duration) or not 0.06 <= focus_duration < effect_duration - 0.03:
            raise ValueError("focusDuration deve ser ao menos 0,06 s e menor que a duração total do pulso.")
        if effect.get("targetLayer", "video-stage") != "video-stage":
            raise ValueError("digital-rack-focus suporta somente targetLayer=video-stage neste incremento.")
        return

    if effect_id == "animated-cards":
        if effect_duration < 1:
            raise ValueError("animated-cards requer ao menos 1 s para revelar e retirar o conjunto de cartões.")
        cards = effect.get("cards")
        if not isinstance(cards, list) or not 2 <= len(cards) <= 4:
            raise ValueError("animated-cards requer de 2 a 4 cartões em JSON.")
        for index, card in enumerate(cards):
            if not isinstance(card, dict):
                raise ValueError(f"Cartão {index + 1} deve ser um objeto JSON.")
            for key, limit in (("title", 36), ("detail", 72)):
                value = card.get(key)
                if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                    raise ValueError(f"Cartão {index + 1}: {key} deve ter de 1 a {limit} caracteres imprimíveis.")
        try:
            stagger = float(effect.get("stagger", 0.2))
            bottom = float(effect.get("bottom", 350))
        except (TypeError, ValueError) as error:
            raise ValueError("stagger e bottom devem ser numéricos.") from error
        if not math.isfinite(stagger) or not 0.05 <= stagger <= 0.4:
            raise ValueError("animated-cards.stagger deve ficar entre 0,05 e 0,4 s.")
        if not math.isfinite(bottom) or not 260 <= bottom <= 600 or bottom + 530 > int(profile["height"]):
            raise ValueError("animated-cards.bottom deve manter o painel dentro da área de saída.")
        accent = effect.get("accent", "#caff62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("animated-cards.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "phone-counters":
        if effect_duration < 1.8:
            raise ValueError("phone-counters requer ao menos 1,8 s para entrada e contagem visível.")
        stats = effect.get("stats")
        if not isinstance(stats, list) or not 2 <= len(stats) <= 4:
            raise ValueError("phone-counters requer de 2 a 4 métricas numéricas.")
        for index, item in enumerate(stats):
            if not isinstance(item, dict):
                raise ValueError(f"Métrica {index + 1} deve ser um objeto JSON.")
            label = item.get("label")
            value = item.get("value")
            suffix = item.get("suffix", "")
            if not isinstance(label, str) or not 2 <= len(label.strip()) <= 18 or any(ord(char) < 32 for char in label):
                raise ValueError(f"Métrica {index + 1}: label deve ter de 2 a 18 caracteres imprimíveis.")
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 999999:
                raise ValueError(f"Métrica {index + 1}: value deve ser um inteiro entre 0 e 999999.")
            if not isinstance(suffix, str) or len(suffix) > 8 or any(ord(char) < 32 for char in suffix):
                raise ValueError(f"Métrica {index + 1}: suffix pode ter até 8 caracteres imprimíveis.")
        try:
            right = float(effect.get("right", 42))
            bottom = float(effect.get("bottom", 410))
        except (TypeError, ValueError) as error:
            raise ValueError("phone-counters.right e bottom devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (right, bottom)) or right < 0 or bottom < 0 or right + 370 > int(profile["width"]) or bottom + 640 > int(profile["height"]):
            raise ValueError("phone-counters deve caber no quadro de saída.")
        accent = effect.get("accent", "#caff62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("phone-counters.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "floating-notification":
        items = effect.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 3:
            raise ValueError("floating-notification requer de 1 a 3 itens temporizados.")
        previous_end = 0.0
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                raise ValueError(f"Notificação {index + 1} deve ser um objeto JSON.")
            try:
                offset, item_duration = float(item.get("startOffset", -1)), float(item.get("duration", 0))
            except (TypeError, ValueError) as error:
                raise ValueError(f"Notificação {index + 1} precisa de tempos numéricos.") from error
            if not math.isfinite(offset) or not math.isfinite(item_duration) or offset < previous_end - 1e-6 or item_duration < 0.45 or offset + item_duration > effect_duration + 1e-6:
                raise ValueError(f"Tempos da notificação {index + 1} inválidos, sobrepostos ou fora da janela do efeito.")
            for key, limit in (("kicker", 24), ("title", 36), ("detail", 72)):
                value = item.get(key)
                if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                    raise ValueError(f"Notificação {index + 1}: {key} deve ter de 1 a {limit} caracteres imprimíveis.")
            previous_end = offset + item_duration
        try:
            bottom = float(effect.get("bottom", 350))
        except (TypeError, ValueError) as error:
            raise ValueError("floating-notification.bottom deve ser numérico.") from error
        if not math.isfinite(bottom) or not 260 <= bottom <= 600 or bottom + 340 > int(profile["height"]):
            raise ValueError("floating-notification.bottom deve manter o cartão dentro da área de saída.")
        if effect.get("corner", "right") not in ("left", "right"):
            raise ValueError("floating-notification.corner aceita somente left ou right.")
        accent = effect.get("accent", "#caff62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("floating-notification.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "css-3d-card":
        if effect_duration < 2.4:
            raise ValueError("css-3d-card requer ao menos 2,4 s para entrada, inclinação, repouso e saída.")
        if int(profile["width"]) < 720:
            raise ValueError("css-3d-card requer largura de saída de pelo menos 720 px para manter o conteúdo legível.")
        content = effect.get("content")
        if not isinstance(content, dict):
            raise ValueError("css-3d-card.content deve ser um objeto JSON.")
        mode = content.get("mode", "card")
        if mode not in ("card", "full-frame-glass-slab"):
            raise ValueError("css-3d-card.content.mode aceita card ou full-frame-glass-slab.")
        if mode == "full-frame-glass-slab":
            if content.get("behindSubject", False) is not False:
                raise ValueError("full-frame-glass-slab não pode ser combinado com behindSubject.")
            try:
                perspective = float(content.get("perspective", 1600))
                rotation_x = float(content.get("rotationX", 16))
                rotation_y = float(content.get("rotationY", -24))
                rotation_z = float(content.get("rotationZ", -2))
                scale = float(content.get("scale", 0.76))
            except (TypeError, ValueError) as error:
                raise ValueError("A geometria full-frame-glass-slab deve ser numérica.") from error
            if not all(math.isfinite(value) for value in (perspective, rotation_x, rotation_y, rotation_z, scale)):
                raise ValueError("A geometria full-frame-glass-slab precisa ser finita.")
            if not 900 <= perspective <= 2400 or not 5 <= rotation_x <= 35 or not -40 <= rotation_y <= 40 or abs(rotation_y) < 8 or not -8 <= rotation_z <= 8 or not 0.58 <= scale <= 0.9:
                raise ValueError("Perspectiva, rotações ou escala do full-frame-glass-slab fora dos limites validados.")
            return
        behind_subject = content.get("behindSubject", False)
        if not isinstance(behind_subject, bool):
            raise ValueError("css-3d-card.content.behindSubject deve ser booleano.")
        try:
            anchor_x = float(content.get("anchorX", 50))
            anchor_y = float(content.get("anchorY", 50))
        except (TypeError, ValueError) as error:
            raise ValueError("css-3d-card.anchorX/anchorY devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (anchor_x, anchor_y)) or not 0 <= anchor_x <= 100 or not 0 <= anchor_y <= 100:
            raise ValueError("css-3d-card.anchorX/anchorY devem ficar entre 0 e 100%.")
        card_width = min(820.0, float(profile["width"]) - 128.0)
        if anchor_x * float(profile["width"]) / 100 < card_width / 2 or anchor_x * float(profile["width"]) / 100 + card_width / 2 > float(profile["width"]):
            raise ValueError("css-3d-card.anchorX posicionaria o cartão fora do quadro.")
        if behind_subject and (anchor_y * float(profile["height"]) / 100 + 470 > float(profile["height"])):
            raise ValueError("css-3d-card.anchorY posicionaria o palco atrás do sujeito fora do quadro.")
        for key, limit in (("kicker", 28), ("title", 32), ("accentLine", 32), ("footer", 40)):
            value = content.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                raise ValueError(f"css-3d-card.content.{key} deve ter de 1 a {limit} caracteres imprimíveis.")
        try:
            perspective = float(effect.get("perspective", 900))
            rotation_x = float(effect.get("rotationX", 22))
            rotation_y = float(effect.get("rotationY", 58))
            depth = float(effect.get("depth", 44))
            bottom = float(effect.get("bottom", 500))
        except (TypeError, ValueError) as error:
            raise ValueError("Parâmetros geométricos do css-3d-card devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (perspective, rotation_x, rotation_y, depth, bottom)):
            raise ValueError("Parâmetros geométricos do css-3d-card precisam ser finitos.")
        if not 500 <= perspective <= 1600 or not 10 <= rotation_x <= 40 or not 25 <= rotation_y <= 75 or not 12 <= depth <= 70:
            raise ValueError("Perspectiva, rotações ou profundidade do css-3d-card fora dos limites validados.")
        if not 300 <= bottom <= 700 or bottom + 470 > int(profile["height"]):
            raise ValueError("css-3d-card.bottom deve manter o palco dentro do perfil de saída.")
        return

    if effect_id == "newspaper-headline":
        if effect_duration < 2.8:
            raise ValueError("newspaper-headline requer ao menos 2,8 s para revelar e ler o painel editorial.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("newspaper-headline requer perfil de ao menos 720×1050 px para manter a leitura.")
        content = effect.get("content")
        if not isinstance(content, dict):
            raise ValueError("newspaper-headline.content deve ser um objeto JSON.")
        for key, limit in (("section", 28), ("masthead", 32), ("headline", 48), ("deck", 84)):
            value = content.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                raise ValueError(f"newspaper-headline.content.{key} deve ter de 1 a {limit} caracteres imprimíveis.")
        accent = effect.get("accent", "#caff62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("newspaper-headline.accent deve ser uma cor hexadecimal #RRGGBB.")
        try:
            bottom = float(effect.get("bottom", 250))
        except (TypeError, ValueError) as error:
            raise ValueError("newspaper-headline.bottom deve ser numérico.") from error
        if not math.isfinite(bottom) or not 140 <= bottom <= 500 or bottom + 650 > int(profile["height"]):
            raise ValueError("newspaper-headline.bottom deve manter o painel dentro do perfil de saída.")
        return

    if effect_id == "orbit-animation":
        if effect_duration < 2.2:
            raise ValueError("orbit-animation requer ao menos 2,2 s para revelar e percorrer a trajetória.")
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("orbit-animation.config deve ser um objeto JSON.")
        if "behindSubject" in config and not isinstance(config["behindSubject"], bool):
            raise ValueError("orbit-animation.config.behindSubject deve ser booleano.")
        if "virtualStage" in config and not isinstance(config["virtualStage"], bool):
            raise ValueError("orbit-animation.config.virtualStage deve ser booleano.")
        if config.get("virtualStage") is True and config.get("behindSubject") is not True:
            raise ValueError("orbit-animation.config.virtualStage requer behindSubject=true para compor o sujeito sobre o palco.")
        center = config.get("center")
        if not isinstance(center, dict):
            raise ValueError("orbit-animation.center deve conter x e y em pixels de saída.")
        try:
            center_x, center_y = float(center.get("x", -1)), float(center.get("y", -1))
            radius = float(config.get("radius", 0))
            start_angle = float(config.get("startAngle", 0))
            turns = float(config.get("turns", 0))
            rotor_turns = float(config.get("rotorTurns", 0))
            bottom = float(config.get("bottom", 118))
        except (TypeError, ValueError) as error:
            raise ValueError("Parâmetros de órbita devem ser numéricos.") from error
        width, height = int(profile["width"]), int(profile["height"])
        if not all(math.isfinite(value) for value in (center_x, center_y, radius, start_angle, turns, rotor_turns, bottom)):
            raise ValueError("Parâmetros de órbita precisam ser finitos.")
        if center_x - radius - 140 < 30 or center_x + radius + 140 > width - 30:
            raise ValueError("A órbita horizontal precisa manter itens e painel dentro da saída com margem de 30 px.")
        if center_y - radius < 40 or center_y + radius + 60 > height:
            raise ValueError("A órbita vertical e o rodapé precisam ficar dentro do perfil de saída.")
        if not 140 <= radius <= 560 or not -360 <= start_angle <= 360 or not 0.25 <= turns <= 4 or not 0.1 <= rotor_turns <= 4:
            raise ValueError("Raio, ângulo ou rotações da órbita fora dos limites validados.")
        if not 50 <= bottom <= 260:
            raise ValueError("orbit-animation.bottom deve ficar entre 50 e 260 px.")
        for key, limit in (("centerLabel", 16), ("caption", 36)):
            value = config.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                raise ValueError(f"orbit-animation.{key} deve ter de 1 a {limit} caracteres imprimíveis.")
        items = config.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 3:
            raise ValueError("orbit-animation requer de 1 a 3 itens orbitais.")
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                raise ValueError(f"Item orbital {index + 1} deve ser um objeto JSON.")
            label = item.get("label")
            accent = item.get("accent", "#ffd970")
            if not isinstance(label, str) or not label.strip() or len(label) > 18 or any(ord(char) < 32 for char in label):
                raise ValueError(f"Item orbital {index + 1}: label deve ter de 1 a 18 caracteres imprimíveis.")
            if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
                raise ValueError(f"Item orbital {index + 1}: accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "time-lapse-dawn":
        if effect_duration < 3.0:
            raise ValueError("time-lapse-dawn requer ao menos 3 s para revelar céu, relógio e indicadores.")
        width, height = int(profile["width"]), int(profile["height"])
        if width < 960 or height < 1500:
            raise ValueError("time-lapse-dawn requer perfil de ao menos 960×1500 px para manter o painel legível.")
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("time-lapse-dawn.config deve ser um objeto JSON.")
        try:
            clock_turns = float(config.get("clockTurns", 3))
            sunrise_opacity = float(config.get("sunriseOpacity", 0.92))
            indicator_stagger = float(config.get("indicatorStagger", 0.24))
        except (TypeError, ValueError) as error:
            raise ValueError("Parâmetros de time-lapse devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (clock_turns, sunrise_opacity, indicator_stagger)):
            raise ValueError("Parâmetros de time-lapse precisam ser finitos.")
        if not 0.25 <= clock_turns <= 5 or not 0.6 <= sunrise_opacity <= 1 or not 0.08 <= indicator_stagger <= 0.42:
            raise ValueError("Voltas, opacidade do amanhecer ou intervalo dos indicadores fora dos limites validados.")
        caption = config.get("caption", "O TURNO SEGUE · OS INDICADORES ACENDEM EM SEQUÊNCIA")
        if not isinstance(caption, str) or not caption.strip() or len(caption) > 52 or any(ord(char) < 32 for char in caption):
            raise ValueError("time-lapse-dawn.caption deve ter de 1 a 52 caracteres imprimíveis.")
        accent = config.get("accent", "#d9a441")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("time-lapse-dawn.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "letter-by-letter-title":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("letter-by-letter-title.config deve ser um objeto JSON.")
        text_value = config.get("text")
        if not isinstance(text_value, str) or not text_value.strip() or len(text_value) > 36 or any(ord(char) < 32 for char in text_value):
            raise ValueError("letter-by-letter-title.text deve ter de 1 a 36 caracteres imprimíveis.")
        try:
            stagger = float(config.get("stagger", 0.055))
            reveal_at = float(config.get("revealAt", 2.55))
        except (TypeError, ValueError) as error:
            raise ValueError("stagger e revealAt devem ser numéricos.") from error
        if not math.isfinite(stagger) or not 0.025 <= stagger <= 0.12:
            raise ValueError("letter-by-letter-title.stagger deve ficar entre 0,025 e 0,12 s.")
        if not math.isfinite(reveal_at) or reveal_at < 1.4 or reveal_at > effect_duration - 0.08:
            raise ValueError("letter-by-letter-title.revealAt deve permitir leitura e ocorrer antes do fim do efeito.")
        reveal_duration = 0.42 + max(0, len(text_value) - 1) * stagger
        if reveal_duration + 0.45 > reveal_at:
            raise ValueError("letter-by-letter-title precisa de ao menos 0,45 s de leitura após revelar os caracteres.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("letter-by-letter-title.accent deve ser uma cor hexadecimal #RRGGBB.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("letter-by-letter-title requer perfil de ao menos 720×1050 px.")
        return

    if effect_id == "gsap-text-plugin":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("gsap-text-plugin.config deve ser um objeto JSON.")
        for key, default in (("fromText", "ANTES"), ("toText", "DEPOIS")):
            value = config.get(key, default)
            if not isinstance(value, str) or not value.strip() or len(value) > 44 or any(ord(char) < 32 or char in "<>&" for char in value):
                raise ValueError(f"gsap-text-plugin.{key} deve ter de 1 a 44 caracteres imprimíveis e sem marcação HTML.")
        if config.get("mode", "character") not in ("character", "word"):
            raise ValueError("gsap-text-plugin.mode deve ser character ou word.")
        try:
            type_duration = float(config.get("typeDuration", min(1.6, effect_duration - 0.7)))
        except (TypeError, ValueError) as error:
            raise ValueError("gsap-text-plugin.typeDuration deve ser numérico.") from error
        if not math.isfinite(type_duration) or not 0.6 <= type_duration <= min(3.5, effect_duration - 0.55):
            raise ValueError("gsap-text-plugin.typeDuration deve ficar entre 0,6 s e a duração do efeito menos 0,55 s.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("gsap-text-plugin.accent deve ser uma cor hexadecimal #RRGGBB.")
        if effect_duration < 1.5 or int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("gsap-text-plugin requer ao menos 1,5 s e perfil de 720×1050 px.")
        return

    if effect_id == "title-zoom":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("title-zoom.config deve ser um objeto JSON.")
        text_value = config.get("text")
        if not isinstance(text_value, str) or not text_value.strip() or len(text_value) > 36 or any(ord(char) < 32 for char in text_value):
            raise ValueError("title-zoom.text deve ter de 1 a 36 caracteres imprimíveis.")
        try:
            peak_scale = float(config.get("peakScale", 1.24))
            settle_scale = float(config.get("settleScale", 1.0))
        except (TypeError, ValueError) as error:
            raise ValueError("title-zoom peakScale e settleScale devem ser numéricos.") from error
        if not math.isfinite(peak_scale) or not math.isfinite(settle_scale) or not 1.1 <= peak_scale <= 1.35 or not 0.98 <= settle_scale <= 1.02 or settle_scale > peak_scale:
            raise ValueError("title-zoom exige peakScale 1,1–1,35 e settleScale 0,98–1,02.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("title-zoom.accent deve ser uma cor hexadecimal #RRGGBB.")
        ease = config.get("ease", "power3.out")
        if ease not in ("power2.out", "power3.out", "back.out(1.25)"):
            raise ValueError("title-zoom.ease deve ser power2.out, power3.out ou back.out(1.25).")
        if effect_duration < 1.2:
            raise ValueError("title-zoom requer ao menos 1,2 s para ampliar, estabilizar e sair.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("title-zoom requer perfil de ao menos 720×1050 px.")
        return

    if effect_id == "video-inset-morph":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("video-inset-morph.config deve ser um objeto JSON.")
        title = config.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 36 or any(ord(char) < 32 for char in title):
            raise ValueError("video-inset-morph.title deve ter de 1 a 36 caracteres imprimíveis.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("video-inset-morph.accent deve ser uma cor hexadecimal #RRGGBB.")
        try:
            target_scale = float(config.get("scale", 0.70))
            x_percent = float(config.get("xPercent", 13.4))
            y_percent = float(config.get("yPercent", -6.8))
        except (TypeError, ValueError) as error:
            raise ValueError("video-inset-morph scale e deslocamentos devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (target_scale, x_percent, y_percent)):
            raise ValueError("video-inset-morph exige parâmetros geométricos finitos.")
        if not 0.58 <= target_scale <= 0.82 or not -20 <= x_percent <= 20 or not -20 <= y_percent <= 20:
            raise ValueError("video-inset-morph exige scale 0,58–0,82 e deslocamentos entre -20% e 20%.")
        width, height = int(profile["width"]), int(profile["height"])
        if width < 960 or height < 1500:
            raise ValueError("video-inset-morph requer perfil de ao menos 960×1500 px para a chamada lateral.")
        left = (1 - target_scale) / 2 + x_percent / 100
        right = (1 + target_scale) / 2 + x_percent / 100
        top = (1 - target_scale) / 2 + y_percent / 100
        bottom = (1 + target_scale) / 2 + y_percent / 100
        if min(left, top) < 0.01 or right > 0.99 or bottom > 0.99:
            raise ValueError("video-inset-morph deixaria o quadro transformado fora do canvas.")
        if left * width - 96 < 150:
            raise ValueError("video-inset-morph não deixa largura útil para o texto lateral neste perfil.")
        if effect_duration < 1.2:
            raise ValueError("video-inset-morph requer ao menos 1,2 s para transformar e ler a janela lateral.")
        return

    if effect_id == "proof-window-layout":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("proof-window-layout.config deve ser um objeto JSON.")
        proof_name = config.get("proofImage")
        if not isinstance(proof_name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.(?:jpe?g|png)", proof_name, re.I):
            raise ValueError("proof-window-layout.proofImage deve ser o nome local de um arquivo JPG ou PNG em assets/.")
        proof_path = (project / "assets" / proof_name).resolve()
        if not proof_path.is_relative_to((project / "assets").resolve()) or not proof_path.is_file():
            raise FileNotFoundError("A imagem de prova deve existir dentro da pasta assets do trabalho.")
        if proof_path.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("A imagem de prova excede o limite local de 20 MB.")
        label = config.get("referenceLabel", "QUADRO FIXO · +0,75 S")
        if not isinstance(label, str) or not label.strip() or len(label) > 40 or any(ord(char) < 32 for char in label):
            raise ValueError("proof-window-layout.referenceLabel deve ter de 1 a 40 caracteres imprimíveis.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("proof-window-layout.accent deve ser uma cor hexadecimal #RRGGBB.")
        try:
            split_y = float(config.get("splitY", 0.40))
        except (TypeError, ValueError) as error:
            raise ValueError("proof-window-layout.splitY deve ser numérico.") from error
        if not math.isfinite(split_y) or not 0.36 <= split_y <= 0.44:
            raise ValueError("proof-window-layout.splitY deve ficar entre 0,36 e 0,44.")
        if int(profile["width"]) < 960 or int(profile["height"]) < 1500:
            raise ValueError("proof-window-layout requer perfil de ao menos 960×1500 px.")
        if effect_duration < 1.2:
            raise ValueError("proof-window-layout requer ao menos 1,2 s para revelar e conferir a prova.")
        return

    if effect_id == "proof-fullscreen-layout":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("proof-fullscreen-layout.config deve ser um objeto JSON.")
        proof_name = config.get("proofImage")
        if not isinstance(proof_name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.(?:jpe?g|png)", proof_name, re.I):
            raise ValueError("proof-fullscreen-layout.proofImage deve ser o nome local de um JPG ou PNG em assets/.")
        proof_path = (project / "assets" / proof_name).resolve()
        if not proof_path.is_relative_to((project / "assets").resolve()) or not proof_path.is_file():
            raise FileNotFoundError("A imagem de prova deve existir dentro da pasta assets do trabalho.")
        if proof_path.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("A imagem de prova excede o limite local de 20 MB.")
        label = config.get("referenceLabel", "QUADRO FIXO · +0,50 S")
        if not isinstance(label, str) or not label.strip() or len(label) > 40 or any(ord(char) < 32 for char in label):
            raise ValueError("proof-fullscreen-layout.referenceLabel deve ter de 1 a 40 caracteres imprimíveis.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("proof-fullscreen-layout.accent deve ser uma cor hexadecimal #RRGGBB.")
        transition = config.get("transition", "power3.inOut")
        if transition not in ("power2.inOut", "power3.inOut"):
            raise ValueError("proof-fullscreen-layout.transition aceita power2.inOut ou power3.inOut.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("proof-fullscreen-layout requer perfil de ao menos 720×1050 px.")
        if effect_duration < 1.2:
            raise ValueError("proof-fullscreen-layout requer ao menos 1,2 s para revelar e retirar a prova.")
        return

    if effect_id == "motion-path":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("motion-path.config deve ser um objeto JSON.")
        path_data = config.get("path")
        if not isinstance(path_data, str) or len(path_data) > 6000 or not path_data.strip() or not SVG_PATH_DATA.fullmatch(path_data) or not re.search(r"[Mm]", path_data):
            raise ValueError("motion-path.path deve conter um path SVG iniciado por move-to, com até 6000 caracteres.")
        view_box = config.get("viewBox", "0 0 1080 1920")
        if not isinstance(view_box, str):
            raise ValueError("motion-path.viewBox deve conter quatro números.")
        try:
            view_values = [float(value) for value in re.split(r"[\s,]+", view_box.strip())]
        except ValueError as error:
            raise ValueError("motion-path.viewBox deve conter quatro números finitos.") from error
        if len(view_values) != 4 or not all(math.isfinite(value) for value in view_values) or view_values[2] <= 0 or view_values[3] <= 0:
            raise ValueError("motion-path.viewBox deve conter x, y e dimensões positivas.")
        for key, default in (("stroke", "#61E9FF"), ("accent", "#CAFF62")):
            color = config.get(key, default)
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError(f"motion-path.{key} deve ser uma cor hexadecimal #RRGGBB.")
        try:
            marker_radius = float(config.get("markerRadius", 30))
        except (TypeError, ValueError) as error:
            raise ValueError("motion-path.markerRadius deve ser numérico.") from error
        if not math.isfinite(marker_radius) or not 10 <= marker_radius <= 70:
            raise ValueError("motion-path.markerRadius deve ficar entre 10 e 70.")
        if not isinstance(config.get("autoRotate", True), bool):
            raise ValueError("motion-path.autoRotate deve ser booleano.")
        if effect_duration < 2.4:
            raise ValueError("motion-path requer ao menos 2,4 s para mover e retirar o marcador.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("motion-path requer perfil de ao menos 720×1050 px.")
        return

    if effect_id == "gsap-ease-pack":
        config = effect.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("gsap-ease-pack.config deve ser um objeto JSON.")
        ease_path = config.get("customEasePath", "M0,0 C0.22,0.74 0.22,1 1,1")
        if not isinstance(ease_path, str) or len(ease_path) > 256 or not SVG_PATH_DATA.fullmatch(ease_path) or not re.match(r"(?i)^m\s*0(?:\.0+)?[,\s]+0(?:\.0+)?", ease_path.strip()) or not re.search(r"(?i)(?:[,\s]+)1(?:\.0+)?[,\s]+1(?:\.0+)?\s*$", ease_path.strip()):
            raise ValueError("gsap-ease-pack.customEasePath deve ser um path SVG normalizado que começa em 0,0 e termina em 1,1.")
        try:
            bounce_strength = float(config.get("bounceStrength", 0.68))
            wiggles = int(config.get("wiggles", 6))
            wiggle_distance = float(config.get("wiggleDistance", 68))
            rough_points = int(config.get("roughPoints", 12))
        except (TypeError, ValueError) as error:
            raise ValueError("gsap-ease-pack strength, wiggles, distance e roughPoints devem ser numéricos.") from error
        if not math.isfinite(bounce_strength) or not 0.2 <= bounce_strength <= 0.9:
            raise ValueError("gsap-ease-pack.bounceStrength deve ficar entre 0,2 e 0,9.")
        if not 2 <= wiggles <= 12:
            raise ValueError("gsap-ease-pack.wiggles deve ficar entre 2 e 12.")
        if not math.isfinite(wiggle_distance) or not 20 <= wiggle_distance <= 180:
            raise ValueError("gsap-ease-pack.wiggleDistance deve ficar entre 20 e 180 px.")
        if not 6 <= rough_points <= 40:
            raise ValueError("gsap-ease-pack.roughPoints deve ficar entre 6 e 40.")
        if effect_duration < 3.2:
            raise ValueError("gsap-ease-pack requer ao menos 3,2 s para demonstrar as quatro curvas.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("gsap-ease-pack requer perfil de ao menos 720×1050 px.")
        return

    if effect_id == "gsap-physics-2d":
        config = effect.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("gsap-physics-2d.config deve ser um objeto JSON.")
        try:
            velocity = float(config.get("velocity", 430))
            angle = float(config.get("angle", -55))
            gravity = float(config.get("gravity", 306))
            property_velocity = float(config.get("propertyVelocity", 100))
            property_acceleration = float(config.get("propertyAcceleration", 20))
            property_friction = float(config.get("propertyFriction", 0))
            property_scale_max = float(config.get("propertyScaleMax", 420))
        except (TypeError, ValueError) as error:
            raise ValueError("gsap-physics-2d parameters must be numeric.") from error
        numeric_values = (velocity, angle, gravity, property_velocity, property_acceleration, property_friction, property_scale_max)
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("gsap-physics-2d parameters must be finite.")
        if not 180 <= velocity <= 1000 or not -80 <= angle <= -25 or not 180 <= gravity <= 1200:
            raise ValueError("gsap-physics-2d velocity, angle or gravity is outside the supported range.")
        if not 20 <= property_velocity <= 300 or not -40 <= property_acceleration <= 80:
            raise ValueError("gsap-physics-2d property velocity/acceleration is outside the supported range.")
        if not 0 <= property_friction <= 1 or not 100 <= property_scale_max <= 1000:
            raise ValueError("gsap-physics-2d friction/scale maximum is outside the supported range.")
        label = config.get("propertyLabel", "VALOR FÍSICO")
        if not isinstance(label, str) or not label.strip() or len(label) > 24 or any(ord(char) < 32 for char in label):
            raise ValueError("gsap-physics-2d.propertyLabel must have 1–24 printable characters.")
        if effect_duration < 3.2:
            raise ValueError("gsap-physics-2d requer ao menos 3,2 s para demonstrar os dois plugins.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1050:
            raise ValueError("gsap-physics-2d requer perfil de ao menos 720×1050 px.")
        return

    if effect_id == "deterministic-scramble-text":
        config = effect.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("deterministic-scramble-text.config deve ser um objeto JSON.")
        text = config.get("text", "FLUXO INTEGRADO")
        chars = config.get("chars", "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%&*<>/")
        seed = config.get("seed", 20261204)
        try:
            fps = float(config.get("fps", 15))
        except (TypeError, ValueError) as error:
            raise ValueError("deterministic-scramble-text.fps deve ser numérico.") from error
        try:
            settle_hold = float(config.get("settleHold", 0.5))
        except (TypeError, ValueError) as error:
            raise ValueError("deterministic-scramble-text.settleHold deve ser numérico.") from error
        if not isinstance(text, str) or not text.strip() or len(text) > 40 or any(ord(char) < 32 for char in text):
            raise ValueError("deterministic-scramble-text.text deve conter de 1 a 40 caracteres imprimíveis.")
        if (not isinstance(chars, str) or not 4 <= len(chars) <= 64
                or any(ord(char) < 33 or ord(char) > 126 or char.isspace() for char in chars)
                or len(set(chars)) != len(chars)):
            raise ValueError("deterministic-scramble-text.chars deve conter 4–64 símbolos ASCII imprimíveis, sem espaços ou repetições.")
        if type(seed) is not int or not 0 <= seed <= 0xFFFFFFFF:
            raise ValueError("deterministic-scramble-text.seed deve ser um inteiro de 0 a 4294967295.")
        if not math.isfinite(fps) or not 5 <= fps <= 30:
            raise ValueError("deterministic-scramble-text.fps deve ficar entre 5 e 30.")
        if not math.isfinite(settle_hold) or not 0 <= settle_hold <= 2 or effect_duration - settle_hold < 0.25:
            raise ValueError("deterministic-scramble-text.settleHold deve ficar entre 0–2 s e deixar ao menos 0,25 s para revelar o texto.")
        if effect_duration * fps < 2 or effect_duration < 0.25:
            raise ValueError("deterministic-scramble-text precisa de ao menos dois frames de decodificação.")
        return

    if effect_id == "svg-motion":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("svg-motion.config deve ser um objeto JSON.")
        path_data = config.get("path")
        if not isinstance(path_data, str) or len(path_data) > 6000 or not path_data.strip() or not SVG_PATH_DATA.fullmatch(path_data) or not re.search(r"[Mm]", path_data):
            raise ValueError("svg-motion.path deve conter um path SVG iniciado por move-to, com até 6000 caracteres.")
        view_box = config.get("viewBox", "0 0 900 420")
        if not isinstance(view_box, str):
            raise ValueError("svg-motion.viewBox deve conter quatro números.")
        try:
            view_values = [float(value) for value in re.split(r"[\s,]+", view_box.strip())]
        except ValueError as error:
            raise ValueError("svg-motion.viewBox deve conter quatro números finitos.") from error
        if len(view_values) != 4 or not all(math.isfinite(value) for value in view_values) or view_values[2] <= 0 or view_values[3] <= 0:
            raise ValueError("svg-motion.viewBox deve conter x, y e dimensões positivas.")
        nodes = config.get("nodes")
        if not isinstance(nodes, list) or not 2 <= len(nodes) <= 4:
            raise ValueError("svg-motion.nodes deve conter de 2 a 4 marcos.")
        min_x, min_y, box_width, box_height = view_values
        max_x, max_y = min_x + box_width, min_y + box_height
        for index, node in enumerate(nodes):
            if not isinstance(node, dict):
                raise ValueError(f"svg-motion.nodes[{index}] deve ser um objeto.")
            label = node.get("label")
            if not isinstance(label, str) or not label.strip() or len(label) > 20 or any(ord(char) < 32 for char in label):
                raise ValueError(f"svg-motion.nodes[{index}].label deve ter de 1 a 20 caracteres imprimíveis.")
            try:
                x, y = float(node.get("x", -1)), float(node.get("y", -1))
            except (TypeError, ValueError) as error:
                raise ValueError(f"svg-motion.nodes[{index}] exige coordenadas numéricas.") from error
            if not math.isfinite(x) or not math.isfinite(y) or not min_x + 20 <= x <= max_x - 20 or not min_y + 20 <= y <= max_y - 20:
                raise ValueError(f"svg-motion.nodes[{index}] está fora da área segura do viewBox.")
            if node.get("labelSide", "above") not in ("above", "below"):
                raise ValueError(f"svg-motion.nodes[{index}].labelSide deve ser above ou below.")
            label_y = y - 30 if node.get("labelSide", "above") == "above" else y + 48
            if not min_y + 20 <= label_y <= max_y - 10:
                raise ValueError(f"svg-motion.nodes[{index}] deixaria o rótulo fora da área segura do viewBox.")
        for key, default in (("stroke", "#CAFF62"), ("accent", "#CAFF62")):
            color = config.get(key, default)
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError(f"svg-motion.{key} deve ser uma cor hexadecimal #RRGGBB.")
        try:
            stroke_width = float(config.get("strokeWidth", 15))
            draw_duration = float(config.get("drawDuration", 1.8))
        except (TypeError, ValueError) as error:
            raise ValueError("svg-motion.strokeWidth e drawDuration devem ser numéricos.") from error
        if not math.isfinite(stroke_width) or not 6 <= stroke_width <= 28:
            raise ValueError("svg-motion.strokeWidth deve ficar entre 6 e 28.")
        if not math.isfinite(draw_duration) or not 0.6 <= draw_duration <= 2.6:
            raise ValueError("svg-motion.drawDuration deve ficar entre 0,6 e 2,6 s.")
        if effect_duration < 2.5 or draw_duration > effect_duration - 0.55:
            raise ValueError("svg-motion requer ao menos 2,5 s e espaço após o traçado para conferir os marcos.")
        if int(profile["width"]) < 960 or int(profile["height"]) < 1500:
            raise ValueError("svg-motion requer perfil de ao menos 960×1500 px.")
        return

    if effect_id == "parallax-2p5d":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("parallax-2p5d.config deve ser um objeto JSON.")
        layers = config.get("layers")
        if not isinstance(layers, list) or not 2 <= len(layers) <= 4:
            raise ValueError("parallax-2p5d.layers deve conter de 2 a 4 planos sobre o vídeo-base.")
        previous_offset = float(config.get("baseOffset", 14))
        if not math.isfinite(previous_offset) or not 6 <= previous_offset <= 24:
            raise ValueError("parallax-2p5d.baseOffset deve ficar entre 6 e 24 px.")
        for index, layer in enumerate(layers):
            if not isinstance(layer, dict):
                raise ValueError(f"parallax-2p5d.layers[{index}] deve ser um objeto.")
            for key, limit in (("label", 24), ("detail", 52)):
                value = layer.get(key)
                if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                    raise ValueError(f"parallax-2p5d.layers[{index}].{key} deve ter de 1 a {limit} caracteres imprimíveis.")
            try:
                depth_offset = float(layer.get("depthOffset", 0))
            except (TypeError, ValueError) as error:
                raise ValueError(f"parallax-2p5d.layers[{index}].depthOffset deve ser numérico.") from error
            if not math.isfinite(depth_offset) or not previous_offset + 4 <= depth_offset <= 120:
                raise ValueError("Os depthOffset devem crescer por plano, com ao menos 4 px de diferença e limite de 120 px.")
            previous_offset = depth_offset
        if config.get("axis", "x") not in ("x", "y"):
            raise ValueError("parallax-2p5d.axis aceita x ou y.")
        if config.get("easing", "sine.inOut") not in ("sine.inOut", "power1.inOut", "power2.inOut", "power3.inOut"):
            raise ValueError("parallax-2p5d.easing não está na lista segura de curvas GSAP.")
        accent = config.get("accent", "#61E9FF")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("parallax-2p5d.accent deve ser uma cor hexadecimal #RRGGBB.")
        if effect_duration < 2.5:
            raise ValueError("parallax-2p5d requer ao menos 2,5 s para distinguir os planos em movimento.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("parallax-2p5d requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "depth-photo-parallax":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("depth-photo-parallax.config deve ser um objeto JSON.")
        still_name = config.get("stillImage")
        if not isinstance(still_name, str) or Path(still_name).name != still_name or Path(still_name).suffix.lower() not in (".jpg", ".jpeg", ".png"):
            raise ValueError("depth-photo-parallax.stillImage deve ser o basename de um JPG/PNG dentro de assets/ do job.")
        if config.get("axis", "x") not in ("x", "y"):
            raise ValueError("depth-photo-parallax.axis aceita x ou y.")
        if config.get("easing", "sine.inOut") not in ("sine.inOut", "power1.inOut", "power2.inOut"):
            raise ValueError("depth-photo-parallax.easing não está na lista segura de curvas GSAP.")
        try:
            cut = float(config.get("cut", 0.52))
            soft = float(config.get("soft", 0.2))
            blur = float(config.get("blur", 6.0))
            background_travel = float(config.get("backgroundTravelPx", 16))
            foreground_travel = float(config.get("foregroundTravelPx", 52))
        except (TypeError, ValueError) as error:
            raise ValueError("depth-photo-parallax exige parâmetros numéricos válidos.") from error
        values = (cut, soft, blur, background_travel, foreground_travel)
        if any(not math.isfinite(value) for value in values):
            raise ValueError("depth-photo-parallax não aceita valores não finitos.")
        if not 0.1 <= cut <= 0.9 or not 0.05 <= soft <= 0.6 or not 0 <= blur <= 24:
            raise ValueError("depth-photo-parallax.cut/soft/blur estão fora dos limites do Heditor.")
        if not 8 <= background_travel <= 40 or not 16 <= foreground_travel <= 96 or foreground_travel < background_travel + 8:
            raise ValueError("depth-photo-parallax deve mover a camada frontal mais que o fundo (8–40 px e 16–96 px).")
        if effect_duration < 2.5:
            raise ValueError("depth-photo-parallax requer ao menos 2,5 s para mostrar movimento diferencial.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("depth-photo-parallax requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "ai-reveal-split":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("ai-reveal-split.config deve ser um objeto JSON.")
        still_name = config.get("stillImage")
        if not isinstance(still_name, str) or Path(still_name).name != still_name or Path(still_name).suffix.lower() not in (".jpg", ".jpeg", ".png"):
            raise ValueError("ai-reveal-split.stillImage deve ser o basename de um JPG/PNG local em assets/.")
        for key, limit in (("stillLabel", 32), ("videoLabel", 32)):
            value = config.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(char) < 32 for char in value):
                raise ValueError(f"ai-reveal-split.{key} deve ter de 1 a {limit} caracteres imprimíveis.")
        try:
            reveal_start = float(config.get("revealStart", 0.35))
            reveal_duration = float(config.get("revealDuration", 2.8))
        except (TypeError, ValueError) as error:
            raise ValueError("ai-reveal-split.revealStart/revealDuration devem ser numéricos.") from error
        if not math.isfinite(reveal_start) or not 0 <= reveal_start <= effect_duration - 1.0:
            raise ValueError("ai-reveal-split.revealStart deve deixar ao menos 1 s no trecho para a revelação.")
        if not math.isfinite(reveal_duration) or not 0.6 <= reveal_duration <= effect_duration - reveal_start - 0.25:
            raise ValueError("ai-reveal-split.revealDuration deve ficar entre 0,6 s e o fim menos 0,25 s.")
        if config.get("splitDirection", "left-to-right") not in ("left-to-right", "right-to-left", "top-to-bottom", "bottom-to-top"):
            raise ValueError("ai-reveal-split.splitDirection não está na lista de direções permitidas.")
        accent = config.get("accent", "#61E9FF")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("ai-reveal-split.accent deve ser uma cor hexadecimal #RRGGBB.")
        if effect_duration < 2.0:
            raise ValueError("ai-reveal-split requer ao menos 2 s para comparar o still e revelar o vídeo.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("ai-reveal-split requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "kinetic-stamp":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("kinetic-stamp.config deve ser um objeto JSON.")
        stamp_text = config.get("stampText")
        if not isinstance(stamp_text, str) or not stamp_text.strip() or len(stamp_text) > 28 or any(ord(char) < 32 for char in stamp_text):
            raise ValueError("kinetic-stamp.stampText deve ter de 1 a 28 caracteres imprimíveis.")
        values: dict[str, float] = {}
        for key, default in (("stampStart", 1.15), ("stampDuration", 1.7), ("left", 50), ("top", 67), ("rotation", -8)):
            try:
                values[key] = float(config.get(key, default))
            except (TypeError, ValueError) as error:
                raise ValueError(f"kinetic-stamp.{key} deve ser numérico.") from error
            if not math.isfinite(values[key]):
                raise ValueError(f"kinetic-stamp.{key} deve ser finito.")
        if values["stampStart"] < 0 or values["stampStart"] > effect_duration - 0.65:
            raise ValueError("kinetic-stamp.stampStart deve deixar espaço para a entrada do carimbo.")
        if not 0.8 <= values["stampDuration"] <= min(4.0, effect_duration - values["stampStart"]):
            raise ValueError("kinetic-stamp.stampDuration deve ficar entre 0,8 s e 4 s, dentro do trecho.")
        if not 12 <= values["left"] <= 88 or not 18 <= values["top"] <= 86:
            raise ValueError("kinetic-stamp.left/top devem manter o carimbo dentro das margens do quadro.")
        if not -18 <= values["rotation"] <= 18:
            raise ValueError("kinetic-stamp.rotation deve ficar entre -18 e 18 graus.")
        accent = config.get("accent", "#ff445d")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("kinetic-stamp.accent deve ser uma cor hexadecimal #RRGGBB.")
        if effect_duration < 1.5 or int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("kinetic-stamp requer ao menos 1,5 s e perfil de 720×1200 px.")
        return

    if effect_id == "whip-pan-burst":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("whip-pan-burst.config deve ser um objeto JSON.")
        direction = config.get("direction", "right")
        if direction not in ("left", "right"):
            raise ValueError("whip-pan-burst.direction deve ser left ou right.")
        values: dict[str, float] = {}
        for key, default in (("start", 1.8), ("duration", 0.72), ("intensity", 120), ("blurRadius", 16)):
            try:
                values[key] = float(config.get(key, default))
            except (TypeError, ValueError) as error:
                raise ValueError(f"whip-pan-burst.{key} deve ser numérico.") from error
            if not math.isfinite(values[key]):
                raise ValueError(f"whip-pan-burst.{key} deve ser finito.")
        if not 0 <= values["start"] <= effect_duration - values["duration"]:
            raise ValueError("whip-pan-burst.start/duration deve caber no trecho.")
        if not 0.45 <= values["duration"] <= 1.0:
            raise ValueError("whip-pan-burst.duration deve ficar entre 0,45 s e 1 s.")
        if not 55 <= values["intensity"] <= 180:
            raise ValueError("whip-pan-burst.intensity deve ficar entre 55 e 180 px.")
        if not 4 <= values["blurRadius"] <= 24:
            raise ValueError("whip-pan-burst.blurRadius deve ficar entre 4 e 24 px.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("whip-pan-burst requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "reticle-zoom":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("reticle-zoom.config deve ser um objeto JSON.")
        values: dict[str, float] = {}
        for key, default in (("start", 1.0), ("duration", 2.4), ("peakScale", 1.2), ("settleScale", 1.08), ("focusX", 50), ("focusY", 40), ("reticleSize", 210)):
            try:
                values[key] = float(config.get(key, default))
            except (TypeError, ValueError) as error:
                raise ValueError(f"reticle-zoom.{key} deve ser numérico.") from error
            if not math.isfinite(values[key]):
                raise ValueError(f"reticle-zoom.{key} deve ser finito.")
        if not 0 <= values["start"] <= effect_duration - values["duration"]:
            raise ValueError("reticle-zoom.start/duration deve caber no trecho.")
        if not 1.2 <= values["duration"] <= min(4.0, effect_duration - values["start"]):
            raise ValueError("reticle-zoom.duration deve ficar entre 1,2 s e 4 s, dentro do trecho.")
        if not 1.05 <= values["peakScale"] <= 1.3 or not 1 <= values["settleScale"] <= values["peakScale"]:
            raise ValueError("reticle-zoom.peakScale/settleScale fora da faixa validada.")
        if not 12 <= values["focusX"] <= 88 or not 12 <= values["focusY"] <= 88:
            raise ValueError("reticle-zoom.focusX/focusY devem manter a mira dentro da margem segura 12–88%.")
        if not 100 <= values["reticleSize"] <= 320:
            raise ValueError("reticle-zoom.reticleSize deve ficar entre 100 e 320 px.")
        accent = config.get("accent", "#caff62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("reticle-zoom.accent deve ser uma cor hexadecimal #RRGGBB.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("reticle-zoom requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "crt-monitor-frame":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("crt-monitor-frame.config deve ser um objeto JSON.")
        try:
            start = float(config.get("start", 0.08))
            duration = float(config.get("duration", effect_duration - start))
            band_duration = float(config.get("bandDuration", 3.2))
        except (TypeError, ValueError) as error:
            raise ValueError("crt-monitor-frame start/duration/bandDuration devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, duration, band_duration)):
            raise ValueError("crt-monitor-frame start/duration/bandDuration devem ser finitos.")
        if start < 0 or duration < 1.8 or start + duration > effect_duration + 1e-6:
            raise ValueError("crt-monitor-frame.start/duration devem caber no trecho e durar ao menos 1,8 s.")
        if band_duration < 0.8 or band_duration > duration - 0.5:
            raise ValueError("crt-monitor-frame.bandDuration deve ficar entre 0,8 s e duration - 0,5 s.")
        accent = config.get("accent", "#39ff6a")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("crt-monitor-frame.accent deve ser uma cor hexadecimal #RRGGBB.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        if width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70:
            raise ValueError("crt-monitor-frame requer perfil vertical de ao menos 720×1200 px.")
        return

    if effect_id == "crt-channel-switch":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("crt-channel-switch.config deve ser um objeto JSON.")
        dock = config.get("dock")
        if not isinstance(dock, dict):
            raise ValueError("crt-channel-switch.dock deve conter x, y e scale.")
        try:
            start = float(config.get("start", 0.9))
            switch_duration = float(config.get("switchDuration", 1.25))
            dock_x = float(dock.get("x", 68))
            dock_y = float(dock.get("y", 30))
            dock_scale = float(dock.get("scale", 0.46))
        except (TypeError, ValueError) as error:
            raise ValueError("crt-channel-switch.start, switchDuration e dock devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, switch_duration, dock_x, dock_y, dock_scale)):
            raise ValueError("crt-channel-switch contém valores não finitos.")
        if start < 0.55 or not 0.7 <= switch_duration <= 2.2 or start + switch_duration > effect_duration - 0.45:
            raise ValueError("crt-channel-switch deve caber no trecho e deixar ao menos 0,45 s de leitura do dock.")
        if not 0.32 <= dock_scale <= 0.72 or not 0 <= dock_x <= 100 or not 0 <= dock_y <= 100:
            raise ValueError("crt-channel-switch.dock está fora da escala ou das coordenadas normalizadas.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        margin_x, margin_y = max(30.0, width * 0.025), max(30.0, height * 0.025)
        center_x, center_y = dock_x * width / 100, dock_y * height / 100
        half_w, half_h = width * dock_scale / 2, height * dock_scale / 2
        if (width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70
                or center_x - half_w < margin_x or center_x + half_w > width - margin_x
                or center_y - half_h < margin_y or center_y + half_h > height - margin_y):
            raise ValueError("crt-channel-switch requer perfil vertical e dock integralmente dentro das margens do canvas.")
        accent = config.get("accent", "#39ff6a")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("crt-channel-switch.accent deve ser uma cor hexadecimal #RRGGBB.")
        channel_label = config.get("channelLabel", "CANAL 02")
        if not isinstance(channel_label, str) or not re.fullmatch(r"[A-Z0-9 -]{1,20}", channel_label):
            raise ValueError("crt-channel-switch.channelLabel deve conter até 20 caracteres ASCII em maiúsculas.")
        return

    if effect_id == "runway-clearance":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("runway-clearance.config deve ser um objeto JSON.")
        dock = config.get("dock")
        if not isinstance(dock, dict):
            raise ValueError("runway-clearance.dock deve conter x, y e scale.")
        try:
            transition_start = float(config.get("transitionStart", 0.55))
            switch_duration = float(config.get("switchDuration", 0.78))
            dock_x = float(dock.get("x", 76))
            dock_y = float(dock.get("y", 22))
            dock_scale = float(dock.get("scale", 0.34))
            hold_start = float(config.get("holdStart", 1.55))
            release_start = float(config.get("releaseStart", 3.42))
            takeoff_duration = float(config.get("takeoffDuration", 0.72))
        except (TypeError, ValueError) as error:
            raise ValueError("runway-clearance.transition, dock, hold, release e takeoff devem ser numéricos.") from error
        timings = (transition_start, switch_duration, dock_x, dock_y, dock_scale, hold_start, release_start, takeoff_duration)
        if not all(math.isfinite(value) for value in timings):
            raise ValueError("runway-clearance contém valores não finitos.")
        if (transition_start < 0.55 or not 0.7 <= switch_duration <= 2.2
                or transition_start + switch_duration > effect_duration - 0.45):
            raise ValueError("runway-clearance exige uma transição CRT válida com tempo de leitura do monitor.")
        if (not 0.32 <= dock_scale <= 0.72 or not 0 <= dock_x <= 100 or not 0 <= dock_y <= 100):
            raise ValueError("runway-clearance.dock está fora da escala ou das coordenadas normalizadas.")
        if (hold_start < transition_start + switch_duration + 0.08
                or release_start < hold_start + 0.7 or release_start + 0.3 + takeoff_duration > effect_duration - 0.04
                or not 0.45 <= takeoff_duration <= 1.2):
            raise ValueError("runway-clearance requer transição, espera, liberação e arrancada ordenadas dentro do trecho.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        margin_x, margin_y = max(30.0, width * 0.025), max(30.0, height * 0.025)
        center_x, center_y = dock_x * width / 100, dock_y * height / 100
        half_w, half_h = width * dock_scale / 2, height * dock_scale / 2
        if (width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70
                or center_x - half_w < margin_x or center_x + half_w > width - margin_x
                or center_y - half_h < margin_y or center_y + half_h > height - margin_y):
            raise ValueError("runway-clearance requer perfil vertical e dock CRT integralmente dentro das margens.")
        accent = config.get("accent", "#39ff6a")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("runway-clearance.accent deve ser uma cor hexadecimal #RRGGBB.")
        channel_label = config.get("channelLabel", "TORRE 01")
        if not isinstance(channel_label, str) or not re.fullmatch(r"[A-Z0-9 -]{1,20}", channel_label):
            raise ValueError("runway-clearance.channelLabel deve conter até 20 caracteres ASCII em maiúsculas.")
        return

    if effect_id == "data-exit-declaration":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("data-exit-declaration.config deve ser um objeto JSON.")
        booth = config.get("booth")
        if not isinstance(booth, dict):
            raise ValueError("data-exit-declaration.booth deve conter x, y, width e height em percentuais.")
        try:
            start = float(config.get("start", 0.08))
            move_duration = float(config.get("moveDuration", 0.38))
            geometry = tuple(float(booth.get(key)) for key in ("x", "y", "width", "height"))
        except (TypeError, ValueError) as error:
            raise ValueError("data-exit-declaration.tempos e geometria devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, move_duration, *geometry)):
            raise ValueError("data-exit-declaration contém valores não finitos.")
        box_x, box_y, box_width, box_height = geometry
        if start < 0 or not 0.2 <= move_duration <= 0.9 or start + move_duration > effect_duration - 1.0:
            raise ValueError("data-exit-declaration deve caber no trecho e manter tempo de leitura.")
        if box_width < 25 or box_height < 25 or box_x < 0 or box_y < 0 or box_x + box_width > 100 or box_y + box_height > 100:
            raise ValueError("data-exit-declaration.booth deve caber no canvas em percentuais.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        target_aspect = (width * box_width / 100) / (height * box_height / 100) if height and box_height else 0
        margin_x, margin_y = max(30.0, width * 0.025), max(30.0, height * 0.025)
        if (width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70
                or abs(aspect - target_aspect) > 0.025
                or box_x * width / 100 < margin_x or (box_x + box_width) * width / 100 > width - margin_x
                or box_y * height / 100 < margin_y or (box_y + box_height) * height / 100 > height - margin_y):
            raise ValueError("data-exit-declaration requer perfil vertical e booth dentro das margens sem distorcer a fonte.")
        lines = config.get("questionLines")
        if (not isinstance(lines, list) or len(lines) != 3
                or any(not isinstance(line, str) or not 1 <= len(line.strip()) <= 28 or "\n" in line or "\r" in line for line in lines)):
            raise ValueError("data-exit-declaration.questionLines deve conter exatamente três linhas curtas.")
        for key, default, maximum in (("controlLabel", "DATA EXIT DECLARATION · CONTROL", 48), ("yesLabel", "SIM", 12), ("noLabel", "NÃO", 12)):
            value = config.get(key, default)
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum or "\n" in value or "\r" in value:
                raise ValueError(f"data-exit-declaration.{key} deve ser uma linha de texto curta.")
        accent = config.get("accent", "#3f7f8c")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("data-exit-declaration.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "data-inspection":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("data-inspection.config deve ser um objeto JSON.")
        camera = config.get("camera")
        if not isinstance(camera, dict):
            raise ValueError("data-inspection.camera deve conter x, y, width e height em percentuais.")
        initial_camera = config.get("initialCamera", {"x": 39.17, "y": 34.4, "width": 28.33, "height": 28.44})
        booth = config.get("booth", {"x": 5.56, "y": 20.83, "width": 51.85, "height": 21.67})
        initial_booth = config.get("initialBooth", {"x": 16, "y": 34.4, "width": 68, "height": 28.4})
        if not all(isinstance(box, dict) for box in (initial_camera, booth, initial_booth)):
            raise ValueError("data-inspection.initialCamera, booth e initialBooth devem conter x, y, width e height.")
        try:
            start = float(config.get("start", 0.95))
            move_duration = float(config.get("moveDuration", 0.42))
            scan_start = float(config.get("scanStart", 1.45))
            scan_duration = float(config.get("scanDuration", 0.72))
            rectangles = [tuple(float(box.get(key)) for key in ("x", "y", "width", "height"))
                          for box in (initial_camera, camera, initial_booth, booth)]
        except (TypeError, ValueError) as error:
            raise ValueError("data-inspection tempos e geometria devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, move_duration, scan_start, scan_duration, *(value for rect in rectangles for value in rect))):
            raise ValueError("data-inspection contém valores não finitos.")
        if (start < 0 or not 0.2 <= move_duration <= 0.9 or start + move_duration > scan_start
                or not 0.45 <= scan_duration <= 1.5 or scan_start + scan_duration > effect_duration - 0.5):
            raise ValueError("data-inspection exige movimento e leitura ordenados dentro do trecho.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        margin_x, margin_y = max(30.0, width * 0.025), max(30.0, height * 0.025)
        for name, (box_x, box_y, box_width, box_height) in zip(("initialCamera", "camera", "initialBooth", "booth"), rectangles):
            if (box_width < 18 or box_height < 18 or box_x < 0 or box_y < 0
                    or box_x + box_width > 100 or box_y + box_height > 100):
                raise ValueError(f"data-inspection.{name} deve caber no canvas em percentuais.")
            if name in ("initialCamera", "camera"):
                target_aspect = (width * box_width / 100) / (height * box_height / 100) if height and box_height else 0
                if (abs(aspect - target_aspect) > 0.025
                        or box_x * width / 100 < margin_x or (box_x + box_width) * width / 100 > width - margin_x
                        or box_y * height / 100 < margin_y or (box_y + box_height) * height / 100 > height - margin_y):
                    raise ValueError(f"data-inspection.{name} deve preservar o aspecto da fonte e respeitar as margens.")
        if width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70:
            raise ValueError("data-inspection exige perfil vertical de ao menos 720×1200 px.")
        lines = config.get("questionLines")
        if (not isinstance(lines, list) or len(lines) != 3
                or any(not isinstance(line, str) or not 1 <= len(line.strip()) <= 28 or "\n" in line or "\r" in line for line in lines)):
            raise ValueError("data-inspection.questionLines deve conter exatamente três linhas curtas.")
        for key, default, maximum in (("gantryLabel", "INSPECTION", 24), ("toolLabel", "TOOL", 16),
                                      ("modelLabel", "MODEL SLOT", 16), ("outsideLabel", "MODEL CHIP · OUTSIDE", 28)):
            value = config.get(key, default)
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum or "\n" in value or "\r" in value:
                raise ValueError(f"data-inspection.{key} deve ser uma linha curta de texto.")
        accent = config.get("accent", "#c8102e")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("data-inspection.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "data-route":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("data-route.config deve ser um objeto JSON.")
        try:
            start = float(config.get("start", 0.35))
            duration = float(config.get("duration", effect_duration - start))
            dock_duration = float(config.get("dockDuration", 0.48))
            internet_at = float(config.get("internetAt", 1.32))
            barrier_duration = float(config.get("barrierDuration", 0.5))
            packet_start = float(config.get("packetStart", 1.92))
            packet_duration = float(config.get("packetDuration", 0.9))
            belt_start = float(config.get("beltStart", 2.62))
            belt_duration = float(config.get("beltDuration", 1.25))
            belt_stagger = float(config.get("beltStagger", 0.2))
            server_name_duration = float(config.get("serverNameDuration", 0.72))
            echo_stamp_at = None if config.get("echoStampAt") is None else float(config.get("echoStampAt"))
            echo_stamp_duration = float(config.get("echoStampDuration", 0.24))
        except (TypeError, ValueError) as error:
            raise ValueError("data-route tempos devem ser numéricos.") from error
        values = (start, duration, dock_duration, internet_at, barrier_duration, packet_start,
                  packet_duration, belt_start, belt_duration, belt_stagger, server_name_duration, echo_stamp_duration)
        if echo_stamp_at is not None:
            values += (echo_stamp_at,)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("data-route contém tempos não finitos.")
        arrival = packet_start + packet_duration
        belt_end = belt_start + belt_duration + 2 * belt_stagger
        if (start < 0 or duration < 2.8 or start + duration > effect_duration + 1e-6
                or not 0.25 <= dock_duration <= 0.8
                or internet_at < start + dock_duration + 0.1
                or not 0.3 <= barrier_duration <= 0.8
                or packet_start < internet_at + barrier_duration
                or not 0.45 <= packet_duration <= 1.5
                or belt_start < arrival - 0.1
                or not 0.5 <= belt_duration <= 2
                or not 0 <= belt_stagger <= 0.45
                or arrival + server_name_duration > start + duration
                or belt_end > start + duration):
            raise ValueError("data-route exige dock, internet, barreira, folha, servidor e esteira nessa ordem e dentro do trecho.")
        if (echo_stamp_at is not None and
                (echo_stamp_at < start + dock_duration + 0.4
                 or not 0.16 <= echo_stamp_duration <= 0.5
                 or echo_stamp_at + echo_stamp_duration > start + duration - 0.45)):
            raise ValueError("data-route.echoStampAt deve ocorrer depois da entrada do computador e deixar tempo para leitura no trecho.")
        labels = config.get("labels", {})
        if not isinstance(labels, dict):
            raise ValueError("data-route.labels deve ser um objeto JSON.")
        for key, default, maximum in (("computer", "YOUR COMPUTER", 24), ("border", "BORDER", 16),
                                      ("dataCentre", "DATA CENTRE", 20), ("internet", "INTERNET", 16),
                                      ("sheet", "PROMPT + DATA", 24), ("exit", "EXIT", 12),
                                      ("serverName", "NODE-01", 20)):
            value = labels.get(key, default)
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum or "\n" in value or "\r" in value:
                raise ValueError(f"data-route.labels.{key} deve ser uma linha curta.")
        echo_stamp_label = labels.get("echoStamp", "NOT LOCAL")
        if not isinstance(echo_stamp_label, str) or not 1 <= len(echo_stamp_label.strip()) <= 20 or "\n" in echo_stamp_label or "\r" in echo_stamp_label:
            raise ValueError("data-route.labels.echoStamp deve ser uma linha curta.")
        accent = config.get("accent", "#c8102e")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("data-route.accent deve ser uma cor hexadecimal #RRGGBB.")
        return

    if effect_id == "crt-role-tint":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("crt-role-tint.config deve ser um objeto JSON.")
        try:
            start = float(config.get("start", 0.12))
            duration = float(config.get("duration", effect_duration - start))
            fade = float(config.get("crossfadeDuration", 0.28))
        except (TypeError, ValueError) as error:
            raise ValueError("crt-role-tint start/duration/crossfadeDuration devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, duration, fade)):
            raise ValueError("crt-role-tint tempos devem ser finitos.")
        if start < 0 or duration < 1.5 or start + duration > effect_duration + 1e-6:
            raise ValueError("crt-role-tint.start/duration devem caber no trecho e durar ao menos 1,5 s.")
        if not 0.08 <= fade <= 0.5:
            raise ValueError("crt-role-tint.crossfadeDuration deve ficar entre 0,08 s e 0,5 s.")
        intervals = config.get("actingIntervals")
        if not isinstance(intervals, list) or not 1 <= len(intervals) <= 4:
            raise ValueError("crt-role-tint.actingIntervals deve conter de 1 a 4 intervalos de atuação.")
        previous_end = None
        for index, interval in enumerate(intervals):
            if not isinstance(interval, dict):
                raise ValueError(f"crt-role-tint.actingIntervals[{index}] deve ser um objeto.")
            try:
                interval_start = float(interval["start"])
                interval_duration = float(interval["duration"])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"crt-role-tint.actingIntervals[{index}] requer start/duration numéricos.") from error
            if not all(math.isfinite(value) for value in (interval_start, interval_duration)):
                raise ValueError(f"crt-role-tint.actingIntervals[{index}] deve usar tempos finitos.")
            interval_end = interval_start + interval_duration
            if interval_start < start or interval_duration < 2 * fade + 0.18 or interval_end > start + duration + 1e-6:
                raise ValueError(f"crt-role-tint.actingIntervals[{index}] deve caber no efeito e sustentar o tom verde após as transições.")
            if previous_end is not None and interval_start < previous_end + fade + 0.12:
                raise ValueError("crt-role-tint.actingIntervals devem estar em ordem e separar os crossfades.")
            previous_end = interval_end
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        if width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70:
            raise ValueError("crt-role-tint requer perfil vertical de ao menos 720×1200 px.")
        return

    if effect_id == "crt-power-off-cta":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("crt-power-off-cta.config deve ser um objeto JSON.")
        try:
            start = float(config.get("start", 0.18))
            duration = float(config.get("duration", effect_duration - start))
            power_off_start = float(config["powerOffStart"])
            collapse_duration = float(config.get("collapseDuration", 0.3))
            line_hold = float(config.get("lineHold", 0.22))
            dot_hold = float(config.get("dotHold", 0.2))
            board_start = float(config["boardStart"])
            board_duration = float(config["boardDuration"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("crt-power-off-cta requer tempos numéricos para desligamento e placa.") from error
        if not all(math.isfinite(value) for value in (start, duration, power_off_start, collapse_duration, line_hold, dot_hold, board_start, board_duration)):
            raise ValueError("crt-power-off-cta tempos devem ser finitos.")
        if start < 0 or duration < 2.5 or start + duration > effect_duration + 1e-6:
            raise ValueError("crt-power-off-cta.start/duration devem caber no trecho e durar ao menos 2,5 s.")
        if power_off_start < start + 0.25 or power_off_start + collapse_duration + line_hold + dot_hold + 0.12 > board_start:
            raise ValueError("crt-power-off-cta desligamento, linha, ponto e placa devem ocorrer em ordem com respiro visual.")
        if not 0.2 <= collapse_duration <= 0.65 or not 0.08 <= line_hold <= 0.5 or not 0.08 <= dot_hold <= 0.4:
            raise ValueError("crt-power-off-cta durações de colapso/linha/ponto fora da faixa validada.")
        if board_duration < 1.8 or board_start + board_duration > start + duration + 1e-6:
            raise ValueError("crt-power-off-cta.boardStart/boardDuration devem caber no efeito e durar ao menos 1,8 s.")
        handle = config.get("handle")
        if not isinstance(handle, str) or not re.fullmatch(r"@[A-Z0-9][A-Z0-9._-]{0,9}", handle):
            raise ValueError("crt-power-off-cta.handle deve usar @ e até dez caracteres seguros em maiúsculas.")
        board = config.get("board")
        if not isinstance(board, dict):
            raise ValueError("crt-power-off-cta.board deve ser um objeto JSON.")
        for field, maximum in (("fromText", 12), ("toText", 12), ("header", 24)):
            value = board.get(field)
            if not isinstance(value, str) or not re.fullmatch(rf"[A-Z0-9 :./-]{{1,{maximum}}}", value):
                raise ValueError(f"crt-power-off-cta.board.{field} deve usar de 1 a {maximum} caracteres seguros em maiúsculas.")
        if board.get("status") not in ("waiting", "denied", "cleared"):
            raise ValueError("crt-power-off-cta.board.status aceita waiting, denied ou cleared.")
        try:
            flip_start = float(board.get("flipStart", 0.1))
            stagger = float(board.get("stagger", 0.04))
            flip_interval = float(board.get("flipInterval", 0.18))
        except (TypeError, ValueError) as error:
            raise ValueError("crt-power-off-cta cadência das lâminas deve ser numérica.") from error
        if not all(math.isfinite(value) for value in (flip_start, stagger, flip_interval)):
            raise ValueError("crt-power-off-cta cadência das lâminas deve ser finita.")
        if flip_start < 0 or not 0.015 <= stagger <= 0.12 or not 0.12 <= flip_interval <= 0.4:
            raise ValueError("crt-power-off-cta cadência das lâminas fora da faixa validada.")
        cell_count = max(len(board["fromText"]), len(board["toText"]))
        latest_final = board_start + flip_start + ((cell_count - 1) * stagger) + (2 * flip_interval) + 0.12
        if latest_final > board_start + board_duration - 0.35:
            raise ValueError("crt-power-off-cta sequência de lâminas não cabe na duração da placa.")
        accent = board.get("accent", "#ffb000")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("crt-power-off-cta.board.accent deve ser uma cor hexadecimal #RRGGBB.")
        width, height = int(profile["width"]), int(profile["height"])
        aspect = width / height if height else 0
        if width < 720 or height < 1200 or not 0.44 <= aspect <= 0.70:
            raise ValueError("crt-power-off-cta requer perfil vertical de ao menos 720×1200 px.")
        return

    if effect_id == "split-flap-board":
        config = effect.get("config")
        if not isinstance(config, dict):
            raise ValueError("split-flap-board.config deve ser um objeto JSON.")
        for field, maximum in (("fromText", 12), ("toText", 12), ("header", 24)):
            value = config.get(field)
            pattern = rf"[A-Z0-9 :./-]{{1,{maximum}}}"
            if not isinstance(value, str) or not re.fullmatch(pattern, value):
                raise ValueError(f"split-flap-board.{field} deve usar de 1 a {maximum} caracteres seguros em maiúsculas.")
        try:
            start = float(config.get("start", 0.35))
            duration = float(config.get("duration", effect_duration - start))
            flip_start = float(config.get("flipStart", 0.65))
            stagger = float(config.get("stagger", 0.045))
            flip_interval = float(config.get("flipInterval", 0.18))
        except (TypeError, ValueError) as error:
            raise ValueError("split-flap-board tempos devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (start, duration, flip_start, stagger, flip_interval)):
            raise ValueError("split-flap-board tempos devem ser finitos.")
        if start < 0 or duration < 1.8 or start + duration > effect_duration + 1e-6:
            raise ValueError("split-flap-board.start/duration devem caber no trecho e durar ao menos 1,8 s.")
        if flip_start < 0 or stagger < 0.015 or stagger > 0.12 or flip_interval < 0.12 or flip_interval > 0.4:
            raise ValueError("split-flap-board cadência fora dos limites validados.")
        count = max(len(config["fromText"]), len(config["toText"]))
        latest_final = flip_start + ((count - 1) * stagger) + (2 * flip_interval) + 0.12
        if latest_final > duration - 0.35:
            raise ValueError("split-flap-board sequência não cabe na janela do efeito.")
        if config.get("status") not in ("waiting", "denied", "cleared"):
            raise ValueError("split-flap-board.status aceita waiting, denied ou cleared.")
        accent = config.get("accent", "#ffb000")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("split-flap-board.accent deve ser uma cor hexadecimal #RRGGBB.")
        if int(profile["width"]) < 720 or int(profile["height"]) < 1200:
            raise ValueError("split-flap-board requer perfil de ao menos 720×1200 px.")
        return

    if effect_id == "point-tracking-overlay":
        probe = ffprobe(source)
        stream = next((item for item in probe.get("streams", []) if item.get("codec_type") == "video"), None)
        point = effect.get("sourcePoint", {})
        if not stream or not isinstance(point, dict):
            raise ValueError("point-tracking-overlay requer sourcePoint e vídeo válido.")
        try:
            x, y = float(point.get("x", -1)), float(point.get("y", -1))
            analysis_fps = float(effect.get("analysisFps", 15))
        except (TypeError, ValueError) as error:
            raise ValueError("sourcePoint e analysisFps devem ser numéricos.") from error
        if not math.isfinite(x) or not math.isfinite(y) or not (0 <= x < int(stream["width"]) and 0 <= y < int(stream["height"])):
            raise ValueError(f"sourcePoint precisa estar dentro do quadro de origem {stream['width']}x{stream['height']}.")
        if not math.isfinite(analysis_fps) or not 1 <= analysis_fps <= 30:
            raise ValueError("analysisFps deve ficar entre 1 e 30.")
        marker_label = effect.get("markerLabel", "PONTO RASTREADO")
        if not isinstance(marker_label, str) or not marker_label.strip() or len(marker_label) > 24:
            raise ValueError("markerLabel precisa ter de 1 a 24 caracteres.")
        return

    if effect_id == "hand-tracking-overlay":
        tracking = effect.get("tracking", {})
        if not isinstance(tracking, dict):
            raise ValueError("hand-tracking-overlay.tracking deve ser um objeto JSON.")
        try:
            analysis_fps = float(tracking.get("analysisFps", 15))
            max_hands = int(tracking.get("maxHands", 2))
        except (TypeError, ValueError) as error:
            raise ValueError("analysisFps e maxHands do tracking de mãos devem ser numéricos.") from error
        if not math.isfinite(analysis_fps) or not 1 <= analysis_fps <= 30:
            raise ValueError("hand-tracking-overlay.analysisFps deve ficar entre 1 e 30.")
        if max_hands not in (1, 2):
            raise ValueError("hand-tracking-overlay.maxHands aceita 1 ou 2.")
        sides = tracking.get("sides", ["Left", "Right"])
        if not isinstance(sides, list) or not sides or any(side not in ("Left", "Right") for side in sides) or len(set(sides)) != len(sides):
            raise ValueError("hand-tracking-overlay.sides aceita Left, Right ou ambos, sem repetição.")
        if len(sides) > max_hands:
            raise ValueError("A quantidade de sides não pode exceder maxHands.")
        try:
            min_score = float(tracking.get("minScore", 0.25))
            trail_seconds = float(tracking.get("trailSeconds", 0.55))
            anchor_offset = float(tracking.get("anchorOffset", 1.2))
            base_size = float(tracking.get("baseSize", 190))
        except (TypeError, ValueError) as error:
            raise ValueError("minScore, trailSeconds, anchorOffset e baseSize devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (min_score, trail_seconds, anchor_offset, base_size)):
            raise ValueError("Os parâmetros visuais do tracking de mãos precisam ser finitos.")
        if not 0 <= min_score <= 1 or not 0 <= trail_seconds <= 2 or not 0.4 <= anchor_offset <= 2 or not 40 <= base_size <= 800:
            raise ValueError("Os parâmetros visuais do tracking de mãos estão fora dos limites aceitos.")
        model_sha256 = tracking.get("modelSha256")
        if model_sha256 is not None and (not isinstance(model_sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", model_sha256)):
            raise ValueError("hand-tracking-overlay.modelSha256 deve conter 64 caracteres hexadecimais.")
        if effect_duration < 0.4:
            raise ValueError("hand-tracking-overlay requer ao menos 0,4 s de visibilidade.")
        return

    if effect_id == "plane-mapped-text":
        config = effect.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("plane-mapped-text.config deve ser um objeto JSON.")
        text = config.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 80 or any(ord(char) < 32 for char in text):
            raise ValueError("plane-mapped-text.text deve ter de 1 a 80 caracteres imprimíveis.")
        accent = config.get("accent", "#CAFF62")
        if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError("plane-mapped-text.accent deve ser uma cor hexadecimal #RRGGBB.")
        try:
            plane_width = float(config.get("planeWidth", 360))
            plane_height = float(config.get("planeHeight", 210))
        except (TypeError, ValueError, IndexError) as error:
            raise ValueError("plane-mapped-text exige dimensões locais numéricas.") from error
        if not math.isfinite(plane_width) or not math.isfinite(plane_height) or not 80 <= plane_width <= 1600 or not 60 <= plane_height <= 1200:
            raise ValueError("plane-mapped-text dimensões locais fora dos limites 80–1600 × 60–1200 px.")
        tracking = config.get("tracking")
        if tracking is not None and not isinstance(tracking, dict):
            raise ValueError("plane-mapped-text.tracking deve ser um objeto JSON.")
        is_tracked = tracking is not None
        if tracking is not None:
            quad = tracking.get("sourceQuad")
            try:
                analysis_fps = float(tracking.get("analysisFps", 15))
            except (TypeError, ValueError) as error:
                raise ValueError("tracking.analysisFps deve ser numérico.") from error
            if not math.isfinite(analysis_fps) or not 1 <= analysis_fps <= 30:
                raise ValueError("tracking.analysisFps deve ficar entre 1 e 30.")
            if not isinstance(quad, list) or len(quad) != 4 or any(not isinstance(point, (list, tuple)) or len(point) != 2 for point in quad):
                raise ValueError("tracking.sourceQuad deve conter quatro pontos [x,y] da fonte em ordem TL, TR, BR, BL.")
            probe = ffprobe(source)
            video_stream = next((item for item in probe.get("streams", []) if item.get("codec_type") == "video"), None)
            if video_stream is None:
                raise ValueError("plane-mapped-text com tracking requer um stream de vídeo.")
            point_width, point_height = int(video_stream["width"]), int(video_stream["height"])
        else:
            quad = config.get("quad")
            point_width, point_height = int(profile["width"]), int(profile["height"])
        try:
            points = [(float(point[0]), float(point[1])) for point in quad]
        except (TypeError, ValueError, IndexError) as error:
            raise ValueError("plane-mapped-text exige quatro pontos numéricos.") from error
        if not isinstance(quad, list) or len(quad) != 4 or any(not isinstance(point, (list, tuple)) or len(point) != 2 for point in quad):
            raise ValueError("plane-mapped-text.quad deve conter quatro pontos [x,y] em ordem TL, TR, BR, BL.")
        if any(not math.isfinite(x) or not math.isfinite(y) or x < 0 or y < 0
               or (x >= point_width if is_tracked else x > point_width)
               or (y >= point_height if is_tracked else y > point_height) for x, y in points):
            raise ValueError(f"Os quatro pontos do plano devem ficar dentro do quadro {point_width}x{point_height}.")
        crosses = []
        for index in range(4):
            a, b, c = points[index], points[(index + 1) % 4], points[(index + 2) % 4]
            crosses.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
        polygon_area = abs(sum(points[index][0] * points[(index + 1) % 4][1] - points[(index + 1) % 4][0] * points[index][1] for index in range(4))) / 2
        if polygon_area < 1000 or any(abs(value) < 1 for value in crosses) or not (all(value > 0 for value in crosses) or all(value < 0 for value in crosses)):
            raise ValueError("plane-mapped-text.quad deve formar um quadrilátero convexo e visível, sem auto-interseção.")
        if effect_duration < 0.4:
            raise ValueError("plane-mapped-text requer ao menos 0,4 s de visibilidade.")
        return

    if effect_id == "depth-map-look":
        look = effect.get("look", "fog-v2")
        sample_fps = float(effect.get("sampleFps", 2))
        if look not in ("fog-v2", "depth-sequence-v1"):
            raise ValueError("depth-map-look suporta fog-v2 ou a sequência integrada depth-sequence-v1.")
        if not math.isfinite(sample_fps) or not 1 <= sample_fps <= 10:
            raise ValueError("sampleFps do mapa deve ficar entre 1 e 10.")
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02:
            raise ValueError("depth-map-look processa o trecho inteiro e requer timelineStart=0/duration=sourceSegment.duration.")
        return

    if effect_id == "rgb-edge-look":
        config = effect.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("rgb-edge-look.config deve ser um objeto JSON.")
        color = config.get("color", "#B46CFF")
        try:
            glow = float(config.get("glow", 3))
            dim = float(config.get("dim", 0.12))
        except (TypeError, ValueError) as error:
            raise ValueError("rgb-edge-look.glow e dim devem ser numéricos.") from error
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ValueError("rgb-edge-look.color deve ser uma cor hexadecimal #RRGGBB.")
        if not math.isfinite(glow) or not 0 <= glow <= 20:
            raise ValueError("rgb-edge-look.glow deve ficar entre 0 e 20.")
        if not math.isfinite(dim) or not 0 <= dim <= 1:
            raise ValueError("rgb-edge-look.dim deve ficar entre 0 e 1.")
        if not isinstance(config.get("keepPerson", False), bool):
            raise ValueError("rgb-edge-look.keepPerson deve ser booleano.")
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02:
            raise ValueError("rgb-edge-look processa o trecho inteiro e requer timelineStart=0/duration=sourceSegment.duration.")
        return

    if effect_id == "threejs-physics-scene":
        if effect.get("sceneId") != "multibody-9-body":
            raise ValueError("threejs-physics-scene suporta somente a cena pré-cozida multibody-9-body neste incremento.")
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02 or abs(length - 4.5) > 0.02:
            raise ValueError("A cena física disponível tem bake de 4,5 s e ocupa o trecho inteiro.")
        panel = effect.get("panel", {})
        if not isinstance(panel, dict):
            raise ValueError("threejs-physics-scene.panel deve ser um objeto.")
        values = {key: float(panel.get(key, default)) for key, default in (("right", 46), ("bottom", 190), ("width", 468), ("height", 660))}
        if not all(math.isfinite(value) for value in values.values()) or values["width"] < 240 or values["height"] < 280 or values["right"] < 0 or values["bottom"] < 0:
            raise ValueError("Painel da cena 3D fora dos limites validados.")
        if values["right"] + values["width"] > int(profile["width"]) or values["bottom"] + values["height"] > int(profile["height"]):
            raise ValueError("Painel da cena 3D ultrapassa o perfil de vídeo.")
        return

    if effect_id == "threejs-product-occlusion":
        if effect.get("sceneId") != "modular-camera":
            raise ValueError("threejs-product-occlusion suporta somente a cena modular-camera neste incremento.")
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02 or abs(length - 4.5) > 0.02:
            raise ValueError("A cena de produto modular usa uma animação de 4,5 s no trecho inteiro.")
        if int(profile.get("width", 0)) != 1080 or int(profile.get("height", 0)) != 1920:
            raise ValueError("A cena de produto modular foi validada no perfil 1080×1920.")
        return

    if effect_id == "text-behind-subject":
        text = effect.get("text", "")
        if not isinstance(text, str) or not text.strip() or len(text) > 32 or any(ord(char) < 32 for char in text):
            raise ValueError("text-behind-subject.text deve conter de 1 a 32 caracteres imprimíveis.")
        return

    if effect_id == "subject-background-reveal":
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02:
            raise ValueError("subject-background-reveal cobre o trecho inteiro e requer timelineStart=0/duration=sourceSegment.duration.")
        return

    if effect_id == "audio-reactive-visualizer":
        if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02:
            raise ValueError("audio-reactive-visualizer cobre o trecho inteiro e requer timelineStart=0/duration=sourceSegment.duration.")
        if not any(stream.get("codec_type") == "audio" for stream in ffprobe(source).get("streams", [])):
            raise ValueError("audio-reactive-visualizer requer áudio local na mídia de origem.")
        energy_ref = effect.get("energyData")
        if not isinstance(energy_ref, dict) or not isinstance(energy_ref.get("file"), str):
            raise ValueError("audio-reactive-visualizer requer energyData.file no projeto.")
        energy_path = project_asset(project, energy_ref["file"], "análise de energia de áudio")
        if not energy_path.is_file() or energy_ref.get("sha256") != sha256(energy_path):
            raise ValueError("O arquivo/hash da análise de energia de áudio está ausente ou divergente.")
        energy = read_json(energy_path)
        source_hash = sha256(source)
        if energy.get("schemaVersion") != 1 or energy.get("algorithm") != "rfft-log-30band-v1":
            raise ValueError("O perfil de energia usa um esquema ou algoritmo não suportado.")
        if energy.get("sourceSha256") != source_hash:
            raise ValueError("A análise de energia foi criada para outra mídia de origem.")
        energy_clip = energy.get("sourceSegment", {})
        if not math.isclose(float(energy_clip.get("sourceStart", -1)), source_start, abs_tol=0.001) or not math.isclose(float(energy_clip.get("duration", -1)), length, abs_tol=0.001):
            raise ValueError("A análise de energia não corresponde ao trecho configurado no job.")
        analysis = energy.get("analysis", {})
        fps = int(profile["fps"])
        expected_frames = round(length * fps)
        frames = energy.get("frames")
        if analysis.get("frameRate") != fps or analysis.get("frameCount") != expected_frames or not isinstance(frames, list) or len(frames) != expected_frames or len(frames) > 3600:
            raise ValueError("A análise de energia deve corresponder ao FPS e ao número de quadros do job.")
        for index, frame in enumerate(frames):
            if not isinstance(frame, dict) or not isinstance(frame.get("bars"), list) or len(frame["bars"]) != 30:
                raise ValueError(f"Quadro {index} da análise de energia não contém 30 barras.")
            values = [frame.get("rms"), *frame["bars"]]
            if any(not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0 <= float(value) <= 1 for value in values):
                raise ValueError(f"Quadro {index} da análise de energia contém valores fora de 0–1.")
        cues = effect.get("ecgCues")
        if not isinstance(cues, list) or not 1 <= len(cues) <= 100:
            raise ValueError("audio-reactive-visualizer.ecgCues deve conter de 1 a 100 cues locais.")
        cue_source = effect.get("ecgCuesSource")
        if cue_source is not None:
            if not isinstance(cue_source, dict) or not isinstance(cue_source.get("file"), str):
                raise ValueError("ecgCuesSource deve apontar para um arquivo local de cues.")
            cue_path = project_asset(project, cue_source["file"], "cues ECG locais")
            if not cue_path.is_file() or cue_source.get("sha256") != sha256(cue_path):
                raise ValueError("O arquivo/hash dos cues ECG locais está ausente ou divergente.")
        previous_end = -1.0
        allowed_states = {"calm", "tension", "erratic", "flatline", "recovery"}
        for index, cue in enumerate(cues):
            if not isinstance(cue, dict) or cue.get("state") not in allowed_states:
                raise ValueError(f"Cue ECG {index} deve ser objeto com state calm, tension, erratic, flatline ou recovery.")
            try:
                cue_start, cue_end = float(cue.get("start", -1)), float(cue.get("end", -1))
            except (TypeError, ValueError) as error:
                raise ValueError(f"Cue ECG {index} deve ter tempos numéricos.") from error
            if not math.isfinite(cue_start) or not math.isfinite(cue_end) or cue_start < 0 or cue_end <= cue_start or cue_end > length + 1e-6 or cue_start < previous_end - 1e-6:
                raise ValueError(f"Intervalo inválido ou sobreposto no cue ECG {index}.")
            label_value = cue.get("label", cue["state"].upper())
            if not isinstance(label_value, str) or not label_value.strip() or len(label_value) > 40 or any(ord(char) < 32 for char in label_value):
                raise ValueError(f"Rótulo inválido no cue ECG {index}.")
            previous_end = cue_end
        color_on_states = effect.get("colorOnStates")
        if color_on_states is not None:
            if not isinstance(color_on_states, list) or not 1 <= len(color_on_states) <= len(allowed_states):
                raise ValueError("audio-reactive-visualizer.colorOnStates deve listar de 1 a 5 estados ECG válidos.")
            if any(not isinstance(state, str) or state not in allowed_states for state in color_on_states):
                raise ValueError("audio-reactive-visualizer.colorOnStates contém estado não permitido.")
            if len(set(color_on_states)) != len(color_on_states):
                raise ValueError("audio-reactive-visualizer.colorOnStates contém estado repetido.")
        panel = effect.get("panel", {})
        if not isinstance(panel, dict):
            raise ValueError("audio-reactive-visualizer.panel deve ser objeto.")
        values = {key: float(panel.get(key, default)) for key, default in (("right", 50), ("bottom", 100), ("width", 980), ("height", 320))}
        if not all(math.isfinite(value) for value in values.values()) or values["right"] < 0 or values["bottom"] < 0 or values["width"] < 420 or values["height"] < 220 or values["right"] + values["width"] > int(profile["width"]) or values["bottom"] + values["height"] > int(profile["height"]):
            raise ValueError("Painel audio-reactive-visualizer fora do perfil de saída.")
        return

    if effect_id == "kinetic-captions":
        sequence_window = next((
            window for window in job.get("sequenceWindows", [])
            if str(window.get("signatureId")) == str(effect.get("signatureId"))
        ), None)
        if sequence_window:
            window_start = float(sequence_window["start"])
            window_end = window_start + float(sequence_window["duration"])
            if start < window_start - 1e-6 or start + effect_duration > window_end + 1e-6:
                raise ValueError("kinetic-captions deve ficar dentro da janela de assinatura que possui o adaptador.")
            cue_limit = effect_duration
        else:
            if abs(start) > 1e-6 or abs(effect_duration - length) > 0.02:
                raise ValueError("kinetic-captions cobre o trecho inteiro e requer timelineStart=0/duration=sourceSegment.duration.")
            cue_limit = length
        cues = effect.get("cues")
        if not isinstance(cues, list) or not 1 <= len(cues) <= 500:
            raise ValueError("kinetic-captions.cues deve conter de 1 a 500 grupos temporizados.")
        last_cue_end = -1.0
        total_words = 0
        for cue_index, cue in enumerate(cues):
            if not isinstance(cue, dict):
                raise ValueError(f"Cue {cue_index} deve ser um objeto.")
            presentation = cue.get("presentation", "kinetic")
            if presentation not in ("kinetic", "outline", "panel"):
                raise ValueError(f"Cue {cue_index}: presentation aceita kinetic, outline ou panel.")
            try:
                cue_start, cue_end = float(cue.get("start", -1)), float(cue.get("end", -1))
            except (TypeError, ValueError) as error:
                raise ValueError(f"Cue {cue_index} deve ter tempos numéricos.") from error
            if not all(math.isfinite(value) for value in (cue_start, cue_end)) or cue_start < 0 or cue_end <= cue_start or cue_end > cue_limit + 1e-6:
                raise ValueError(f"Intervalo inválido no cue {cue_index}; deve caber em 0–{cue_limit:.3f}s.")
            if cue_start < last_cue_end - 1e-6:
                raise ValueError("Cues devem estar em ordem e não podem se sobrepor.")
            words = cue.get("words")
            if not isinstance(words, list) or not 1 <= len(words) <= 10:
                raise ValueError(f"Cue {cue_index} deve conter de 1 a 10 palavras temporizadas.")
            last_word_end = cue_start
            line_length = 0
            for word_index, word in enumerate(words):
                if not isinstance(word, dict):
                    raise ValueError(f"Palavra {word_index} do cue {cue_index} deve ser um objeto.")
                text = word.get("text")
                try:
                    word_start, word_end = float(word.get("start", -1)), float(word.get("end", -1))
                except (TypeError, ValueError) as error:
                    raise ValueError(f"Palavra {word_index} do cue {cue_index} deve ter tempos numéricos.") from error
                if not isinstance(text, str) or not text.strip() or len(text) > 40 or any(ord(char) < 32 for char in text):
                    raise ValueError(f"Texto inválido na palavra {word_index} do cue {cue_index}.")
                if not all(math.isfinite(value) for value in (word_start, word_end)) or word_start < cue_start - 1e-6 or word_end < word_start or word_end > cue_end + 1e-6 or word_start < last_word_end - 1e-6:
                    raise ValueError(f"Tempo inválido/fora de ordem na palavra {word_index} do cue {cue_index}.")
                last_word_end = word_end
                line_length += len(text) + (1 if word_index else 0)
            if line_length > 110:
                raise ValueError(f"Cue {cue_index} excede 110 caracteres e precisa ser dividido para leitura.")
            last_cue_end = cue_end
            total_words += len(words)
        if total_words > 5000:
            raise ValueError("O total de palavras temporizadas excede 5000.")
        try:
            font_size = float(effect.get("fontSize", 58))
            bottom = float(effect.get("bottom", 240))
            max_width = float(effect.get("maxWidth", min(950, int(profile["width"]) - 100)))
        except (TypeError, ValueError) as error:
            raise ValueError("fontSize, bottom e maxWidth devem ser numéricos.") from error
        if not all(math.isfinite(value) for value in (font_size, bottom, max_width)) or not 32 <= font_size <= 96 or not 100 <= bottom <= 800 or not 320 <= max_width <= int(profile["width"]) - 80:
            raise ValueError("Parâmetros de legibilidade/área segura das legendas fora dos limites validados.")
        active_color = effect.get("activeColor", "#caff62")
        if not isinstance(active_color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", active_color):
            raise ValueError("activeColor deve ser uma cor hexadecimal #RRGGBB.")
        skin = effect.get("skin", "kinetic")
        if skin not in ("kinetic", "radio-transmission"):
            raise ValueError("kinetic-captions.skin deve ser kinetic ou radio-transmission.")
        speaker = effect.get("speaker", "CONTROLE")
        if not isinstance(speaker, str) or not 1 <= len(speaker.strip()) <= 24 or any(ord(char) < 32 for char in speaker):
            raise ValueError("kinetic-captions.speaker deve conter de 1 a 24 caracteres imprimíveis.")
        try:
            caption_hold = float(effect.get("captionHold", 0.45))
        except (TypeError, ValueError) as error:
            raise ValueError("captionHold deve ser numérico.") from error
        if not math.isfinite(caption_hold) or not 0 <= caption_hold <= 1.5:
            raise ValueError("captionHold deve ficar entre 0 e 1,5 s.")
        return

    if effect_duration < 0.2:
        raise ValueError("Morph SVG requer ao menos 0,2 s.")
    for key in ("sourcePath", "targetPath"):
        path_data = effect.get(key)
        if not isinstance(path_data, str) or len(path_data) > 6000 or not path_data.strip() or not SVG_PATH_DATA.fullmatch(path_data):
            raise ValueError(f"svg-morph.{key} precisa conter path SVG válido, com até 6000 caracteres.")
        if not re.search(r"[Mm]", path_data):
            raise ValueError(f"svg-morph.{key} precisa começar com um comando move-to (M/m).")
    view_box = effect.get("viewBox", "0 0 320 280")
    if not isinstance(view_box, str):
        raise ValueError("svg-morph.viewBox deve ser uma string com quatro números.")
    try:
        view_values = [float(value) for value in re.split(r"[\s,]+", view_box.strip())]
    except ValueError as error:
        raise ValueError("svg-morph.viewBox precisa conter quatro números finitos.") from error
    if len(view_values) != 4 or not all(math.isfinite(value) for value in view_values) or view_values[2] <= 0 or view_values[3] <= 0:
        raise ValueError("svg-morph.viewBox precisa conter x, y e dimensões positivas.")
    ease = effect.get("ease", "power2.inOut")
    if ease not in SVG_MORPH_EASES:
        raise ValueError(f"Ease de svg-morph não permitido; opções: {', '.join(sorted(SVG_MORPH_EASES))}.")
    for key in ("sourceLabel", "targetLabel"):
        label = effect.get(key, "FORMA A" if key == "sourceLabel" else "FORMA B")
        if not isinstance(label, str) or not label.strip() or len(label) > 24:
            raise ValueError(f"svg-morph.{key} deve ter de 1 a 24 caracteres.")
    for key, default in (("fillColor", "#17232a"), ("strokeColor", "#caff62")):
        color = effect.get(key, default)
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise ValueError(f"svg-morph.{key} deve ser uma cor hexadecimal #RRGGBB.")
    stroke_width = float(effect.get("strokeWidth", 11))
    if not math.isfinite(stroke_width) or not 1 <= stroke_width <= 40:
        raise ValueError("svg-morph.strokeWidth deve ficar entre 1 e 40.")
    panel = effect.get("panel", {})
    if not isinstance(panel, dict):
        raise ValueError("svg-morph.panel deve ser um objeto.")
    panel_values = {
        "width": float(panel.get("width", 390)), "height": float(panel.get("height", 370)),
        "right": float(panel.get("right", 50)), "bottom": float(panel.get("bottom", 220)),
    }
    if not all(math.isfinite(value) for value in panel_values.values()):
        raise ValueError("As dimensões/posições do painel SVG precisam ser finitas.")
    if panel_values["width"] < 160 or panel_values["height"] < 150 or panel_values["right"] < 0 or panel_values["bottom"] < 0:
        raise ValueError("Painel SVG fora dos limites mínimos ou com posição negativa.")
    if panel_values["width"] + panel_values["right"] > int(profile["width"]) or panel_values["height"] + panel_values["bottom"] > int(profile["height"]):
        raise ValueError("O painel SVG ultrapassaria o perfil de vídeo.")


def number(value: float) -> str:
    return f"{float(value):.6f}".rstrip("0").rstrip(".") or "0"


def intervals_overlap(first_start: float, first_end: float, second_start: float, second_end: float,
                      tolerance: float = 1e-6) -> bool:
    """Treat sub-microsecond float noise at adjacent timeline edges as touching."""
    return first_start < second_end - tolerance and second_start < first_end - tolerance


def interval_fits_timeline(start: float, duration: float, timeline_duration: float,
                           tolerance: float = 1e-6) -> bool:
    """Allow a segment to end at the timeline boundary despite float rounding."""
    return start + duration <= timeline_duration + tolerance


def effect_data_key(effect: dict[str, Any], effect_index: int) -> str:
    """Return a stable per-occurrence key for preparation artifacts."""
    return str(effect.get("instanceId") or f"{effect['id']}--{effect_index + 1}")


def heditor_plane_matrix3d(plane_width: float, plane_height: float, quad: list[list[float]]) -> str:
    """Use Heditor's four-point plane mapping to create the CSS transform for a stage overlay."""
    reelkit = (ROOT / "vendor/heditor/skills/heditor/scripts/reelkit").resolve()
    if not reelkit.is_dir():
        raise FileNotFoundError(f"Heditor ReelKit vendorizado ausente: {reelkit}")
    added_path = str(reelkit) not in sys.path
    if added_path:
        sys.path.insert(0, str(reelkit))
    try:
        import depthkit as heditor_depthkit  # type: ignore[import-not-found]

        loaded_from = Path(heditor_depthkit.__file__).resolve()
        if loaded_from != reelkit / "depthkit.py":
            raise RuntimeError(f"depthkit importado de local inesperado: {loaded_from}")
        return str(heditor_depthkit.plane_matrix3d(plane_width, plane_height, quad))
    finally:
        if added_path:
            sys.path.remove(str(reelkit))


def effect_uses_subject_matte(effect: dict[str, Any]) -> bool:
    """Whether an effect needs the cached subject-alpha layer."""
    effect_id = effect.get("id")
    if effect_id in ("text-behind-subject", "subject-background-reveal", "threejs-product-occlusion"):
        return True
    if effect_id == "orbit-animation":
        config = effect.get("config")
        return isinstance(config, dict) and config.get("behindSubject") is True
    if effect_id == "css-3d-card":
        content = effect.get("content")
        return isinstance(content, dict) and content.get("behindSubject") is True
    return False


def namespace_effect_fragments(fragments: list[str], script: str, instance_id: str) -> tuple[list[str], str, dict[str, str]]:
    """Namespace generated DOM IDs and references for one isolated effect occurrence."""
    declared: set[str] = set()
    for fragment in fragments:
        declared.update(value for _, value in re.findall(r"\bid\s*=\s*([\"'])(.*?)\1", fragment, flags=re.IGNORECASE))
    mapping = {old: f"{old}--{instance_id}" for old in sorted(declared)}
    if not mapping:
        return fragments, script, mapping

    def replace_tokens(value: str) -> str:
        for old, new in mapping.items():
            value = re.sub(rf"(?<![A-Za-z0-9_-]){re.escape(old)}(?![A-Za-z0-9_-])", new, value)
        return value

    namespaced = [replace_tokens(fragment) for fragment in fragments]
    reverse_mapping = {new: old for old, new in mapping.items()}
    id_pattern = re.compile(r"\bid\s*=\s*([\"'])(.*?)\1", flags=re.IGNORECASE)

    def add_original_id_marker(match: re.Match[str]) -> str:
        quote, current_id = match.group(1), match.group(2)
        original_id = reverse_mapping.get(current_id)
        if original_id is None:
            return match.group(0)
        return f"id={quote}{current_id}{quote} data-cf-original-id={quote}{original_id}{quote}"

    namespaced = [id_pattern.sub(add_original_id_marker, fragment) for fragment in namespaced]
    namespaced_script = replace_tokens(script)
    marker = f'<!-- cineflux-effect-instance:{instance_id} -->'
    for index, fragment in enumerate(namespaced):
        if fragment:
            namespaced[index] = marker + fragment
            break
    return namespaced, namespaced_script, mapping


def split_css_selectors(selector_text: str) -> list[str]:
    """Split a CSS selector list without splitting commas inside functions."""
    selectors: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    escaped = False
    for index, char in enumerate(selector_text):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        elif char == "," and depth == 0:
            selectors.append(selector_text[start:index].strip())
            start = index + 1
    selectors.append(selector_text[start:].strip())
    return [selector for selector in selectors if selector]


def add_instance_css_rules(markup: str, id_mappings: list[dict[str, str]]) -> str:
    """Clone template ID rules for namespaced effect instances."""
    if not id_mappings:
        return markup
    style_match = re.search(r"(?is)(<style\b[^>]*>)(.*?)(</style>)", markup)
    if not style_match:
        raise ValueError("O template não contém uma folha de estilos para isolar as instâncias.")
    css = style_match.group(2)
    additions: list[str] = []
    rule_pattern = re.compile(r"([^{}]+)\{([^{}]*)\}")
    for rule in rule_pattern.finditer(css):
        selectors, declarations = rule.group(1), rule.group(2)
        if selectors.lstrip().startswith("@"):
            continue
        for mapping in id_mappings:
            for selector in split_css_selectors(selectors):
                clone = selector
                matched = False
                for old, new in mapping.items():
                    if re.search(rf"(?<![A-Za-z0-9_-])#{re.escape(old)}(?![A-Za-z0-9_-])", clone):
                        clone = re.sub(rf"(?<![A-Za-z0-9_-])#{re.escape(old)}(?![A-Za-z0-9_-])", f"#{new}", clone)
                        matched = True
                if matched:
                    additions.append(f"\n    {clone} {{{declarations}}}")
    if not additions:
        return markup
    updated_css = css + "\n    /* Isolated CSS rules for repeated effect instances. */" + "".join(additions) + "\n  "
    return markup[:style_match.start(2)] + updated_css + markup[style_match.end(2):]


def top_level_html_ids(fragment: str) -> list[str]:
    """Return IDs on top-level elements in a generated adapter fragment."""
    class RootElementsParser(HTMLParser):
        _void_elements = {
            "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
            "meta", "param", "source", "track", "wbr",
        }

        def __init__(self) -> None:
            super().__init__(convert_charrefs=False)
            self.depth = 0
            self.ids: list[str] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if self.depth == 0:
                item_id = next((value for name, value in attrs if name.lower() == "id"), None)
                if item_id:
                    self.ids.append(item_id)
            if tag.lower() not in self._void_elements:
                self.depth += 1

        def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if self.depth == 0:
                item_id = next((value for name, value in attrs if name.lower() == "id"), None)
                if item_id:
                    self.ids.append(item_id)

        def handle_endtag(self, tag: str) -> None:
            if tag.lower() not in self._void_elements and self.depth:
                self.depth -= 1

    parser = RootElementsParser()
    parser.feed(fragment)
    return parser.ids


def effect_visibility_timeline_calls(
    fragments: list[str],
    effect_start: float,
    effect_duration: float,
    *,
    timeline_duration: float | None = None,
    lead_in: float = 0.0,
    hold_after: float = 0.0,
) -> tuple[list[str], list[str], list[str]]:
    """Initialize, reveal, and hide adapter roots at each effect instance's edges."""
    root_ids = sorted({root_id for fragment in fragments for root_id in top_level_html_ids(fragment)})
    visible_start = max(0.0, effect_start - max(0.0, lead_in))
    visible_end = effect_start + effect_duration + max(0.0, hold_after)
    if timeline_duration is not None:
        visible_end = min(visible_end, max(0.0, timeline_duration))
    initialize = []
    show = []
    hide = []
    for root_id in root_ids:
        selector = inline_json(f"#{root_id}")
        initialize.append(f"gsap.set({selector}, {{ autoAlpha: 0 }});")
        show.append(f"timeline.set({selector}, {{ autoAlpha: 1 }}, {number(visible_start)});")
        hide.append(f"timeline.set({selector}, {{ autoAlpha: 0 }}, {number(visible_end)});")
    return initialize, show, hide


def create_composition(project: Path, version_dir: Path, job: dict[str, Any], mode: str,
                       tracking_data: dict[str, dict[str, Any]] | None = None,
                       hand_tracking_data: dict[str, dict[str, Any]] | None = None,
                       plane_tracking_data: dict[str, dict[str, Any]] | None = None,
                       depth_data: dict[str, Any] | None = None,
                       depth_photo_data: dict[str, Any] | None = None,
                       rgb_edge_data: dict[str, Any] | None = None,
                       physics_data: dict[str, Any] | None = None,
                       product_scene_data: dict[str, Any] | None = None,
                       matte_data: dict[str, dict[str, Any]] | None = None) -> Path:
    if mode not in ("preview", "final"):
        raise ValueError("mode deve ser preview ou final.")
    composition = version_dir / "composition"
    assets = composition / "assets"
    assets.mkdir(parents=True)
    source = timeline_source(project, job)
    shutil.copy2(source, assets / "source.mp4")
    effects = job["effects"]
    effect_ids = {item["id"] for item in effects}
    if "ai-reveal-split" in effect_ids:
        try:
            os.link(assets / "source.mp4", assets / "reveal-live.mp4")
        except OSError:
            shutil.copy2(assets / "source.mp4", assets / "reveal-live.mp4")
    if "crt-role-tint" in effect_ids:
        try:
            os.link(assets / "source.mp4", assets / "role-tint-live.mp4")
        except OSError:
            shutil.copy2(assets / "source.mp4", assets / "role-tint-live.mp4")
    video_source = "assets/source.mp4"
    video_media_start = job["sourceSegment"]["sourceStart"]
    if "depth-map-look" in effect_ids:
        if depth_data is None or not Path(depth_data["video"]).is_file():
            raise ValueError("O vídeo processado por profundidade não foi preparado antes de compor.")
        shutil.copy2(depth_data["video"], assets / "depth-look.mp4")
        video_source = "assets/depth-look.mp4"
        video_media_start = 0
    if "depth-photo-parallax" in effect_ids:
        if depth_photo_data is None or depth_photo_data.get("summary", {}).get("status") != "passed":
            raise ValueError("As camadas de profundidade da foto não foram aprovadas antes de compor.")
        for key, name in (("background", "depth-photo-background.jpg"),
                          ("foreground", "depth-photo-foreground.webp"),
                          ("depthMap", "depth-photo-map.png")):
            source_layer = Path(depth_photo_data[key])
            if not source_layer.is_file():
                raise FileNotFoundError(f"Camada de parallax ausente: {source_layer}")
            shutil.copy2(source_layer, assets / name)
    if "rgb-edge-look" in effect_ids:
        if rgb_edge_data is None or not Path(rgb_edge_data["video"]).is_file():
            raise ValueError("O vídeo de contorno RGB não foi preparado antes de compor.")
        shutil.copy2(rgb_edge_data["video"], assets / "rgb-edge-look.mp4")
        video_source = "assets/rgb-edge-look.mp4"
        video_media_start = 0
    for configured_effect in effects:
        configured_id = configured_effect["id"]
        if configured_id in ("proof-window-layout", "proof-fullscreen-layout"):
            proof_name = configured_effect["config"]["proofImage"]
            proof_path = (project / "assets" / proof_name).resolve()
            if not proof_path.is_file() or not proof_path.is_relative_to((project / "assets").resolve()):
                raise FileNotFoundError("A imagem de prova local não está disponível dentro dos assets do trabalho.")
            destination = assets / proof_name
            if not destination.exists():
                shutil.copy2(proof_path, destination)
        if configured_id == "ai-reveal-split":
            still_name = configured_effect["config"]["stillImage"]
            still_path = (project / "assets" / still_name).resolve()
            if not still_path.is_file() or not still_path.is_relative_to((project / "assets").resolve()):
                raise FileNotFoundError("O quadro de referência do split/wipe não está dentro dos assets do trabalho.")
            destination = assets / still_name
            if not destination.exists():
                shutil.copy2(still_path, destination)
    shutil.copy2(GSAP, assets / "gsap.min.js")
    shutil.copy2(RUNTIME, assets / "cineflux-effects.js")
    write_json(composition / "hyperframes.json", HYPERFRAMES_CONFIG)
    if not DESIGN_FILE.is_file():
        raise FileNotFoundError(f"Identidade visual do fluxo ausente: {DESIGN_FILE}")
    shutil.copy2(DESIGN_FILE, composition / "DESIGN.md")

    clip = job["sourceSegment"]
    profile = job["profile"]
    sequence_windows_by_id = {
        str(window["signatureId"]): window for window in job.get("sequenceWindows", [])
    }
    sequence_root_class_by_effect = {
        "video-inset-morph": "cf-video-inset-active",
        "proof-window-layout": "cf-proof-window-active",
        "crt-monitor-frame": "cf-crt-active",
        "crt-channel-switch": "cf-crt-active",
        "runway-clearance": "cf-crt-active cf-runway-active",
        "data-exit-declaration": "cf-data-exit-active",
        "data-inspection": "cf-data-inspection-active",
        "data-route": "cf-data-route-active",
    }
    sequence_root_classes_by_signature: dict[str, set[str]] = {
        signature_id: set() for signature_id in sequence_windows_by_id
    }
    effect_calls: list[str] = []
    effect_visibility_init_calls: list[str] = []
    effect_visibility_show_calls: list[str] = []
    effect_visibility_hide_calls: list[str] = []
    plugin_scripts: list[str] = []
    effect_markup_parts: list[str] = []
    track_markup_parts: list[str] = []
    three_markup_parts: list[str] = []
    three_importmaps: list[str] = []
    three_scene_scripts: list[str] = []
    matte_markup_parts: list[str] = []
    caption_markup_parts: list[str] = []
    cards_markup_parts: list[str] = []
    notifications_markup_parts: list[str] = []
    css3d_markup_parts: list[str] = []
    headline_markup_parts: list[str] = []
    orbit_markup_parts: list[str] = []
    timelapse_markup_parts: list[str] = []
    letter_title_markup_parts: list[str] = []
    title_zoom_markup_parts: list[str] = []
    video_stage_overlay_parts: list[str] = []
    generic_labels: list[dict[str, Any]] = []
    instance_css_mappings: list[dict[str, str]] = []
    effect_counts: dict[str, int] = {}
    for configured_effect in effects:
        effect_counts[configured_effect["id"]] = effect_counts.get(configured_effect["id"], 0) + 1
    seen_effect_dom_ids: set[str] = set()

    for effect_index, effect in enumerate(effects):
        effect_id = effect["id"]
        signature_id = str(effect.get("signatureId", ""))
        sequence_offset = (
            float(sequence_windows_by_id[signature_id]["start"])
            if signature_id in sequence_windows_by_id else 0.0
        )
        if signature_id in sequence_root_classes_by_signature:
            sequence_root_classes_by_signature[signature_id].update(
                sequence_root_class_by_effect.get(effect_id, "").split()
            )
        full_frame_glass = effect_id == "css-3d-card" and isinstance(effect.get("content"), dict) and effect["content"].get("mode") == "full-frame-glass-slab"
        include_label = mode == "preview" and bool(job.get("testLabelInPreview")) and (effect_id not in ("text-behind-subject", "subject-background-reveal", "kinetic-captions", "animated-cards", "phone-counters", "floating-notification", "css-3d-card", "newspaper-headline", "orbit-animation", "time-lapse-dawn", "letter-by-letter-title", "title-zoom", "video-inset-morph", "proof-window-layout", "proof-fullscreen-layout", "motion-path", "gsap-ease-pack", "gsap-physics-2d", "deterministic-scramble-text", "svg-motion", "gsap-text-plugin", "parallax-2p5d", "depth-photo-parallax", "ai-reveal-split", "kinetic-stamp", "whip-pan-burst", "reticle-zoom", "crt-monitor-frame", "crt-channel-switch", "runway-clearance", "data-exit-declaration", "data-inspection", "data-route", "crt-role-tint", "crt-power-off-cta", "split-flap-board", "plane-mapped-text") or full_frame_glass)
        effect_label = str(effect.get("label") or EFFECT_LABELS[effect_id])
        if include_label:
            generic_labels.append({
                "index": effect_index,
                "text": effect_label,
                "start": float(effect["timelineStart"]),
                "end": float(effect["timelineStart"]) + float(effect["duration"]),
            })
        label_element = ""
        label = html.escape(effect_label) if include_label else ""
        plugin_script = ""
        effect_markup = ""
        track_markup = ""
        three_markup = ""
        three_importmap = ""
        three_scene_script = ""
        matte_markup = ""
        caption_markup = ""
        cards_markup = ""
        notifications_markup = ""
        css3d_markup = ""
        headline_markup = ""
        orbit_markup = ""
        timelapse_markup = ""
        letter_title_markup = ""
        title_zoom_markup = ""
        video_stage_overlay = ""
        effect_call = ""
        if effect_id == "svg-morph":
            if not MORPH_SVG_PLUGIN.is_file():
                raise FileNotFoundError(f"MorphSVGPlugin local ausente; nenhuma instalação automática será feita: {MORPH_SVG_PLUGIN}")
            shutil.copy2(MORPH_SVG_PLUGIN, assets / "MorphSVGPlugin.min.js")
            plugin_script = '<script src="assets/MorphSVGPlugin.min.js"></script>'
            panel = effect.get("panel", {})
            panel_style = ";".join(f"{name}:{number(panel.get(name, default))}px" for name, default in (("right", 50), ("bottom", 220), ("width", 390), ("height", 370)))
            view_box = effect.get("viewBox", "0 0 320 280")
            view_values = [float(value) for value in re.split(r"[\s,]+", view_box.strip())]
            label_y = view_values[1] + view_values[3] * 0.97
            label_x = view_values[0] + view_values[2] * 0.5
            effect_markup = (
                f'<section id="morph-panel" style="{panel_style}" aria-label="Demonstração de morph SVG">'
                f'<svg viewBox="{html.escape(effect.get("viewBox", "0 0 320 280"), quote=True)}" role="img" aria-label="Forma vetorial transformada">'
                f'<path id="morph-shape" d="{html.escape(effect["sourcePath"], quote=True)}" '
                f'style="fill:{effect.get("fillColor", "#17232a")};stroke:{effect.get("strokeColor", "#caff62")};stroke-width:{number(effect.get("strokeWidth", 11))};stroke-linecap:round;stroke-linejoin:round" />'
                f'<path id="morph-target" d="{html.escape(effect["targetPath"], quote=True)}" />'
                f'<text id="morph-source-label" x="{number(label_x)}" y="{number(label_y)}">{html.escape(effect.get("sourceLabel", "FORMA A"))}</text>'
                f'<text id="morph-target-label" x="{number(label_x)}" y="{number(label_y)}">{html.escape(effect.get("targetLabel", "FORMA B"))}</text>'
                '</svg></section>'
            )
            effect_call = (
                "timeline.fromTo('#morph-panel', { autoAlpha: 0, y: 18 }, "
                "{ autoAlpha: 1, y: 0, duration: 0.28, ease: 'power3.out' }, "
                f"Math.max(0, {number(effect['timelineStart'])} - 0.1));\n"
                "CineFluxEffects.addMorphSvg(timeline, '#morph-shape', '#morph-target', "
                + json.dumps({"start": effect["timelineStart"], "duration": effect["duration"], "ease": effect.get("ease", "power2.inOut")}, ensure_ascii=False)
                + ");\n"
                f"timeline.to('#morph-source-label', {{ opacity: 0, duration: 0.08, ease: 'none' }}, {number(effect['timelineStart'])} + {number(effect['duration'])});\n"
                f"timeline.fromTo('#morph-target-label', {{ opacity: 0 }}, {{ opacity: 1, duration: 0.08, ease: 'none' }}, {number(effect['timelineStart'])} + {number(effect['duration'])});\n"
                f"timeline.to('#morph-panel', {{ autoAlpha: 0, y: -12, duration: 0.22, ease: 'power1.in' }}, {number(effect['timelineStart'])} + {number(effect['duration'])} + 0.70);"
            )
        elif effect_id == "point-tracking-overlay":
            effect_tracking_data = (tracking_data or {}).get(effect_data_key(effect, effect_index))
            if effect_tracking_data is None:
                raise ValueError("A trajetória do ponto não foi preparada antes de compor.")
            track_points = effect_tracking_data["compositionPoints"]
            track_asset = assets / f"tracking-points-{effect_data_key(effect, effect_index)}.json"
            write_json(track_asset, {"frames": track_points})
            marker_label = html.escape(str(effect.get("markerLabel", "PONTO RASTREADO")))
            marker_text = f'<span class="target-label">{marker_label}</span>' if include_label else ""
            track_markup = (
                '<div id="tracked-point" aria-label="Ponto acompanhado pelo tracking">'
                f'<span class="target-ring"></span>{marker_text}</div>'
            )
            track_cue = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "segmentStart": float(clip.get("timelineStart", 0)),
                "points": track_points,
            }
            effect_call = (
                "CineFluxEffects.addTrackedPoint(timeline, '#tracked-point', "
                + json.dumps(track_cue, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "hand-tracking-overlay":
            hand_track = (hand_tracking_data or {}).get(effect_data_key(effect, effect_index))
            if hand_track is None or not hand_track.get("frames"):
                raise ValueError("Os landmarks de mão não foram preparados antes de compor.")
            hand_frames = hand_track["frames"]
            width, height = int(profile["width"]), int(profile["height"])
            base_id = f"cf-hand-tracking-{effect_index + 1}"
            connections = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
                           (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
                           (15, 16), (13, 17), (17, 18), (18, 19), (19, 20))
            hand_groups: list[str] = []
            anchor_nodes: list[str] = []
            for side in effect.get("tracking", {}).get("sides", ["Left", "Right"]):
                side_key = side.lower()
                first_hand = next((hand for frame in hand_frames for hand in frame["hands"] if hand["side"] == side), None)
                if first_hand is None:
                    continue
                lines = "".join(f'<line class="cf-hand-bone" data-a="{a}" data-b="{b}" x1="0" y1="0" x2="0" y2="0" />' for a, b in connections)
                joints = "".join(f'<circle class="cf-hand-joint" data-point="{index}" cx="0" cy="0" r="7" />' for index in range(21))
                trails = "".join(f'<circle class="cf-hand-trail" data-trail="{index}" cx="0" cy="0" r="10" />' for index in range(8))
                group_id = f"{base_id}-{side_key}"
                anchor_id = f"{base_id}-anchor-{side_key}"
                hand_groups.append(f'<g id="{group_id}" class="cf-hand-track-group" data-side="{side}">{trails}{lines}{joints}</g>')
                anchor_nodes.append(
                    f'<div id="{anchor_id}" class="cf-hand-anchor" data-side="{side}">'
                    '<span class="cf-hand-anchor-orbit"></span>'
                    '<strong>OBJETO RASTREADO</strong></div>'
                )
            hand_cue = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "segmentStart": float(clip.get("timelineStart", 0)),
                "frames": hand_frames,
                "trailSeconds": float(effect.get("tracking", {}).get("trailSeconds", 0.55)),
                "trailCount": 8,
                "anchorOffset": float(effect.get("tracking", {}).get("anchorOffset", 1.2)),
                "baseSize": float(effect.get("tracking", {}).get("baseSize", 190)),
            }
            video_stage_overlay = (
                f'<div id="{base_id}" class="cf-hand-tracking-host" aria-label="Landmarks Heditor de rastreamento de mãos">'
                f'<svg class="cf-hand-tracking-svg" viewBox="0 0 {width} {height}" role="img" aria-label="Esqueleto e trilha das mãos">'
                f'{"".join(hand_groups)}</svg>{"".join(anchor_nodes)}</div>'
            )
            effect_call = (
                f"CineFluxEffects.addHandTracking(timeline, '#{base_id}', "
                + json.dumps(hand_cue, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "plane-mapped-text":
            config = effect["config"]
            plane_width = float(config.get("planeWidth", 360))
            plane_height = float(config.get("planeHeight", 210))
            plane_track = (plane_tracking_data or {}).get(effect_data_key(effect, effect_index))
            if config.get("tracking") is not None:
                if plane_track is None or not plane_track.get("keyframes"):
                    raise ValueError("A trajetória dinâmica do plano não foi preparada antes de compor.")
                keyframes = plane_track["keyframes"]
                matrix = str(keyframes[0]["transform"])
            else:
                quad = [[float(point[0]), float(point[1])] for point in config["quad"]]
                keyframes = []
                matrix = heditor_plane_matrix3d(plane_width, plane_height, quad)
            matrix_values = matrix.removeprefix("matrix3d(").removesuffix(")")
            if keyframes:
                transform_style = f"transform:matrix3d(var(--cf-plane-matrix));--cf-plane-matrix:{matrix_values};"
            else:
                transform_style = f"transform:matrix3d({matrix_values});"
            plane_id = f"cf-plane-mapped-text-{effect_index + 1}"
            video_stage_overlay = (
                '<div class="cf-plane-map-host" data-layout-ignore aria-hidden="true">'
                f'<section id="{plane_id}" class="cf-plane-map-panel" '
                f'style="width:{number(plane_width)}px;height:{number(plane_height)}px;'
                f'{transform_style}'
                f'--cf-plane-map-accent:{config.get("accent", "#CAFF62")}" '
                'aria-label="Texto mapeado em plano por homografia">'
                '<div class="cf-plane-map-kicker">HEDITOR · HOMOGRAFIA</div>'
                f'<div class="cf-plane-map-text">{html.escape(config["text"])}</div>'
                '</section></div>'
            )
            plane_cue = {"start": effect["timelineStart"], "duration": effect["duration"]}
            if keyframes:
                plane_cue["keyframes"] = [{"time": frame["time"], "transform": frame["transform"], "held": frame["held"]} for frame in keyframes]
            effect_call = (
                f"CineFluxEffects.addPlaneMappedText(timeline, '#{plane_id}', "
                + json.dumps(plane_cue, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "depth-map-look":
            if depth_data is None:
                raise ValueError("Os artefatos de mapa/look não foram preparados para esta composição.")
            if effect.get("look", "fog-v2") == "depth-sequence-v1":
                depth_point_count = int((depth_data.get("summary") or {}).get("pointsPerFrame") or 0)
                if depth_point_count < 1:
                    raise ValueError("A sequência de profundidade não contém a contagem real de pontos por quadro.")
                depth_point_label = f"{depth_point_count:,}".replace(",", ".")
                effect_markup = (
                    '<section id="cf-depth-stage-cues" aria-label="Etapas da prova de profundidade" '
                    'data-layout-ignore="efeito identificador deliberado sobre o vídeo">'
                    '<div id="cf-depth-stage-fog" class="cf-depth-stage-cue">D05 · FOG DE PROFUNDIDADE</div>'
                    '<div id="cf-depth-stage-contours" class="cf-depth-stage-cue">D06 · CONTORNO DE PROFUNDIDADE</div>'
                    f'<div id="cf-depth-stage-cloud" class="cf-depth-stage-cue">D06 · NUVEM · {depth_point_label} PONTOS/QUADRO</div>'
                    '<div id="cf-depth-stage-reconstruction" class="cf-depth-stage-cue">D14 · GRADE → CONTORNOS → CENÁRIO</div>'
                    '</section>'
                )
                effect_call = (
                    "timeline.fromTo('#cf-depth-stage-fog', { autoAlpha: 0, y: 10 }, { autoAlpha: 1, y: 0, duration: 0.12 }, 0);\n"
                    "timeline.to('#cf-depth-stage-fog', { autoAlpha: 0, y: -8, duration: 0.10 }, 0.82);\n"
                    "timeline.fromTo('#cf-depth-stage-contours', { autoAlpha: 0, y: 10 }, { autoAlpha: 1, y: 0, duration: 0.12 }, 0.9);\n"
                    "timeline.to('#cf-depth-stage-contours', { autoAlpha: 0, y: -8, duration: 0.10 }, 1.72);\n"
                    "timeline.fromTo('#cf-depth-stage-cloud', { autoAlpha: 0, y: 10 }, { autoAlpha: 1, y: 0, duration: 0.12 }, 1.8);\n"
                    "timeline.to('#cf-depth-stage-cloud', { autoAlpha: 0, y: -8, duration: 0.10 }, 2.62);\n"
                    "timeline.fromTo('#cf-depth-stage-reconstruction', { autoAlpha: 0, y: 10 }, { autoAlpha: 1, y: 0, duration: 0.12 }, 2.7);\n"
                    "timeline.to('#cf-depth-stage-reconstruction', { autoAlpha: 0, y: -8, duration: 0.10 }, 4.38);"
                )
            else:
                effect_call = "// O vídeo do look foi pré-processado; a narração segue no track original."
        elif effect_id == "rgb-edge-look":
            if rgb_edge_data is None:
                raise ValueError("O processamento do contorno RGB não foi preparado antes de compor.")
            effect_call = "// O vídeo de contorno RGB foi pré-processado; a narração segue no track original."
        elif effect_id == "threejs-physics-scene":
            if physics_data is None:
                raise ValueError("O bake da cena Three.js/Rapier não foi preparado antes de compor.")
            scene_assets = physics_data["assets"]
            for asset_name in ("physics-multibody.js", "physics_player.js", "three.module.min.js", "three.core.min.js", "three-LICENSE.txt"):
                source_asset = Path(scene_assets) / asset_name
                if not source_asset.is_file():
                    raise FileNotFoundError(f"Asset da cena Three.js ausente: {source_asset}")
                shutil.copy2(source_asset, assets / asset_name)
            shutil.copy2(ROOT / "effects/physics-scene-runtime.js", assets / "cineflux-physics-scene.js")
            three_importmap = '<script type="importmap">{"imports":{"three":"./assets/three.module.min.js"}}</script>'
            three_scene_script = '<script type="module" src="assets/cineflux-physics-scene.js"></script>'
            panel = effect.get("panel", {})
            panel_style = ";".join(f"{name}:{number(panel.get(name, default))}px" for name, default in (("right", 46), ("bottom", 190), ("width", 468), ("height", 660)))
            preview_caption = '<div id="three-scene-caption">RAPIER · 9 CORPOS · COLISÕES · IMPULSO</div>' if include_label else ""
            three_markup = f'<section id="three-scene-panel" style="{panel_style}" aria-label="Cena 3D de corpos rígidos"><canvas id="three-scene"></canvas></section>{preview_caption}'
            effect_call = (
                "timeline.fromTo('#three-scene-panel', { y: 24, autoAlpha: 0 }, "
                "{ y: 0, autoAlpha: 1, duration: 0.32, ease: 'power2.out' }, 0.22);"
            )
            if include_label:
                effect_call += "\ntimeline.fromTo('#three-scene-caption', { y: 12, opacity: 0 }, { y: 0, opacity: 1, duration: 0.24, ease: 'power2.out' }, 0.45);"
        elif effect_id == "threejs-product-occlusion":
            if product_scene_data is None:
                raise ValueError("O runtime Three.js do produto não foi preparado antes de compor.")
            effect_matte_data = (matte_data or {}).get(effect_data_key(effect, effect_index))
            if effect_matte_data is None or not Path(effect_matte_data["alpha"]).is_file():
                raise ValueError("O matte sincronizado do sujeito não foi preparado antes da cena de produto.")
            scene_assets = product_scene_data["assets"]
            for asset_name in ("three.module.min.js", "three.core.min.js", "three-LICENSE.txt", "runtime-manifest.json"):
                source_asset = Path(scene_assets) / asset_name
                if not source_asset.is_file():
                    raise FileNotFoundError(f"Asset Three.js da cena de produto ausente: {source_asset}")
                shutil.copy2(source_asset, assets / asset_name)
            shutil.copy2(ROOT / "effects/threejs-product-scene-runtime.js", assets / "cineflux-product-scene.js")
            three_importmap = '<script type="importmap">{"imports":{"three":"./assets/three.module.min.js"}}</script>'
            three_scene_script = '<script type="module" src="assets/cineflux-product-scene.js"></script>'
            width, height = int(profile["width"]), int(profile["height"])
            three_markup = (
                f'<canvas id="cf-product-webgl" width="{width}" height="{height}" '
                'data-layout-allow-overflow="Intentional full-frame Three.js scene canvas" '
                'data-layout-allow-occlusion="Three.js product changes z-order against subject matte" '
                'aria-label="Cena Three.js de câmera modular"></canvas>'
            )
            matte_asset_name = f"subject-matte-{effect_data_key(effect, effect_index)}.webm"
            shutil.copy2(effect_matte_data["alpha"], assets / matte_asset_name)
            matte_markup = (
                f'<video id="subject-matte-product" src="assets/{matte_asset_name}" data-start="0" '
                f'data-duration="{number(clip["duration"])}" data-media-start="0" data-track-index="1" '
                'data-layout-allow-occlusion="subject cutout between behind/front Three.js passes" '
                'style="position:absolute;z-index:4;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none" '
                'muted playsinline preload="auto"></video>'
            )
        elif effect_id == "text-behind-subject":
            effect_matte_data = (matte_data or {}).get(effect_data_key(effect, effect_index))
            if effect_matte_data is None or not Path(effect_matte_data["alpha"]).is_file():
                raise ValueError("O recorte alfa do sujeito não foi preparado antes de compor.")
            matte_asset_name = f"subject-matte-{effect_data_key(effect, effect_index)}.webm"
            shutil.copy2(effect_matte_data["alpha"], assets / matte_asset_name)
            title_words = str(effect["text"]).split()
            if len(title_words) >= 3:
                title_markup = (
                    '<span style="display:flex;justify-content:space-between;gap:24px">'
                    f'<span data-layout-allow-occlusion>{html.escape(title_words[0])}</span>'
                    f'<span data-layout-allow-occlusion>{html.escape(title_words[1])}</span></span>'
                    f'<span data-layout-allow-occlusion style="display:block;width:100%;margin-top:16px;color:#caff62;text-align:center">'
                    f'{html.escape(" ".join(title_words[2:]))}</span>'
                )
            else:
                title_markup = html.escape(str(effect["text"]))
            matte_markup = (
                f'<h1 id="matte-title" data-layout-allow-occlusion style="position:absolute;z-index:2;left:5%;right:5%;top:30%;margin:0;'
                f'color:#f5f3ec;font:900 118px/0.91 Inter,Arial,sans-serif;'
                f'letter-spacing:-.05em;text-shadow:0 4px 18px #080d12">'
                f'{title_markup}</h1>'
                f'<video id="subject-matte" src="assets/{matte_asset_name}" data-start="0" '
                f'data-duration="{number(clip["duration"])}" data-media-start="0" data-track-index="1" '
                f'style="position:absolute;z-index:4;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none" '
                'muted playsinline preload="auto"></video>'
            )
            effect_start = float(effect["timelineStart"])
            effect_duration = float(effect["duration"])
            intro_duration = min(0.42, effect_duration * 0.25)
            drift_duration = min(0.95, effect_duration * 0.35)
            fade_duration = min(0.18, effect_duration * 0.15)
            effect_call = (
                "timeline.fromTo('#matte-title', { x: -34, autoAlpha: 0 }, "
                f"{{ x: 0, autoAlpha: 1, duration: {number(intro_duration)}, ease: 'expo.out' }}, {number(effect_start)});\n"
                "timeline.to('#matte-title', { x: 24, "
                f"duration: {number(drift_duration)}, ease: 'sine.inOut' }}, {number(effect_start + effect_duration * 0.28)});\n"
                "timeline.to('#matte-title', { autoAlpha: 0, "
                f"duration: {number(fade_duration)}, ease: 'none' }}, {number(effect_start + effect_duration - fade_duration)});"
            )
        elif effect_id == "subject-background-reveal":
            effect_matte_data = (matte_data or {}).get(effect_data_key(effect, effect_index))
            if effect_matte_data is None or not Path(effect_matte_data["alpha"]).is_file():
                raise ValueError("O recorte alfa do sujeito não foi preparado antes da revelação do fundo.")
            matte_asset_name = f"subject-matte-{effect_data_key(effect, effect_index)}.webm"
            shutil.copy2(effect_matte_data["alpha"], assets / matte_asset_name)
            preview_tag = (
                f'<div id="cf-background-reveal-test" data-layout-allow-overlap="effect identification overlay">'
                f'{html.escape(effect_label)}</div>'
                if mode == "preview" and bool(job.get("testLabelInPreview")) else ""
            )
            effect_markup = (
                '<div id="cf-background-reveal-checker" data-layout-allow-overlap="intentional matte reveal over source video" aria-hidden="true"></div>'
                '<div id="cf-background-reveal-frame" data-layout-allow-overlap="intentional selection interface over subject" aria-hidden="true">'
                '<span class="cf-background-reveal-handle cf-br-handle-tl"></span>'
                '<span class="cf-background-reveal-handle cf-br-handle-tr"></span>'
                '<span class="cf-background-reveal-handle cf-br-handle-bl"></span>'
                '<span class="cf-background-reveal-handle cf-br-handle-br"></span>'
                '<span id="cf-background-reveal-raw" class="cf-background-reveal-state">RAW · RECORTE</span>'
                '<span id="cf-background-reveal-edited" class="cf-background-reveal-state">AMBIENTE REVELADO</span>'
                '</div>'
                + preview_tag
            )
            matte_markup = (
                f'<video id="subject-matte-{effect_data_key(effect, effect_index)}" '
                f'src="assets/{matte_asset_name}" data-start="0" '
                f'data-duration="{number(clip["duration"])}" data-media-start="0" data-track-index="1" '
                'data-layout-allow-occlusion="subject cutout over source/checkerboard" '
                'style="position:absolute;z-index:4;inset:0;width:100%;height:100%;'
                'object-fit:cover;pointer-events:none" muted playsinline preload="auto"></video>'
            )
            effect_start = float(effect["timelineStart"])
            effect_duration = float(effect["duration"])
            reveal_start = effect_start + min(0.62, effect_duration * 0.15)
            reveal_duration = min(1.08, effect_duration * 0.3)
            state_change = reveal_start + reveal_duration + 0.08
            effect_call = (
                "timeline.fromTo('#cf-background-reveal-frame', { autoAlpha: 0, scale: 1.02 }, "
                f"{{ autoAlpha: 1, scale: 1, duration: 0.18, ease: 'power2.out' }}, {number(effect_start)});\n"
                "timeline.fromTo('#cf-background-reveal-raw', { autoAlpha: 0, y: -8 }, "
                f"{{ autoAlpha: 1, y: 0, duration: 0.18, ease: 'power2.out' }}, {number(effect_start + 0.12)});\n"
                "timeline.fromTo('#cf-background-reveal-checker', { clipPath: 'inset(0 0% 0 0%)' }, "
                f"{{ clipPath: 'inset(0 0% 0 100%)', duration: {number(reveal_duration)}, ease: 'power2.inOut' }}, {number(reveal_start)});\n"
                "timeline.to('#cf-background-reveal-raw', { autoAlpha: 0, y: -8, duration: 0.16, ease: 'power2.in' }, "
                f"{number(state_change)});\n"
                "timeline.fromTo('#cf-background-reveal-edited', { autoAlpha: 0, y: 8 }, "
                f"{{ autoAlpha: 1, y: 0, duration: 0.2, ease: 'power2.out' }}, {number(state_change)});\n"
                "timeline.to('#cf-background-reveal-frame', { autoAlpha: 0, duration: 0.22, ease: 'power1.out' }, "
                f"{number(state_change + 0.3)});"
            )
        elif effect_id == "audio-reactive-visualizer":
            energy_path = project_asset(project, effect["energyData"]["file"], "análise de energia de áudio")
            energy_profile = read_json(energy_path)
            panel = effect.get("panel", {})
            visualizer_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "frameRate": int(energy_profile["analysis"]["frameRate"]),
                "frames": energy_profile["frames"],
                "ecgCues": effect["ecgCues"],
                "colorOnStates": effect.get("colorOnStates"),
                "right": float(panel.get("right", 50)),
                "bottom": float(panel.get("bottom", 100)),
                "width": float(panel.get("width", 980)),
                "height": float(panel.get("height", 320)),
            }
            stage_id = f"cf-audio-reactive-stage-{effect_index}"
            effect_markup = f'<section id="{stage_id}" aria-label="Barras de energia da voz e ECG visual ilustrativo"></section>'
            effect_call = (
                f"CineFluxEffects.addAudioReactiveVisualizer(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(visualizer_options)
                + ");"
            )
        elif effect_id == "kinetic-captions":
            caption_markup = '<div id="kinetic-captions" aria-label="Legendas cinéticas temporizadas"></div>'
            caption_cues = copy.deepcopy(effect["cues"])
            if sequence_offset:
                for cue in caption_cues:
                    for time_key in ("start", "end", "spokenEnd"):
                        if isinstance(cue.get(time_key), (int, float)):
                            cue[time_key] = float(cue[time_key]) + sequence_offset
                    for word in cue.get("words", []):
                        for time_key in ("start", "end"):
                            if isinstance(word.get(time_key), (int, float)):
                                word[time_key] = float(word[time_key]) + sequence_offset
            caption_options = {
                "skin": effect.get("skin", "kinetic"),
                "speaker": effect.get("speaker", "CONTROLE"),
                "bottom": float(effect.get("bottom", 240)),
                "fontSize": float(effect.get("fontSize", 58)),
                "maxWidth": float(effect.get("maxWidth", min(950, int(profile["width"]) - 100))),
                "activeColor": effect.get("activeColor", "#ffb000" if effect.get("skin") == "radio-transmission" else "#caff62"),
                "activeTextColor": effect.get("activeColor", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addKineticCaptions(timeline, document.getElementById('kinetic-captions'), "
                + json.dumps(caption_cues, ensure_ascii=False, separators=(",", ":"))
                + ", "
                + json.dumps(caption_options, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "phone-counters":
            effect_markup = '<section id="cf-phone-counters-stage" aria-label="Celular com contadores animados"></section>'
            phone_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "right": float(effect.get("right", 42)),
                "bottom": float(effect.get("bottom", 410)),
                "accent": effect.get("accent", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addPhoneCounters(timeline, document.getElementById('cf-phone-counters-stage'), "
                + json.dumps(effect["stats"], ensure_ascii=False, separators=(",", ":"))
                + ", "
                + json.dumps(phone_options, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "animated-cards":
            cards_markup = '<section id="animated-cards" aria-label="Cartões animados"></section>'
            card_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "bottom": float(effect.get("bottom", 350)),
                "stagger": float(effect.get("stagger", 0.2)),
                "accent": effect.get("accent", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addAnimatedCards(timeline, document.getElementById('animated-cards'), "
                + json.dumps(effect["cards"], ensure_ascii=False, separators=(",", ":"))
                + ", "
                + json.dumps(card_options, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "floating-notification":
            notifications_markup = '<section id="floating-notifications" aria-label="Notificações editoriais"></section>'
            notification_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "bottom": float(effect.get("bottom", 350)),
                "corner": effect.get("corner", "right"),
                "accent": effect.get("accent", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addFloatingNotifications(timeline, document.getElementById('floating-notifications'), "
                + json.dumps(effect["items"], ensure_ascii=False, separators=(",", ":"))
                + ", "
                + json.dumps(notification_options, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "css-3d-card":
            full_frame_glass = effect["content"].get("mode") == "full-frame-glass-slab"
            if full_frame_glass:
                css3d_markup = '<div id="cf-full-frame-glass-grid" aria-hidden="true"></div>'
                glass_options = {
                    "start": float(effect["timelineStart"]),
                    "duration": float(effect["duration"]),
                    "perspective": float(effect["content"].get("perspective", 1600)),
                    "rotationX": float(effect["content"].get("rotationX", 16)),
                    "rotationY": float(effect["content"].get("rotationY", -24)),
                    "rotationZ": float(effect["content"].get("rotationZ", -2)),
                    "scale": float(effect["content"].get("scale", 0.76)),
                }
                effect_call = (
                    "CineFluxEffects.addFullFrameGlassSlab(timeline, document.getElementById('video-stage'), "
                    "document.getElementById('cf-full-frame-glass-grid'), "
                    + json.dumps(glass_options, ensure_ascii=False, separators=(",", ":"))
                    + ");"
                )
            else:
                behind_subject = effect["content"].get("behindSubject", False) is True
                css3d_z_index = 3 if behind_subject else 5
                css3d_markup = (
                    f'<section id="css3d-card-stage" style="z-index:{css3d_z_index}" '
                    'aria-label="Cartão com perspectiva CSS 3D"></section>'
                )
                if behind_subject:
                    effect_matte_data = (matte_data or {}).get(effect_data_key(effect, effect_index))
                    if effect_matte_data is None or not Path(effect_matte_data["alpha"]).is_file():
                        raise ValueError("O recorte alfa do sujeito não foi preparado para o cartão CSS 3D.")
                    matte_asset_name = f"subject-matte-{effect_data_key(effect, effect_index)}.webm"
                    shutil.copy2(effect_matte_data["alpha"], assets / matte_asset_name)
                    matte_markup = (
                        f'<video id="subject-matte-{effect_data_key(effect, effect_index)}" '
                        f'src="assets/{matte_asset_name}" data-start="0" '
                        f'data-duration="{number(clip["duration"])}" data-media-start="0" data-track-index="1" '
                        'style="position:absolute;z-index:4;inset:0;width:100%;height:100%;'
                        'object-fit:cover;pointer-events:none" muted playsinline preload="auto"></video>'
                    )
                css3d_options = {
                    "start": float(effect["timelineStart"]),
                    "duration": float(effect["duration"]),
                    "bottom": float(effect.get("bottom", 500)),
                    "perspective": float(effect.get("perspective", 900)),
                    "rotationX": float(effect.get("rotationX", 22)),
                    "rotationY": float(effect.get("rotationY", 58)),
                    "depth": float(effect.get("depth", 44)),
                    "behindSubject": behind_subject,
                    "anchorX": float(effect["content"].get("anchorX", 50)),
                    "anchorY": float(effect["content"].get("anchorY", 50)),
                    "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
                }
                effect_call = (
                    "CineFluxEffects.addCss3dCard(timeline, document.getElementById('css3d-card-stage'), "
                    + inline_json(effect["content"])
                    + ", "
                    + json.dumps(css3d_options, ensure_ascii=False, separators=(",", ":"))
                    + ");"
                )
        elif effect_id == "newspaper-headline":
            headline_markup = '<section id="editorial-headline-stage" aria-label="Manchete editorial"></section>'
            headline_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "bottom": float(effect.get("bottom", 250)),
                "accent": effect.get("accent", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addEditorialHeadline(timeline, document.getElementById('editorial-headline-stage'), "
                + inline_json(effect["content"])
                + ", "
                + json.dumps(headline_options, ensure_ascii=False, separators=(",", ":"))
                + ");"
            )
        elif effect_id == "orbit-animation":
            behind_subject = bool(effect["config"].get("behindSubject", False))
            virtual_stage = effect["config"].get("virtualStage", False) is True
            orbit_z_index = 3 if behind_subject else 5
            if virtual_stage:
                virtual_stage_label = (
                    '<div id="cf-virtual-stage-test" data-layout-allow-overlap="D09 test identification">D09 · PALCO VIRTUAL</div>'
                    if mode == "preview" and bool(job.get("testLabelInPreview")) else ""
                )
                effect_markup = (
                    '<section id="cf-virtual-stage" data-layout-allow-overlap="intentional virtual background over source video" '
                    'aria-label="Palco virtual com planos e grade CSS">'
                    '<div class="cf-virtual-stage-wall" data-layout-ignore="true"></div>'
                    '<div class="cf-virtual-stage-floor" data-layout-ignore="true"></div>'
                    '<div class="cf-virtual-stage-horizon" data-layout-ignore="true"></div>'
                    '</section>'
                    + virtual_stage_label
                )
            orbit_markup = (
                f'<section id="orbit-stage" style="z-index:{orbit_z_index}" '
                'aria-label="Trajetória circular em torno do rotor"></section>'
            )
            if behind_subject:
                effect_matte_data = (matte_data or {}).get(effect_data_key(effect, effect_index))
                if effect_matte_data is None or not Path(effect_matte_data["alpha"]).is_file():
                    raise ValueError("O recorte alfa do sujeito não foi preparado para a órbita.")
                matte_asset_name = f"subject-matte-{effect_data_key(effect, effect_index)}.webm"
                shutil.copy2(effect_matte_data["alpha"], assets / matte_asset_name)
                matte_markup = (
                    f'<video id="subject-matte-{effect_data_key(effect, effect_index)}" '
                    f'src="assets/{matte_asset_name}" data-start="0" '
                    f'data-duration="{number(clip["duration"])}" data-media-start="0" data-track-index="1" '
                    'style="position:absolute;z-index:4;inset:0;width:100%;height:100%;'
                    'object-fit:cover;pointer-events:none" muted playsinline preload="auto"></video>'
                )
            orbit_options = {
                **effect["config"],
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addOrbitAnimation(timeline, document.getElementById('orbit-stage'), "
                + inline_json(orbit_options)
                + ");"
            )
        elif effect_id == "time-lapse-dawn":
            timelapse_markup = '<section id="time-lapse-stage" aria-label="Time-lapse visual de amanhecer"></section>'
            timelapse_options = {
                **effect["config"],
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addTimeLapseDawn(timeline, document.getElementById('time-lapse-stage'), "
                + inline_json(timelapse_options)
                + ");"
            )
        elif effect_id == "letter-by-letter-title":
            if not SPLIT_TEXT_PLUGIN.is_file():
                raise FileNotFoundError(f"SplitText local ausente; nenhuma instalação automática será feita: {SPLIT_TEXT_PLUGIN}")
            shutil.copy2(SPLIT_TEXT_PLUGIN, assets / "SplitText.min.js")
            plugin_script = '<script src="assets/SplitText.min.js"></script>'
            letter_title_markup = '<section id="letter-title-stage" data-layout-allow-occlusion="intentional M01 title panel over source video" aria-label="Título revelado letra a letra"></section>'
            title_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addLetterByLetterTitle(timeline, document.getElementById('letter-title-stage'), "
                + inline_json(title_options)
                + ");"
            )
        elif effect_id == "gsap-text-plugin":
            if not TEXT_PLUGIN.is_file():
                raise FileNotFoundError(f"TextPlugin local ausente; nenhuma instalação automática será feita: {TEXT_PLUGIN}")
            shutil.copy2(TEXT_PLUGIN, assets / "TextPlugin.min.js")
            plugin_script = '<script src="assets/TextPlugin.min.js"></script>'
            stage_id = f"cf-gsap-text-plugin-stage-{effect_index}"
            text_plugin_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect.get("config", {}),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = f'<section id="{stage_id}" class="cf-gsap-text-plugin-stage" data-layout-allow-occlusion="intentional M06 text panel over source video" aria-label="Substituição tipográfica com GSAP TextPlugin"></section>'
            effect_call = (
                f"CineFluxEffects.addGsapTextPlugin(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(text_plugin_options)
                + ");"
            )
        elif effect_id == "title-zoom":
            title_zoom_markup = '<section id="title-zoom-stage" aria-label="Zoom tipográfico"></section>'
            title_zoom_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addTitleZoom(timeline, document.getElementById('title-zoom-stage'), "
                + inline_json(title_zoom_options)
                + ");"
            )
        elif effect_id == "video-inset-morph":
            video_inset_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addVideoInsetMorph(timeline, document.getElementById('video-stage'), "
                "document.getElementById('root'), "
                + inline_json(video_inset_options)
                + ");"
            )
        elif effect_id == "proof-window-layout":
            proof_window_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addProofWindowLayout(timeline, document.getElementById('video-stage'), "
                "document.getElementById('root'), "
                + inline_json(proof_window_options)
                + ");"
            )
        elif effect_id == "proof-fullscreen-layout":
            proof_fullscreen_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addProofFullscreenLayout(timeline, document.getElementById('root'), "
                + inline_json(proof_fullscreen_options)
                + ");"
            )
        elif effect_id == "motion-path":
            if not MOTION_PATH_PLUGIN.is_file():
                raise FileNotFoundError(f"MotionPathPlugin local ausente; nenhuma instalação automática será feita: {MOTION_PATH_PLUGIN}")
            shutil.copy2(MOTION_PATH_PLUGIN, assets / "MotionPathPlugin.min.js")
            plugin_script = '<script src="assets/MotionPathPlugin.min.js"></script>'
            stage_id = f"cf-motion-path-stage-{effect_index}"
            motion_path_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = f'<section id="{stage_id}" class="cf-motion-path-stage" aria-label="Objeto seguindo uma trajetória SVG"></section>'
            effect_call = (
                f"CineFluxEffects.addMotionPath(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(motion_path_options)
                + ");"
            )
        elif effect_id == "gsap-ease-pack":
            missing_plugins = [name for name, source in MOTION_EASE_PLUGINS.items() if not source.is_file()]
            if missing_plugins:
                raise FileNotFoundError(
                    "Plugins GSAP locais ausentes; nenhuma instalação automática será feita: "
                    + ", ".join(missing_plugins)
                )
            for name, source in MOTION_EASE_PLUGINS.items():
                shutil.copy2(source, assets / name)
            plugin_script = "".join(
                f'<script src="assets/{name}"></script>' for name in MOTION_EASE_PLUGINS
            )
            stage_id = f"cf-gsap-ease-pack-stage-{effect_index}"
            ease_pack_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect.get("config", {}),
                "instanceKey": effect_index,
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = (
                f'<section id="{stage_id}" class="cf-gsap-eases-stage" '
                'data-layout-allow-overlap="intentional motion-graphics panel over source video" '
                'aria-label="Demonstração das curvas de easing GSAP"></section>'
            )
            effect_call = (
                f"CineFluxEffects.addGsapEasePack(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(ease_pack_options)
                + ");"
            )
        elif effect_id == "gsap-physics-2d":
            missing_plugins = [name for name, source in GSAP_PHYSICS_PLUGINS.items() if not source.is_file()]
            if missing_plugins:
                raise FileNotFoundError(
                    "Plugins GSAP locais ausentes; nenhuma instalação automática será feita: "
                    + ", ".join(missing_plugins)
                )
            for name, source in GSAP_PHYSICS_PLUGINS.items():
                shutil.copy2(source, assets / name)
            plugin_script = "".join(
                f'<script src="assets/{name}"></script>' for name in GSAP_PHYSICS_PLUGINS
            )
            stage_id = f"cf-gsap-physics-2d-stage-{effect_index}"
            physics_2d_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect.get("config", {}),
                "instanceKey": effect_index,
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = (
                f'<section id="{stage_id}" class="cf-gsap-physics-stage" '
                'data-layout-allow-overlap="intentional motion-graphics panel over source video" '
                'aria-label="Demonstração GSAP Physics2D e PhysicsProps"></section>'
            )
            effect_call = (
                f"CineFluxEffects.addGsapPhysics2D(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(physics_2d_options)
                + ");"
            )
        elif effect_id == "deterministic-scramble-text":
            scramble_text_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect.get("config", {}),
                "instanceKey": effect_index,
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            stage_id = f"cf-deterministic-scramble-stage-{effect_index}"
            effect_markup = (
                f'<section id="{stage_id}" class="cf-deterministic-scramble-stage" '
                'data-layout-allow-overlap="intentional M08 motion-graphics panel over source video" '
                'aria-label="Demonstração de texto embaralhado determinístico Heditor"></section>'
            )
            effect_call = (
                f"CineFluxEffects.addDeterministicScrambleText(timeline, document.getElementById({inline_json(stage_id)}), "
                + inline_json(scramble_text_options)
                + ");"
            )
        elif effect_id == "svg-motion":
            if not DRAW_SVG_PLUGIN.is_file():
                raise FileNotFoundError(f"DrawSVGPlugin local ausente; nenhuma instalação automática será feita: {DRAW_SVG_PLUGIN}")
            shutil.copy2(DRAW_SVG_PLUGIN, assets / "DrawSVGPlugin.min.js")
            plugin_script = '<script src="assets/DrawSVGPlugin.min.js"></script>'
            svg_motion_options = {
                "start": float(effect["timelineStart"]),
                "duration": float(effect["duration"]),
                **effect["config"],
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_call = (
                "CineFluxEffects.addSvgMotion(timeline, document.getElementById('root'), "
                + inline_json(svg_motion_options)
                + ");"
            )
        elif effect_id == "depth-photo-parallax":
            if depth_photo_data is None or depth_photo_data.get("summary", {}).get("status") != "passed":
                raise ValueError("Os planos da foto não foram preparados antes da composição.")
            config = effect["config"]
            axis = config.get("axis", "x")
            background_travel = number(config.get("backgroundTravelPx", 16))
            foreground_travel = number(config.get("foregroundTravelPx", 52))
            easing = config.get("easing", "sine.inOut")
            start = number(sequence_offset + float(effect["timelineStart"]))
            duration = number(float(effect["duration"]))
            test_label = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                test_label = f'<div id="cf-depth-photo-parallax-label" class="cf-depth-photo-parallax-label">{html.escape(effect_label)}</div>'
            effect_markup = (
                '<section id="cf-depth-photo-parallax-stage" aria-label="Parallax de foto por mapa de profundidade">'
                '<img id="cf-depth-photo-background" src="assets/depth-photo-background.jpg" alt="">'
                '<img id="cf-depth-photo-foreground" src="assets/depth-photo-foreground.webp" alt="">'
                f'{test_label}</section>'
            )
            effect_call = (
                "timeline.fromTo('#cf-depth-photo-parallax-stage', { autoAlpha: 0 }, "
                f"{{ autoAlpha: 1, duration: 0.12, ease: 'none' }}, {start});\n"
                f"timeline.fromTo('#cf-depth-photo-background', {{ scale: 1.05, {axis}: 0 }}, "
                f"{{ scale: 1.05, {axis}: {background_travel}, duration: {duration}, ease: '{easing}' }}, {start});\n"
                f"timeline.fromTo('#cf-depth-photo-foreground', {{ scale: 1.05, {axis}: 0 }}, "
                f"{{ scale: 1.05, {axis}: {foreground_travel}, duration: {duration}, ease: '{easing}' }}, {start});\n"
            )
            if test_label:
                effect_call += (
                    f"timeline.fromTo('#cf-depth-photo-parallax-label', {{ autoAlpha: 0, y: 10 }}, "
                    f"{{ autoAlpha: 1, y: 0, duration: 0.2, ease: 'power2.out' }}, {start});\n"
                    f"timeline.to('#cf-depth-photo-parallax-label', {{ autoAlpha: 0, duration: 0.18, ease: 'none' }}, "
                    f"{number(sequence_offset + float(effect['timelineStart']) + float(effect['duration']) - 0.18)});\n"
                )
            effect_call += (
                f"timeline.to('#cf-depth-photo-parallax-stage', {{ autoAlpha: 0, duration: 0.12, ease: 'none' }}, "
                f"{number(sequence_offset + float(effect['timelineStart']) + float(effect['duration']) - 0.12)});"
            )
        elif effect_id == "parallax-2p5d":
            config = effect["config"]
            accent = html.escape(config.get("accent", "#61E9FF"), quote=True)
            layer_count = len(config["layers"])
            test_label = (
                f'<span class="cf-parallax-test-label">{html.escape(effect_label)}</span>'
                if mode == "preview" and bool(job.get("testLabelInPreview")) else ""
            )
            layer_markup: list[str] = []
            for index, layer in enumerate(config["layers"]):
                top = 8 + (index * 66 / max(1, layer_count))
                layer_markup.append(
                    f'<article id="cf-parallax-layer-{index}" class="cf-parallax-layer" '
                    f'style="top:{number(top)}%;--cf-parallax-accent:{accent}">'
                    f'<small>PLANO {index + 1} · ±{number(layer["depthOffset"])} PX</small>'
                    f'<strong>{html.escape(layer["label"])}</strong>'
                    f'<span>{html.escape(layer["detail"])}</span></article>'
                )
            base_offset = number(config.get("baseOffset", 14))
            effect_markup = (
                f'<section id="cf-parallax-stage" style="--cf-parallax-accent:{accent}" aria-label="Parallax 2.5D por planos">'
                f'<header class="cf-parallax-header"><strong>PARALLAX 2.5D · CAMADAS</strong>{test_label}</header>'
                f'<div class="cf-parallax-stack">{"".join(layer_markup)}</div>'
                f'<div class="cf-parallax-base">FUNDO · VÍDEO · ±{base_offset} PX</div></section>'
            )
            axis = config.get("axis", "x")
            ease = config.get("easing", "sine.inOut")
            start = number(effect["timelineStart"])
            duration = number(effect["duration"])
            effect_call = (
                "timeline.fromTo('#cf-parallax-stage', { autoAlpha: 0, y: 18 }, "
                f"{{ autoAlpha: 1, y: 0, duration: 0.34, ease: 'power2.out' }}, {start});\n"
                f"timeline.fromTo('#source-video', {{ scale: 1.04, {axis}: -{base_offset} }}, "
                f"{{ scale: 1.04, {axis}: {base_offset}, duration: {duration}, ease: '{ease}' }}, {start});\n"
            )
            for index, layer in enumerate(config["layers"]):
                depth_offset = number(layer["depthOffset"])
                layer_duration = number(max(0.2, float(effect["duration"]) - 0.22))
                layer_start = number(float(effect["timelineStart"]) + 0.12)
                effect_call += (
                    f"timeline.fromTo('#cf-parallax-layer-{index}', {{ autoAlpha: 0, {axis}: -{depth_offset}, scale: 0.97 }}, "
                    f"{{ autoAlpha: 1, {axis}: {depth_offset}, scale: 1, duration: {layer_duration}, ease: '{ease}' }}, {layer_start});\n"
                )
            effect_call += (
                f"timeline.to('#cf-parallax-stage', {{ autoAlpha: 0, y: -10, duration: 0.24, ease: 'power1.in' }}, "
                f"{number(float(effect['timelineStart']) + float(effect['duration']) - 0.24)});"
            )
        elif effect_id == "ai-reveal-split":
            config = effect["config"]
            accent = html.escape(config.get("accent", "#61E9FF"), quote=True)
            still_name = html.escape(config["stillImage"], quote=True)
            still_label = html.escape(config["stillLabel"])
            video_label = html.escape(config["videoLabel"])
            direction = config.get("splitDirection", "left-to-right")
            axis = "height" if direction in ("top-to-bottom", "bottom-to-top") else "width"
            motion_axis = "y" if direction in ("top-to-bottom", "bottom-to-top") else "x"
            travel = int(profile["height"]) if motion_axis == "y" else int(profile["width"])
            centering_property = "yPercent" if motion_axis == "y" else "xPercent"
            centering_value = 50 if direction in ("right-to-left", "bottom-to-top") else -50
            if direction == "left-to-right":
                window_style = "top:0;left:0;width:0%;height:100%"
                video_style = "top:0;left:0"
                divider_style = "top:0;left:0;width:8px;height:100%"
            elif direction == "right-to-left":
                window_style = "top:0;right:0;width:0%;height:100%"
                video_style = "top:0;right:0"
                divider_style = "top:0;right:0;width:8px;height:100%"
                travel = -travel
            elif direction == "top-to-bottom":
                window_style = "top:0;left:0;width:100%;height:0%"
                video_style = "top:0;left:0"
                divider_style = "top:0;left:0;width:100%;height:8px"
            else:
                window_style = "bottom:0;left:0;width:100%;height:0%"
                video_style = "bottom:0;left:0"
                divider_style = "bottom:0;left:0;width:100%;height:8px"
                travel = -travel
            panel_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                panel_markup = (
                    '<aside id="cf-ai-reveal-panel" aria-label="Identificação da comparação de referência">'
                    f'<strong class="cf-ai-reveal-test-label">{html.escape(effect_label)}</strong>'
                    '<div class="cf-ai-reveal-legend">'
                    f'<span>{still_label}</span><span>{video_label}</span></div></aside>'
                )
            media_start = number(clip["sourceStart"])
            duration = number(clip["duration"])
            effect_markup = (
                f'<section id="cf-ai-reveal-stage" style="--cf-ai-reveal-accent:{accent}" aria-label="Revelação split/wipe entre quadro de referência e vídeo">'
                f'<img id="cf-ai-reveal-still" src="assets/{still_name}" alt="">'
                f'<div id="cf-ai-reveal-window" style="{window_style}" data-layout-allow-overflow>'
                f'<video id="cf-ai-reveal-live" src="assets/reveal-live.mp4" data-start="0" data-duration="{duration}" '
                f'data-media-start="{media_start}" data-track-index="1" style="width:{int(profile["width"])}px;'
                f'height:{int(profile["height"])}px;{video_style}" muted playsinline preload="auto"></video></div>'
                f'<div id="cf-ai-reveal-divider" style="{divider_style}" aria-hidden="true"></div>'
                f'{panel_markup}</section>'
            )
            start = float(effect["timelineStart"])
            effect_duration = float(effect["duration"])
            reveal_start = start + float(config.get("revealStart", 0.35))
            reveal_duration = float(config.get("revealDuration", 2.8))
            effect_call = (
                "timeline.fromTo('#cf-ai-reveal-stage', { opacity: 0 }, "
                f"{{ opacity: 1, duration: 0.2, ease: 'power2.out' }}, {number(start)});\n"
                "timeline.fromTo('#cf-ai-reveal-window', { " + axis + ": '0%' }, { " + axis + ": '100%', "
                f"duration: {number(reveal_duration)}, ease: 'power2.inOut' }}, {number(reveal_start)});\n"
                f"timeline.fromTo('#cf-ai-reveal-divider', {{ opacity: 0, {centering_property}: {centering_value} }}, "
                f"{{ opacity: 1, {centering_property}: {centering_value}, duration: 0.16, ease: 'none' }}, {number(reveal_start)});\n"
                f"timeline.to('#cf-ai-reveal-divider', {{ {motion_axis}: {travel}, duration: {number(reveal_duration)}, ease: 'power2.inOut' }}, {number(reveal_start)});\n"
                f"timeline.to('#cf-ai-reveal-divider', {{ opacity: 0, duration: 0.18, ease: 'none' }}, {number(reveal_start + reveal_duration - 0.08)});\n"
            )
            if panel_markup:
                effect_call += (
                    f"timeline.fromTo('#cf-ai-reveal-panel', {{ opacity: 0, y: 16 }}, "
                    f"{{ opacity: 1, y: 0, duration: 0.26, ease: 'power2.out' }}, {number(start + 0.12)});\n"
                    f"timeline.to('#cf-ai-reveal-panel', {{ opacity: 0, y: 8, duration: 0.18, ease: 'power1.in' }}, "
                    f"{number(start + effect_duration - 0.32)});\n"
                )
            effect_call += (
                f"timeline.to('#cf-ai-reveal-stage', {{ opacity: 0, duration: 0.16, ease: 'none' }}, "
                f"{number(start + effect_duration - 0.16)});"
            )
        elif effect_id == "kinetic-stamp":
            config = effect["config"]
            stamp_options = {
                "stampText": config["stampText"],
                "start": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("stampStart", 1.15)),
                "duration": float(config.get("stampDuration", 1.7)),
                "left": float(config.get("left", 50)),
                "top": float(config.get("top", 67)),
                "rotation": float(config.get("rotation", -8)),
                "accent": config.get("accent", "#ff445d"),
                "effectLabel": effect_label,
                "testLabel": "TESTE" if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = '<div id="cf-kinetic-stamp" aria-hidden="true"></div>'
            effect_call = (
                "CineFluxEffects.addKineticStamp(timeline, document.getElementById('cf-kinetic-stamp'), "
                + inline_json(stamp_options)
                + ");"
            )
        elif effect_id == "whip-pan-burst":
            config = effect["config"]
            whip_options = {
                "direction": config.get("direction", "right"),
                "start": float(config.get("start", 1.8)),
                "duration": float(config.get("duration", 0.72)),
                "intensity": float(config.get("intensity", 120)),
                "blurRadius": float(config.get("blurRadius", 16)),
                "clipDuration": float(effect["duration"]),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = '<div id="cf-whip-pan-stage" aria-hidden="true"></div>'
            effect_call = (
                "CineFluxEffects.addWhipPanBurst(timeline, document.getElementById('source-video'), "
                "document.getElementById('cf-whip-pan-stage'), "
                + inline_json(whip_options)
                + ");"
            )
        elif effect_id == "reticle-zoom":
            config = effect["config"]
            reticle_options = {
                "start": sequence_offset + float(config.get("start", 1.0)),
                "duration": float(config.get("duration", 2.4)),
                "peakScale": float(config.get("peakScale", 1.2)),
                "settleScale": float(config.get("settleScale", 1.08)),
                "focusX": float(config.get("focusX", 50)),
                "focusY": float(config.get("focusY", 40)),
                "reticleSize": float(config.get("reticleSize", 210)),
                "accent": config.get("accent", "#caff62"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = '<div id="cf-reticle-zoom-stage" aria-hidden="true"></div>'
            effect_call = (
                "CineFluxEffects.addReticleZoom(timeline, '#video-stage', "
                "document.getElementById('cf-reticle-zoom-stage'), "
                + inline_json(reticle_options)
                + ");"
            )
        elif effect_id == "crt-monitor-frame":
            config = effect["config"]
            crt_options = {
                "start": sequence_offset + float(config.get("start", 0.08)),
                "duration": float(config.get("duration", float(effect["duration"]) - float(config.get("start", 0.08)))),
                "bandDuration": float(config.get("bandDuration", 3.2)),
                "accent": config.get("accent", "#39ff6a"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = '<div id="cf-crt-monitor-stage" aria-label="Moldura de monitor CRT"></div>'
            effect_call = (
                "CineFluxEffects.addCrtMonitorFrame(timeline, '#video-stage', "
                "document.getElementById('cf-crt-monitor-stage'), "
                + inline_json(crt_options)
                + ");"
            )
        elif effect_id == "crt-channel-switch":
            config = effect["config"]
            channel_label = str(config.get("channelLabel", "CANAL 02"))
            channel_markup = (
                '<section id="cf-crt-channel-stage" aria-label="Transição CRT de canal">'
                '<div id="cf-crt-channel-frame" aria-hidden="true">'
                '<div class="cf-crt-bezel cf-crt-channel-bezel"></div>'
                '<div class="cf-crt-glass cf-crt-channel-glass">'
                '<span class="cf-crt-scanlines"></span><span class="cf-crt-reflection"></span>'
                '</div>'
                '<span class="cf-crt-nameplate cf-crt-channel-nameplate" id="cf-crt-channel-name">'
                + html.escape(channel_label)
                + '</span><span class="cf-crt-led cf-crt-channel-led"></span></div>'
                '<div id="cf-crt-channel-noise"></div><div id="cf-crt-channel-wipe"></div>'
                '<div id="cf-crt-channel-test" data-layout-ignore></div></section>'
            )
            switch_options = {
                "start": sequence_offset + float(config.get("start", 0.9)),
                "switchDuration": float(config.get("switchDuration", 1.25)),
                "dock": config["dock"],
                "accent": config.get("accent", "#39ff6a"),
                "channelLabel": channel_label,
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = channel_markup
            effect_call = (
                "CineFluxEffects.addCrtChannelSwitch(timeline, '#video-stage', "
                "document.getElementById('cf-crt-channel-stage'), "
                + inline_json(switch_options)
                + ");"
            )
        elif effect_id == "runway-clearance":
            config = effect["config"]
            test_label_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                test_label_markup = f'<strong id="cf-runway-test-label">{html.escape(effect_label)}</strong>'
            stop_lights_markup = "".join(
                '<span class="cf-runway-stop-light cf-runway-decorative" aria-hidden="true"></span>' for _ in range(9)
            )
            center_lights_markup = "".join(
                '<span class="cf-runway-center-light cf-runway-decorative" aria-hidden="true"></span>' for _ in range(8)
            )
            runway_markup = (
                '<section id="cf-runway-stage" aria-label="Pista top-down com espera e liberação">'
                '<div class="cf-runway-grid cf-runway-decorative" aria-hidden="true"></div>'
                + test_label_markup
                + '<strong class="cf-runway-heading">PISTA 09 · CONTROLE AÉREO</strong>'
                '<div class="cf-runway-lane">'
                '<div class="cf-runway-center-dash cf-runway-decorative" aria-hidden="true"></div>'
                '<aside class="cf-runway-sign" id="cf-runway-hold-sign"><small>AUTORIZAÇÃO</small><strong>AGUARDANDO</strong></aside>'
                '<aside id="cf-runway-release-sign"><small>PISTA 09</small><strong>LIBERADO</strong></aside>'
                '<div class="cf-runway-stopbar cf-runway-decorative" id="cf-runway-stopbar" aria-hidden="true">'
                + stop_lights_markup
                + '</div><div class="cf-runway-center-lights cf-runway-decorative" aria-hidden="true">'
                + center_lights_markup
                + '</div><div id="cf-runway-plane-shadow" class="cf-runway-decorative" aria-hidden="true"></div>'
                '<svg id="cf-runway-aircraft" class="cf-runway-decorative" viewBox="0 0 100 140" aria-hidden="true">'
                '<path d="M50 3 58 44 96 59 96 69 59 61 57 103 73 116 73 123 50 118 27 123 27 116 43 103 41 61 4 69 4 59 42 44Z"/>'
                '</svg></div></section>'
            )
            crt_markup = (
                '<section id="cf-runway-crt-stage" aria-label="Monitor CRT da torre">'
                '<div id="cf-crt-channel-frame" aria-hidden="true">'
                '<div class="cf-crt-bezel cf-crt-channel-bezel"></div>'
                '<div class="cf-crt-glass cf-crt-channel-glass">'
                '<span class="cf-crt-scanlines"></span><span class="cf-crt-reflection"></span>'
                '</div><span class="cf-crt-nameplate cf-crt-channel-nameplate" id="cf-crt-channel-name"></span>'
                '<span class="cf-crt-led cf-crt-channel-led"></span></div>'
                '<div id="cf-crt-channel-noise"></div><div id="cf-crt-channel-wipe"></div>'
                '<div id="cf-crt-channel-test" data-layout-ignore></div></section>'
            )
            runway_options = {
                "transitionStart": sequence_offset + float(config.get("transitionStart", 0.55)),
                "switchDuration": float(config.get("switchDuration", 0.78)),
                "introStart": (
                    sequence_offset
                    + float(config.get("transitionStart", 0.55))
                    + float(config.get("switchDuration", 0.78))
                    + 0.06
                    if job.get("sequenceWindows") else None
                ),
                "holdStart": sequence_offset + float(config.get("holdStart", 1.55)),
                "releaseStart": sequence_offset + float(config.get("releaseStart", 3.42)),
                "takeoffDuration": float(config.get("takeoffDuration", 0.72)),
                "accent": config.get("accent", "#39ff6a"),
                "testLabel": effect_label if test_label_markup else None,
                "clipDuration": number(clip["duration"]),
            }
            channel_options = {
                "start": runway_options["transitionStart"],
                "switchDuration": runway_options["switchDuration"],
                "dock": config["dock"],
                "accent": runway_options["accent"],
                "channelLabel": config.get("channelLabel", "TORRE 01"),
                "testLabel": None,
            }
            effect_markup = runway_markup + crt_markup
            effect_call = (
                "CineFluxEffects.addCrtChannelSwitch(timeline, '#video-stage', "
                "document.getElementById('cf-runway-crt-stage'), "
                + inline_json(channel_options)
                + ");\nCineFluxEffects.addRunwayClearance(timeline, "
                "document.getElementById('cf-runway-stage'), "
                + inline_json(runway_options)
                + ");"
            )
        elif effect_id == "data-exit-declaration":
            config = effect["config"]
            test_label_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                test_label_markup = f'<span id="cf-data-exit-test-label" data-effect-label="{html.escape(effect_label)}">{html.escape(effect_label)}</span>'
            question_markup = "".join(f'<span>{html.escape(line.strip())}</span>' for line in config["questionLines"])
            rollers_markup = "".join(
                '<span class="cf-data-exit-roller cf-data-exit-decorative" aria-hidden="true"></span>' for _ in range(12)
            )
            declaration_markup = (
                '<section id="cf-data-exit-stage" aria-label="Declaração de saída de dados, cabine e esteira parada">'
                '<div class="cf-data-exit-canopy cf-data-exit-decorative" aria-hidden="true"></div>'
                '<div id="cf-data-exit-form">'
                f'<strong class="cf-data-exit-form-title">{html.escape(config.get("controlLabel", "DATA EXIT DECLARATION · CONTROL"))}</strong>'
                + test_label_markup
                + '<div class="cf-data-exit-question">'
                + question_markup
                + '</div><div class="cf-data-exit-options" aria-label="Opções da declaração">'
                '<div class="cf-data-exit-option"><span class="cf-data-exit-checkbox cf-data-exit-decorative" aria-hidden="true"></span>'
                + html.escape(config.get("yesLabel", "SIM"))
                + '</div><div class="cf-data-exit-option"><span class="cf-data-exit-checkbox cf-data-exit-decorative" aria-hidden="true"></span>'
                + html.escape(config.get("noLabel", "NÃO"))
                + '</div></div></div>'
                '<div id="cf-data-exit-booth" class="cf-data-exit-decorative" aria-hidden="true"></div>'
                '<div id="cf-data-exit-nameplate">CONTROLE</div>'
                '<div id="cf-data-exit-belt" aria-label="Esteira parada"><div class="cf-data-exit-rollers cf-data-exit-decorative" aria-hidden="true">'
                + rollers_markup
                + '</div><span class="cf-data-exit-sheets cf-data-exit-decorative" aria-hidden="true"></span></div></section>'
            )
            declaration_options = {
                "start": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("start", 0.08)),
                "duration": number(float(effect["duration"]) - float(config.get("start", 0.08))) if job.get("sequenceWindows") else number(float(clip["duration"]) - float(config.get("start", 0.08))),
                "moveDuration": float(config.get("moveDuration", 0.38)),
                "booth": config["booth"],
                "accent": config.get("accent", "#3f7f8c"),
                "testLabel": effect_label if test_label_markup else None,
                "clipDuration": number(clip["duration"]),
            }
            effect_markup = declaration_markup
            effect_call = (
                "CineFluxEffects.addDataExitDeclaration(timeline, '#video-stage', "
                "document.getElementById('cf-data-exit-stage'), "
                + inline_json(declaration_options)
                + ");"
            )
        elif effect_id == "data-inspection":
            config = effect["config"]
            test_label_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                test_label_markup = f'<span id="cf-data-inspection-test-label" data-effect-label="{html.escape(effect_label)}">{html.escape(effect_label)}</span>'
            question_markup = "".join(f'<span>{html.escape(line.strip())}</span>' for line in config["questionLines"])
            curtains_markup = "".join(
                '<span class="cf-inspection-curtain cf-inspection-decorative" aria-hidden="true"></span>' for _ in range(10)
            )
            inspection_markup = (
                '<section id="cf-data-inspection-stage" aria-label="Inspeção demonstrativa da cabine e do monitor de raios X">'
                '<div class="cf-data-exit-canopy cf-inspection-decorative" aria-hidden="true"></div>'
                '<div id="cf-data-exit-form">'
                '<strong class="cf-data-exit-form-title">DATA EXIT DECLARATION · CONTROL</strong>'
                '<div class="cf-data-exit-question">' + question_markup + '</div>'
                '<div class="cf-data-exit-options" aria-label="Opções demonstrativas da declaração">'
                '<div class="cf-data-exit-option"><span class="cf-data-exit-checkbox cf-inspection-decorative" aria-hidden="true"></span>SIM</div>'
                '<div class="cf-data-exit-option"><span class="cf-data-exit-checkbox cf-inspection-decorative" aria-hidden="true"></span>NÃO</div>'
                '</div></div>'
                '<header id="cf-data-inspection-gantry"><span>' + html.escape(config.get("gantryLabel", "INSPECTION")) + '</span>'
                + test_label_markup + '</header>'
                '<div id="cf-data-inspection-booth" class="cf-inspection-decorative" aria-hidden="true"></div>'
                '<div id="cf-data-inspection-nameplate">CONTROL</div>'
                '<div id="cf-data-inspection-monitor" aria-label="Monitor de inspeção X-ray">'
                '<strong class="cf-inspection-monitor-title">X-RAY MONITOR</strong>'
                '<div class="cf-inspection-laptop cf-inspection-decorative" aria-hidden="true">'
                '<span class="cf-inspection-tool">' + html.escape(config.get("toolLabel", "TOOL")) + '</span></div>'
                '<div class="cf-inspection-model-slot">' + html.escape(config.get("modelLabel", "MODEL SLOT")) + '</div>'
                '<span id="cf-data-inspection-scan" class="cf-inspection-decorative" aria-hidden="true"></span></div>'
                '<aside class="cf-inspection-model-chip" aria-label="Modelo processado fora desta máquina">'
                '<strong>' + html.escape(config.get("outsideLabel", "MODEL CHIP · OUTSIDE")) + '</strong>'
                '<small>PROCESSED OUTSIDE YOUR MACHINE</small></aside>'
                '<div id="cf-data-inspection-belt" aria-label="Esteira parada">'
                '<span class="cf-inspection-belt-label">YOUR COMPUTER</span>'
                '<div class="cf-inspection-tunnel cf-inspection-decorative" aria-hidden="true">' + curtains_markup + '</div>'
                '<span class="cf-inspection-belt-label cf-inspection-belt-label-right">INTERNET</span></div></section>'
            )
            inspection_options = {
                "baseStart": float(effect["timelineStart"]) if job.get("sequenceWindows") else 0.0,
                "start": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("start", 0.95)),
                "duration": number(float(effect["duration"]) - float(config.get("start", 0.95))) if job.get("sequenceWindows") else number(float(clip["duration"]) - float(config.get("start", 0.95))),
                "moveDuration": float(config.get("moveDuration", 0.42)),
                "scanStart": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("scanStart", 1.45)),
                "scanDuration": float(config.get("scanDuration", 0.72)),
                "initialCamera": config.get("initialCamera", {"x": 39.17, "y": 34.4, "width": 28.33, "height": 28.44}),
                "camera": config["camera"],
                "initialBooth": config.get("initialBooth", {"x": 16, "y": 34.4, "width": 68, "height": 28.4}),
                "booth": config.get("booth", {"x": 5.56, "y": 20.83, "width": 51.85, "height": 21.67}),
                "accent": config.get("accent", "#c8102e"),
                "testLabel": effect_label if test_label_markup else None,
                "clipDuration": number(clip["duration"]),
            }
            effect_markup = inspection_markup
            effect_call = (
                "CineFluxEffects.addDataInspection(timeline, '#video-stage', "
                "document.getElementById('cf-data-inspection-stage'), "
                + inline_json(inspection_options)
                + ");"
            )
        elif effect_id == "data-route":
            config = effect["config"]
            labels = config.get("labels", {})
            test_label_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                test_label_markup = f'<span id="cf-data-route-test-label" data-effect-label="{html.escape(effect_label)}">{html.escape(effect_label)}</span>'
            curtains_markup = "".join(
                '<span class="cf-data-route-curtain cf-data-route-decorative" aria-hidden="true"></span>' for _ in range(8)
            )
            belt_sheets_markup = "".join(
                '<span class="cf-data-route-belt-sheet cf-data-route-decorative" aria-hidden="true"></span>' for _ in range(3)
            )
            route_markup = (
                '<section id="cf-data-route-stage" aria-label="Rota de dados ilustrativa; não representa tráfego real">'
                '<div id="cf-data-route-path" class="cf-data-route-decorative" aria-hidden="true"></div>'
                '<header id="cf-data-route-header"><strong id="cf-data-route-title">DATA ROUTE</strong>'
                + test_label_markup + '</header>'
                '<div id="cf-data-route-computer" aria-label="Computador de origem">'
                '<span class="cf-data-route-computer-icon cf-data-route-decorative" aria-hidden="true"></span>'
                '<strong id="cf-data-route-computer-label">' + html.escape(labels.get("computer", "YOUR COMPUTER")) + '</strong>'
                '<span id="cf-data-route-echo-stamp">' + html.escape(labels.get("echoStamp", "NOT LOCAL")) + '</span></div>'
                '<div id="cf-data-route-border" aria-label="Fronteira com barreira">'
                '<strong id="cf-data-route-border-label">' + html.escape(labels.get("border", "BORDER")) + '</strong>'
                '<span class="cf-data-route-decorative" aria-hidden="true">GATE</span></div>'
                '<div id="cf-data-route-internet"><span id="cf-data-route-internet-label">' + html.escape(labels.get("internet", "INTERNET")) + '</span></div>'
                '<div id="cf-data-route-barrier-pivot" class="cf-data-route-decorative" aria-hidden="true">'
                '<span id="cf-data-route-barrier-arm"></span></div>'
                '<div id="cf-data-route-server" aria-label="Destino de dados ilustrativo">'
                '<strong id="cf-data-route-server-label">' + html.escape(labels.get("dataCentre", "DATA CENTRE")) + '</strong>'
                '<span class="cf-data-route-server-lights cf-data-route-decorative" aria-hidden="true">'
                '<i class="cf-data-route-server-light"></i><i class="cf-data-route-server-light"></i><i class="cf-data-route-server-light"></i></span>'
                '<span id="cf-data-route-server-name">' + html.escape(labels.get("serverName", "NODE-01")) + '</span></div>'
                '<div id="cf-data-route-sheet"><span id="cf-data-route-sheet-label">' + html.escape(labels.get("sheet", "PROMPT + DATA")) + '</span>'
                '<strong id="cf-data-route-exit-stamp">' + html.escape(labels.get("exit", "EXIT")) + '</strong></div>'
                '<div id="cf-data-route-belt" aria-label="Esteira ilustrativa com documentos em movimento">'
                '<span class="cf-data-route-belt-label">DATA</span>'
                '<div class="cf-data-route-tunnel cf-data-route-decorative" aria-hidden="true">' + curtains_markup + '</div>'
                + belt_sheets_markup + '</div></section>'
            )
            route_options = {
                "baseStart": float(effect["timelineStart"]) if job.get("sequenceWindows") else 0.0,
                "start": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("start", 0.35)),
                "duration": float(config.get("duration", float(clip["duration"]) - float(config.get("start", 0.35)))),
                "dockDuration": float(config.get("dockDuration", 0.48)),
                "internetAt": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("internetAt", 1.32)),
                "barrierDuration": float(config.get("barrierDuration", 0.5)),
                "packetStart": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("packetStart", 1.92)),
                "packetDuration": float(config.get("packetDuration", 0.9)),
                "beltStart": float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("beltStart", 2.62)),
                "beltDuration": float(config.get("beltDuration", 1.25)),
                "beltStagger": float(config.get("beltStagger", 0.2)),
                "serverNameDuration": float(config.get("serverNameDuration", 0.72)),
                "echoStampAt": None if config.get("echoStampAt") is None else float(effect["timelineStart"] if job.get("sequenceWindows") else 0) + float(config.get("echoStampAt")),
                "echoStampDuration": float(config.get("echoStampDuration", 0.24)),
                "labels": labels,
                "accent": config.get("accent", "#c8102e"),
                "testLabel": effect_label if test_label_markup else None,
                "clipDuration": number(clip["duration"]),
            }
            effect_markup = route_markup
            effect_call = (
                "CineFluxEffects.addDataRoute(timeline, '#video-stage', "
                "document.getElementById('cf-data-route-stage'), "
                + inline_json(route_options)
                + ");"
            )
        elif effect_id == "crt-role-tint":
            config = effect["config"]
            clip_duration = number(clip["duration"])
            media_start = number(clip["sourceStart"])
            layer_markup = (
                f'<video id="cf-role-tint-video" src="assets/role-tint-live.mp4" data-start="0" data-duration="{clip_duration}" '
                f'data-media-start="{media_start}" data-track-index="1" muted playsinline preload="auto"></video>'
            )
            preview_role_markup = ""
            if mode == "preview" and bool(job.get("testLabelInPreview")):
                preview_role_markup = (
                    '<aside id="cf-role-tint-label" data-layout-allow-overlap aria-label="Estado de teste da tinta por papel">'
                    f'<strong class="cf-role-tint-effect-label">{html.escape(effect_label)}</strong>'
                    '<div class="cf-role-tint-state">'
                    '<span id="cf-role-tint-human" class="cf-role-tint-phase cf-role-tint-phase-human">HUMANO · DECIDE</span>'
                    '<span id="cf-role-tint-acting" class="cf-role-tint-phase cf-role-tint-phase-acting">SISTEMA · EM AÇÃO</span>'
                    '</div>'
                    '</aside>'
                )
            effect_markup = f'<section id="cf-role-tint-stage" aria-label="Crossfade sincronizado para tom verde fosforescente">{layer_markup}<div id="cf-role-tint-wash" aria-hidden="true"></div>{preview_role_markup}</section>'
            effect_start = float(effect["timelineStart"])
            config_start = float(config.get("start", 0.12))
            config_duration = float(config.get("duration", float(effect["duration"]) - config_start))
            fade = float(config.get("crossfadeDuration", 0.28))
            effect_call = ""
            if preview_role_markup:
                effect_call = (
                    f"timeline.fromTo('#cf-role-tint-label', {{ autoAlpha: 0, y: -10 }}, "
                    f"{{ autoAlpha: 1, y: 0, duration: 0.2, ease: 'power2.out' }}, {number(effect_start + config_start)});\n"
                    f"timeline.set('#cf-role-tint-human', {{ autoAlpha: 1 }}, {number(effect_start + config_start)});\n"
                    f"timeline.to('#cf-role-tint-label', {{ autoAlpha: 0, y: -8, duration: 0.16, ease: 'power1.in' }}, "
                    f"{number(effect_start + config_start + config_duration - 0.16)});\n"
                )
            for interval in config["actingIntervals"]:
                acting_start = effect_start + float(interval["start"])
                acting_end = acting_start + float(interval["duration"])
                effect_call += (
                    f"timeline.to('#cf-role-tint-video', {{ opacity: 1, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_start)});\n"
                    f"timeline.to('#cf-role-tint-wash', {{ opacity: 0.78, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_start)});\n"
                    f"timeline.to('#cf-role-tint-video', {{ opacity: 0, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_end - fade)});\n"
                    f"timeline.to('#cf-role-tint-wash', {{ opacity: 0, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_end - fade)});\n"
                )
                if preview_role_markup:
                    effect_call += (
                        f"timeline.to('#cf-role-tint-acting', {{ autoAlpha: 1, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_start)});\n"
                        f"timeline.to('#cf-role-tint-human', {{ autoAlpha: 0, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_start)});\n"
                        f"timeline.to('#cf-role-tint-acting', {{ autoAlpha: 0, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_end - fade)});\n"
                        f"timeline.to('#cf-role-tint-human', {{ autoAlpha: 1, duration: {number(fade)}, ease: 'sine.inOut' }}, {number(acting_end - fade)});\n"
                    )
            effect_call += ";"
        elif effect_id == "crt-power-off-cta":
            config = effect["config"]
            board = config["board"]
            effect_offset = float(effect["timelineStart"])
            power_off_start = effect_offset + float(config["powerOffStart"])
            collapse_duration = float(config.get("collapseDuration", 0.3))
            line_hold = float(config.get("lineHold", 0.22))
            dot_hold = float(config.get("dotHold", 0.2))
            line_at = power_off_start + collapse_duration
            dot_at = line_at + line_hold
            board_start = effect_offset + float(config["boardStart"])
            board_end = board_start + float(config["boardDuration"])
            power_board_options = {
                "start": board_start,
                "duration": float(config["boardDuration"]),
                "flipStart": float(board.get("flipStart", 0.1)),
                "stagger": float(board.get("stagger", 0.04)),
                "flipInterval": float(board.get("flipInterval", 0.18)),
                "fromText": board["fromText"],
                "toText": board["toText"],
                "header": board["header"],
                "status": board["status"],
                "accent": board.get("accent", "#ffb000"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = (
                '<section id="cf-crt-power-off-stage" aria-label="Desligamento CRT e letreiro de CTA">'
                '<div id="cf-crt-power-line" aria-hidden="true"></div>'
                '<div id="cf-crt-power-dot" aria-hidden="true"></div>'
                '<div id="cf-split-flap-stage" aria-label="Letreiro de próximo voo"></div>'
                f'<strong id="cf-crt-power-handle">{html.escape(config["handle"])}</strong></section>'
            )
            effect_call = (
                f"timeline.to('#video-stage', {{ scaleY: 0.012, duration: {number(collapse_duration)}, ease: 'power4.in' }}, {number(power_off_start)});\n"
                f"timeline.fromTo('#cf-crt-power-line', {{ autoAlpha: 0, scaleX: 1 }}, {{ autoAlpha: 1, scaleX: 1, duration: 0.04, ease: 'none' }}, {number(line_at)});\n"
                f"timeline.to('#video-stage', {{ scaleX: 0, duration: 0.2, ease: 'power2.in' }}, {number(line_at + line_hold)});\n"
                f"timeline.to('#cf-crt-power-line', {{ scaleX: 0.025, duration: 0.2, ease: 'power2.in' }}, {number(line_at + line_hold)});\n"
                f"timeline.fromTo('#cf-crt-power-dot', {{ autoAlpha: 0, scale: 0.25 }}, {{ autoAlpha: 1, scale: 1, duration: 0.08, ease: 'power2.out' }}, {number(dot_at)});\n"
                f"timeline.to('#cf-crt-power-dot', {{ autoAlpha: 0, scale: 0.2, duration: 0.12, ease: 'power1.in' }}, {number(dot_at + dot_hold)});\n"
                f"timeline.set('#cf-crt-power-line', {{ autoAlpha: 0 }}, {number(dot_at + dot_hold + 0.12)});\n"
                f"timeline.set('#cf-crt-power-dot', {{ autoAlpha: 0, scale: 0 }}, {number(dot_at + dot_hold + 0.12)});\n"
                f"timeline.set('#video-stage', {{ autoAlpha: 0 }}, {number(dot_at + dot_hold + 0.12)});\n"
                "CineFluxEffects.addSplitFlapBoard(timeline, document.getElementById('cf-split-flap-stage'), "
                + inline_json(power_board_options)
                + ");\n"
                f"timeline.fromTo('#cf-crt-power-handle', {{ autoAlpha: 0, scale: 0.96 }}, {{ autoAlpha: 1, scale: 1, duration: 0.22, ease: 'back.out(1.5)' }}, {number(board_start)});\n"
                f"timeline.to('#cf-crt-power-handle', {{ autoAlpha: 0, duration: 0.18, ease: 'none' }}, {number(board_end - 0.18)});"
            )
        elif effect_id == "split-flap-board":
            config = effect["config"]
            split_flap_options = {
                "start": sequence_offset + float(config.get("start", 0.35)),
                "duration": float(config.get("duration", float(effect["duration"]) - float(config.get("start", 0.35)))),
                "flipStart": float(config.get("flipStart", 0.65)),
                "stagger": float(config.get("stagger", 0.045)),
                "flipInterval": float(config.get("flipInterval", 0.18)),
                "fromText": config["fromText"],
                "toText": config["toText"],
                "header": config["header"],
                "status": config["status"],
                "accent": config.get("accent", "#ffb000"),
                "testLabel": effect_label if mode == "preview" and bool(job.get("testLabelInPreview")) else None,
            }
            effect_markup = '<div id="cf-split-flap-stage" aria-label="Letreiro de aeroporto split-flap"></div>'
            effect_call = (
                "CineFluxEffects.addSplitFlapBoard(timeline, "
                "document.getElementById('cf-split-flap-stage'), "
                + inline_json(split_flap_options)
                + ");"
            )
        elif effect_id == "digital-rack-focus":
            effect_call = (
                "CineFluxEffects.addDigitalFocusPulse(timeline, '#video-stage', "
                f"{number(effect['timelineStart'])}, {number(effect.get('blurRadius', 2.2))}, "
                f"{number(effect.get('focusDuration', 0.18))}, {number(effect['duration'])});"
            )
        elif effect_id == "digital-punch-in":
            effect_call = (
                "CineFluxEffects.addDigitalPunchIn(timeline, '#video-stage', {\n"
                f"  start: {number(effect['timelineStart'])},\n"
                f"  duration: {number(effect['duration'])},\n"
                f"  scale: {number(effect['peakScale'])},\n"
                f"  settleScale: {number(effect['settleScale'])},\n"
                f"  focusX: {number(effect['focus']['x'])},\n"
                f"  focusY: {number(effect['focus']['y'])}\n"
                "});"
            )
        instance_id = effect.get("instanceId")
        current_ids: set[str] = set()
        for fragment in (effect_markup, track_markup, three_markup, matte_markup, caption_markup,
                         cards_markup, notifications_markup, css3d_markup, headline_markup,
                         orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
                         video_stage_overlay):
            current_ids.update(value for _, value in re.findall(r"\bid\s*=\s*([\"'])(.*?)\1", fragment, flags=re.IGNORECASE))
        needs_namespace = bool(instance_id) and (effect_counts.get(effect_id, 0) > 1 or bool(current_ids & seen_effect_dom_ids))
        if needs_namespace:
            fragments = [effect_markup, track_markup, three_markup, matte_markup, caption_markup,
                         cards_markup, notifications_markup, css3d_markup, headline_markup,
                         orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
                         video_stage_overlay]
            fragments, effect_call, id_mapping = namespace_effect_fragments(fragments, effect_call, str(instance_id))
            (effect_markup, track_markup, three_markup, matte_markup, caption_markup,
             cards_markup, notifications_markup, css3d_markup, headline_markup,
             orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
             video_stage_overlay) = fragments
            if id_mapping:
                instance_css_mappings.append(id_mapping)
            current_ids = set(id_mapping.values())
        elif current_ids & seen_effect_dom_ids:
            # A unique effect may still reuse an HTML ID owned by a different
            # adapter. Give only this occurrence an internal namespace.
            auto_instance_id = f"fx-{effect_index + 1}"
            fragments = [effect_markup, track_markup, three_markup, matte_markup, caption_markup,
                         cards_markup, notifications_markup, css3d_markup, headline_markup,
                         orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
                         video_stage_overlay]
            fragments, effect_call, id_mapping = namespace_effect_fragments(fragments, effect_call, auto_instance_id)
            (effect_markup, track_markup, three_markup, matte_markup, caption_markup,
             cards_markup, notifications_markup, css3d_markup, headline_markup,
             orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
             video_stage_overlay) = fragments
            if id_mapping:
                instance_css_mappings.append(id_mapping)
            current_ids = set(id_mapping.values())
        seen_effect_dom_ids.update(current_ids)
        if sequence_windows_by_id:
            instance_fragments = (
                effect_markup, track_markup, three_markup, matte_markup, caption_markup,
                cards_markup, notifications_markup, css3d_markup, headline_markup,
                orbit_markup, timelapse_markup, letter_title_markup, title_zoom_markup,
                video_stage_overlay,
            )
            effect_id = str(effect["id"])
            lifecycle_padding = (0.11, 0.92) if effect_id == "svg-morph" else (0.0, 0.0)
            initialize_roots, show_roots, hide_roots = effect_visibility_timeline_calls(
                list(instance_fragments),
                float(effect["timelineStart"]),
                float(effect["duration"]),
                timeline_duration=float(job["sourceSegment"]["duration"]),
                lead_in=lifecycle_padding[0],
                hold_after=lifecycle_padding[1],
            )
            effect_visibility_init_calls.extend(initialize_roots)
            effect_visibility_show_calls.extend(show_roots)
            effect_visibility_hide_calls.extend(hide_roots)
        if effect_call:
            effect_calls.append(effect_call)
        if plugin_script:
            plugin_scripts.append(plugin_script)
        effect_markup_parts.append(effect_markup)
        track_markup_parts.append(track_markup)
        three_markup_parts.append(three_markup)
        if three_importmap:
            three_importmaps.append(three_importmap)
        if three_scene_script:
            three_scene_scripts.append(three_scene_script)
        matte_markup_parts.append(matte_markup)
        caption_markup_parts.append(caption_markup)
        cards_markup_parts.append(cards_markup)
        notifications_markup_parts.append(notifications_markup)
        css3d_markup_parts.append(css3d_markup)
        headline_markup_parts.append(headline_markup)
        orbit_markup_parts.append(orbit_markup)
        timelapse_markup_parts.append(timelapse_markup)
        letter_title_markup_parts.append(letter_title_markup)
        title_zoom_markup_parts.append(title_zoom_markup)
        video_stage_overlay_parts.append(video_stage_overlay)

    label_element = ""
    label_animation = ""
    if generic_labels:
        label_spans = "".join(
            f'<span id="cf-test-label-{item["index"]}">{html.escape(item["text"])}</span>'
            for item in generic_labels
        )
        label_element = f'<div id="test-label">{label_spans}</div>'
        label_calls = []
        for item in generic_labels:
            selector = f"#cf-test-label-{item['index']}"
            label_calls.append(
                f"timeline.fromTo('{selector}', {{ autoAlpha: 0, y: -14 }}, "
                f"{{ autoAlpha: 1, y: 0, duration: 0.2, ease: 'power2.out' }}, {number(item['start'])});"
            )
            label_calls.append(
                f"timeline.to('{selector}', {{ autoAlpha: 0, duration: 0.18, ease: 'none' }}, {number(item['end'])});"
            )
        label_animation = "\n".join(label_calls)
    sequence_reset_calls = []
    for window in job.get("sequenceWindows", []):
        sequence_reset_calls.append(
            "timeline.set('#video-stage', { x: 0, y: 0, "
            f"width: {int(profile['width'])}, height: {int(profile['height'])}, "
            "scale: 1, scaleX: 1, scaleY: 1, rotation: 0, xPercent: 0, yPercent: 0, "
            "borderRadius: 0, filter: 'none', autoAlpha: 1, "
            f"transformOrigin: '50% 50%' }}, {number(float(window['start']))});"
        )
    sequence_root_class_sync_calls: list[str] = []
    if sequence_windows_by_id:
        all_sequence_root_classes = sorted({
            class_name
            for class_names in sequence_root_classes_by_signature.values()
            for class_name in class_names
        })
        if all_sequence_root_classes:
            class_windows = [
                {
                    "start": float(window["start"]),
                    "end": float(window["start"]) + float(window["duration"]),
                    "classes": sorted(sequence_root_classes_by_signature.get(signature_id, set())),
                }
                for signature_id, window in sequence_windows_by_id.items()
            ]
            sequence_root_class_sync_calls.append(
                "(() => {\n"
                "  const root = document.getElementById('root');\n"
                f"  const managed = {json.dumps(all_sequence_root_classes, ensure_ascii=False)};\n"
                f"  const windows = {json.dumps(class_windows, ensure_ascii=False, separators=(',', ':'))};\n"
                "  const sync = () => {\n"
                "    const now = timeline.time();\n"
                "    root.classList.remove(...managed);\n"
                "    const active = windows.find((window) => now >= window.start - 1e-6 && now < window.end - 1e-6);\n"
                "    if (active?.classes.length) root.classList.add(...active.classes);\n"
                "  };\n"
                "  timeline.eventCallback('onUpdate', sync);\n"
                "  sync();\n"
                "})();"
            )
    effect_script = "\n".join(
        effect_visibility_init_calls
        + sequence_reset_calls
        + effect_visibility_show_calls
        + effect_calls
        + sequence_root_class_sync_calls
        + effect_visibility_hide_calls
        + ([label_animation] if label_animation else [])
    ) + "\nwindow.__timelines = window.__timelines || {}; window.__timelines.main = timeline;"
    plugin_script = "".join(plugin_scripts)
    effect_markup = "".join(effect_markup_parts)
    track_markup = "".join(track_markup_parts)
    three_markup = "".join(three_markup_parts)
    three_importmap = "".join(dict.fromkeys(three_importmaps))
    three_scene_script = "".join(three_scene_scripts)
    matte_markup = "".join(matte_markup_parts)
    caption_markup = "".join(caption_markup_parts)
    cards_markup = "".join(cards_markup_parts)
    notifications_markup = "".join(notifications_markup_parts)
    css3d_markup = "".join(css3d_markup_parts)
    headline_markup = "".join(headline_markup_parts)
    orbit_markup = "".join(orbit_markup_parts)
    timelapse_markup = "".join(timelapse_markup_parts)
    letter_title_markup = "".join(letter_title_markup_parts)
    title_zoom_markup = "".join(title_zoom_markup_parts)
    video_stage_overlays = "".join(video_stage_overlay_parts)

    video_stage_style = ""
    if any(effect_uses_subject_matte(effect) for effect in effects):
        video_stage_style = 'style="z-index:1"'
    if any(effect.get("id") == "subject-background-reveal" for effect in effects):
        video_stage_style = 'style="z-index:1;filter:brightness(.88) saturate(.68) contrast(1.12)"'
    if any(effect.get("id") == "css-3d-card" and isinstance(effect.get("content"), dict) and effect["content"].get("mode") == "full-frame-glass-slab" for effect in effects):
        video_stage_style = 'style="z-index:1"'

    replacements = {
        "__WIDTH__": str(int(profile["width"])),
        "__HEIGHT__": str(int(profile["height"])),
        "__DURATION__": number(clip["duration"]),
        "__SOURCE_START__": number(clip["sourceStart"]),
        "__VIDEO_SRC__": video_source,
        "__VIDEO_MEDIA_START__": number(video_media_start),
        "__VIDEO_STAGE_LAYER__": video_stage_style,
        "__VIDEO_STAGE_OVERLAYS__": video_stage_overlays,
        "__LABEL_ELEMENT__": label_element,
        "__PLUGIN_SCRIPT__": plugin_script,
        "__EFFECT_MARKUP__": effect_markup + matte_markup,
        "__TRACK_MARKUP__": track_markup,
        "__THREE_MARKUP__": three_markup,
        "__CAPTION_MARKUP__": caption_markup,
        "__CARDS_MARKUP__": cards_markup,
        "__NOTIFICATIONS_MARKUP__": notifications_markup,
        "__CSS3D_MARKUP__": css3d_markup,
        "__HEADLINE_MARKUP__": headline_markup,
        "__ORBIT_MARKUP__": orbit_markup,
        "__TIMELAPSE_MARKUP__": timelapse_markup,
        "__LETTER_TITLE_MARKUP__": letter_title_markup,
        "__TITLE_ZOOM_MARKUP__": title_zoom_markup,
        "__THREE_IMPORTMAP__": three_importmap,
        "__THREE_SCENE_SCRIPT__": three_scene_script,
        "__EFFECT_SCRIPT__": effect_script,
    }
    markup = TEMPLATE.read_text(encoding="utf-8")
    for key, value in replacements.items():
        markup = markup.replace(key, value)
    markup = add_instance_css_rules(markup, instance_css_mappings)
    if re.search(r"__[A-Z_]+__", markup):
        raise ValueError("A composição contém um marcador de template não resolvido.")
    if mode == "final":
        assert_no_visible_brand_or_test_label(markup)
    index = composition / "index.html"
    index.write_text(markup, encoding="utf-8")
    write_json(version_dir / "job.json", job)
    return composition


class TrackingFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class PlaneTrackingFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class HandTrackingFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class DepthPreparationFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class DepthPhotoParallaxFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class PhysicsSceneFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


class MattePreparationFailure(RuntimeError):
    def __init__(self, message: str, summary: dict[str, Any]):
        super().__init__(message)
        self.summary = summary


def _matte_stream(path: Path) -> dict[str, Any]:
    process = run_command([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:stream_tags=alpha_mode",
        "-of", "json", str(path),
    ])
    if process.returncode:
        raise RuntimeError(f"FFprobe não validou o recorte {path}: {process.stdout[-1000:]}")
    streams = json.loads(process.stdout).get("streams", [])
    if not streams:
        raise RuntimeError(f"O arquivo não contém stream de vídeo: {path}")
    return streams[0]


def _validate_matte_pair(camera: Path, alpha: Path) -> dict[str, Any]:
    source_stream = _matte_stream(camera)
    alpha_stream = _matte_stream(alpha)
    for key in ("width", "height", "r_frame_rate", "nb_read_frames"):
        if source_stream.get(key) != alpha_stream.get(key):
            raise RuntimeError(f"O recorte alfa diverge da fonte em {key}.")
    alpha_mode = next((value for key, value in alpha_stream.get("tags", {}).items() if key.lower() == "alpha_mode"), None)
    if alpha_mode != "1":
        raise RuntimeError("FFprobe não encontrou o canal alfa no vídeo do sujeito.")
    decode = run_command([
        "ffmpeg", "-v", "error", "-xerror", "-c:v", "libvpx-vp9", "-i", str(alpha),
        "-vf", "alphaextract", "-f", "null", "-",
    ])
    if decode.returncode:
        raise RuntimeError(f"O canal alfa não decodificou integralmente: {decode.stdout[-1000:]}")
    return {
        "width": int(alpha_stream["width"]), "height": int(alpha_stream["height"]),
        "frameRate": alpha_stream["r_frame_rate"], "frames": int(alpha_stream["nb_read_frames"]),
        "alphaMode": alpha_mode, "alphaDecodeExit": decode.returncode,
    }


def _validate_matte_mask(camera: Path, matte: Path) -> dict[str, Any]:
    source_stream = _matte_stream(camera)
    matte_stream = _matte_stream(matte)
    for key in ("width", "height", "r_frame_rate", "nb_read_frames"):
        if source_stream.get(key) != matte_stream.get(key):
            raise RuntimeError(f"O mapa de matte diverge da fonte em {key}.")
    decode = run_command(["ffmpeg", "-v", "error", "-xerror", "-i", str(matte), "-f", "null", "-"])
    if decode.returncode:
        raise RuntimeError(f"O mapa de matte não decodificou integralmente: {decode.stdout[-1000:]}")
    return {
        "width": int(matte_stream["width"]), "height": int(matte_stream["height"]),
        "frameRate": matte_stream["r_frame_rate"], "frames": int(matte_stream["nb_read_frames"]),
        "decodeExit": decode.returncode,
    }


def prepare_subject_matte(project: Path, job: dict[str, Any]) -> dict[str, Any]:
    """Extract and cache an Heditor selfie matte for a single job segment."""
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    fps = int(job["profile"]["fps"])
    prerequisites = (HEDITOR_MATTE_SCRIPT, HEDITOR_MATTE_SOURCE / "skills/heditor/scripts/reelkit/layers.py",
                     HEDITOR_MATTE_HOME, HEDITOR_MATTE_MODEL, ROOT / ".venv/Scripts/python.exe")
    missing = [str(path) for path in prerequisites if not path.exists()]
    if missing:
        summary = {"status": "blocked", "stage": "preflight", "missing": missing, "attempts": [], "maxAttempts": 3}
        write_json(project / "analysis/matte-summary.json", summary)
        raise MattePreparationFailure("O Heditor matte requer arquivos locais ausentes; veja analysis/matte-summary.json.", summary)

    identity = {
        "sourceSha256": sha256(source), "sourceStart": float(clip["sourceStart"]),
        "duration": float(clip["duration"]), "fps": fps,
        "modelSha256": sha256(HEDITOR_MATTE_MODEL), "matteScriptSha256": sha256(HEDITOR_MATTE_SCRIPT),
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]
    cache_dir = project / "analysis/matte" / fingerprint
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_summary_path = cache_dir / "summary.json"
    if cached_summary_path.is_file():
        try:
            cached = read_json(cached_summary_path)
            camera, alpha = Path(cached["camera"]), Path(cached["alpha"])
            matte = Path(cached.get("mask", alpha.with_name("matte-person.mp4")))
            if cached.get("status") == "passed" and camera.is_file() and alpha.is_file():
                technical = _validate_matte_pair(camera, alpha)
                matte_technical = _validate_matte_mask(camera, matte)
                cached["technical"] = technical
                cached["mask"] = str(matte)
                cached["maskTechnical"] = matte_technical
                cached["reused"] = True
                write_json(project / "analysis/matte-summary.json", cached)
                return {"summary": cached, "alpha": alpha, "mask": matte}
        except (KeyError, OSError, TypeError, ValueError, RuntimeError, json.JSONDecodeError):
            pass

    attempts: list[dict[str, Any]] = []
    for attempt_number in range(1, 4):
        attempt_dir = cache_dir / f"attempt-{attempt_number}"
        attempt_report_path = attempt_dir / "attempt-summary.json"
        if attempt_dir.exists():
            try:
                previous = read_json(attempt_report_path)
                if previous.get("status") == "passed":
                    camera, alpha = Path(previous["camera"]), Path(previous["alpha"])
                    matte = Path(previous.get("mask", alpha.with_name("matte-person.mp4")))
                    if not camera.is_file() or not alpha.is_file():
                        raise FileNotFoundError("A tentativa aprovada não contém seus arquivos de câmera/alfa.")
                    technical = _validate_matte_pair(camera, alpha)
                    matte_technical = _validate_matte_mask(camera, matte)
                    summary = {"status": "passed", "fingerprint": fingerprint, "identity": identity,
                               "attempts": attempts + [{"attempt": attempt_number, "status": "passed", "reused": True}],
                               "maxAttempts": 3, "camera": str(camera), "alpha": str(alpha), "mask": str(matte),
                               "technical": technical, "maskTechnical": matte_technical}
                    write_json(attempt_report_path, {**previous, "mask": str(matte), "technical": technical,
                                                     "maskTechnical": matte_technical})
                    write_json(cached_summary_path, summary)
                    write_json(project / "analysis/matte-summary.json", summary)
                    return {"summary": summary, "alpha": alpha, "mask": matte}
                attempts.append({
                    "attempt": attempt_number, "status": str(previous.get("status", "incomplete")),
                    "stage": previous.get("stage"), "error": previous.get("error"), "reused": True,
                })
            except (OSError, KeyError, TypeError, ValueError, RuntimeError, json.JSONDecodeError) as error:
                attempts.append({
                    "attempt": attempt_number, "status": "incomplete", "reused": True,
                    "error": f"Pasta de tentativa existente sem relatório completo: {error}",
                })
            continue

        attempt_dir.mkdir(parents=True)
        segment = attempt_dir / "source-segment.mp4"
        trim_log = attempt_dir / "segment.log"
        try:
            trim = run_command([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", number(clip["sourceStart"]),
                "-i", str(source), "-t", number(clip["duration"]), "-map", "0:v:0", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-r", str(fps), "-g", str(fps), "-keyint_min", str(fps), "-sc_threshold", "0", str(segment),
            ])
            trim_log.write_text(trim.stdout, encoding="utf-8")
            if trim.returncode or not segment.is_file():
                raise RuntimeError(f"FFmpeg não preparou o trecho (exit {trim.returncode}).")
            process = run_command([
                "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HEDITOR_MATTE_SCRIPT),
                "-Source", str(segment), "-WorkDir", str(attempt_dir),
                "-PythonPath", str(ROOT / ".venv/Scripts/python.exe"),
                "-HeditorSource", str(HEDITOR_MATTE_SOURCE), "-HeditorHome", str(HEDITOR_MATTE_HOME),
            ])
            command_log = attempt_dir / "heditor-command.log"
            command_log.write_text(process.stdout, encoding="utf-8")
            camera = attempt_dir / "composition/assets/camera-hd.mp4"
            alpha = attempt_dir / "composition/assets/camera-alpha.webm"
            matte = attempt_dir / "composition/assets/matte-person.mp4"
            if process.returncode or not camera.is_file() or not alpha.is_file() or not matte.is_file():
                raise RuntimeError(f"Heditor matte ou mapa de cinza falhou (exit {process.returncode}); consulte {command_log}.")
            technical = _validate_matte_pair(camera, alpha)
            matte_technical = _validate_matte_mask(camera, matte)
            attempt_summary = {
                "attempt": attempt_number, "status": "passed", "reused": False,
                "camera": str(camera), "alpha": str(alpha), "mask": str(matte), "trimLog": str(trim_log),
                "commandLog": str(command_log), "technical": technical, "maskTechnical": matte_technical,
            }
            write_json(attempt_report_path, attempt_summary)
            summary = {
                "status": "passed", "fingerprint": fingerprint, "identity": identity,
                "attempts": attempts + [{"attempt": attempt_number, "status": "passed", "reused": False}],
                "maxAttempts": 3, "camera": str(camera), "alpha": str(alpha), "mask": str(matte),
                "technical": technical, "maskTechnical": matte_technical,
                "modelBytes": HEDITOR_MATTE_MODEL.stat().st_size,
            }
            write_json(cached_summary_path, summary)
            write_json(project / "analysis/matte-summary.json", summary)
            return {"summary": summary, "alpha": alpha, "mask": matte}
        except Exception as error:
            failure = {
                "attempt": attempt_number, "status": "failed", "stage": "matte-preparation",
                "error": str(error), "trimLog": str(trim_log),
            }
            if attempt_dir.exists():
                write_json(attempt_report_path, failure)
            attempts.append(failure)

    summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
               "attempts": attempts, "maxAttempts": 3, "cacheDirectory": str(cache_dir)}
    write_json(cached_summary_path, summary)
    write_json(project / "analysis/matte-summary.json", summary)
    raise MattePreparationFailure("O Heditor matte não passou após até três tentativas; veja o relatório salvo.", summary)


def prepare_physics_scene(project: Path, job: dict[str, Any]) -> dict[str, Any]:
    """Copy the bundled, validated 4.5-second physics sample into the job cache."""
    scene_root = ROOT / "effects/physics/multibody-9-body"
    manifest_path = scene_root / "scene-manifest.json"
    clip = job["sourceSegment"]
    scene_id = job["effects"][0].get("sceneId")
    if not manifest_path.is_file():
        summary = {"status": "blocked", "sceneId": scene_id, "reason": "Manifesto da cena física incluída não encontrado."}
        raise PhysicsSceneFailure(summary["reason"], summary)
    manifest = read_json(manifest_path)
    runtime = manifest.get("runtime", {})
    scene_duration = float(runtime.get("durationSeconds", 0))
    assets = scene_root / "assets"
    if (manifest.get("status") != "approved-sample"
            or manifest.get("sceneId") != "multibody-9-body"
            or (scene_id and scene_id != manifest.get("sceneId"))
            or manifest.get("deterministicTracksMatch") is not True
            or int(runtime.get("bodyCount", 0)) != 9
            or abs(float(clip["duration"]) - scene_duration) > 0.12):
        summary = {
            "status": "blocked", "sceneId": scene_id,
            "reason": "A cena física empacotada é uma amostra de 4,5 s com nove corpos; o job não corresponde a esse contrato.",
            "expectedScene": manifest.get("sceneId"), "expectedDuration": scene_duration,
            "actualDuration": clip.get("duration"),
        }
        raise PhysicsSceneFailure(summary["reason"], summary)

    for name, expected in manifest.get("assets", {}).items():
        source_asset = assets / name
        if (not source_asset.is_file() or source_asset.stat().st_size != int(expected.get("bytes", -1))
                or sha256(source_asset) != expected.get("sha256")):
            summary = {"status": "failed", "sceneId": manifest["sceneId"],
                       "reason": f"Asset da cena física ausente ou divergente: {name}"}
            raise PhysicsSceneFailure(summary["reason"], summary)

    fingerprint = hashlib.sha256(json.dumps(manifest.get("assets", {}), sort_keys=True).encode("utf-8")).hexdigest()[:16]
    cache_dir = project / "analysis/three-scenes" / fingerprint
    cache_dir.mkdir(parents=True, exist_ok=True)
    for name in manifest.get("assets", {}):
        source_asset = assets / name
        local_asset = cache_dir / name
        if not local_asset.is_file() or sha256(local_asset) != manifest["assets"][name]["sha256"]:
            shutil.copy2(source_asset, local_asset)
    bake_hash = sha256(cache_dir / "physics-multibody.js")
    summary = {
        "status": "passed", "sceneId": manifest["sceneId"], "scene": manifest["description"],
        "sourceStart": clip["sourceStart"], "duration": clip["duration"], "fps": runtime["fps"],
        "frames": runtime["frames"], "substeps": runtime["substeps"], "bodyCount": runtime["bodyCount"],
        "deterministicTracksMatch": manifest["deterministicTracksMatch"],
        "rapier": runtime["rapier"], "three": runtime["three"], "bakeSha256": bake_hash,
        "sourceEvidence": "effects/physics/multibody-9-body/scene-manifest.json", "cacheDirectory": str(cache_dir),
    }
    write_json(cache_dir / "scene-summary.json", summary)
    write_json(project / "analysis/three-scene-summary.json", summary)
    return {"summary": summary, "assets": cache_dir}


def prepare_threejs_product_scene(project: Path) -> dict[str, Any]:
    """Stage the pinned local Three.js runtime for the procedural product scene."""
    source = ROOT / "vendor/threejs-r181"
    manifest_path = source / "runtime-manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("Manifesto do runtime Three.js 0.181.2 não encontrado.")
    manifest = read_json(manifest_path)
    if manifest.get("version") != "0.181.2" or manifest.get("license") != "MIT":
        raise RuntimeError("O runtime da cena de produto precisa ser Three.js 0.181.2 sob licença MIT.")
    assets_manifest = manifest.get("files")
    required = {"three.module.min.js", "three.core.min.js", "three-LICENSE.txt"}
    if not isinstance(assets_manifest, dict) or not required.issubset(assets_manifest):
        raise RuntimeError("Manifesto do runtime Three.js incompleto.")
    for name in required:
        path = source / name
        expected = assets_manifest[name]
        if (not path.is_file() or path.stat().st_size != int(expected.get("bytes", -1))
                or sha256(path) != expected.get("sha256")):
            raise RuntimeError(f"Asset Three.js ausente ou divergente: {name}")
    fingerprint = hashlib.sha256(json.dumps(assets_manifest, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    cache_dir = project / "analysis/threejs-product" / fingerprint
    cache_dir.mkdir(parents=True, exist_ok=True)
    for name in required:
        source_asset = source / name
        local_asset = cache_dir / name
        if not local_asset.is_file() or sha256(local_asset) != assets_manifest[name]["sha256"]:
            shutil.copy2(source_asset, local_asset)
    shutil.copy2(manifest_path, cache_dir / "runtime-manifest.json")
    summary = {
        "status": "passed", "sceneId": "modular-camera", "scene": "procedural modular camera with subject occlusion",
        "three": manifest["version"], "license": manifest["license"],
        "assets": assets_manifest, "cacheDirectory": str(cache_dir),
    }
    write_json(cache_dir / "scene-summary.json", summary)
    write_json(project / "analysis/threejs-product-summary.json", summary)
    return {"summary": summary, "assets": cache_dir}


def prepare_depth_look(project: Path, job: dict[str, Any]) -> dict[str, Any]:
    """Reuse a matching reviewed depth render or prepare one with local cached tooling/model."""
    effect = job["effects"][0]
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    sample_fps = float(effect.get("sampleFps", 2))
    source_hash = sha256(source)
    identity = {"sourceSha256": source_hash, "sourceStart": float(clip["sourceStart"]),
                "duration": float(clip["duration"]), "sampleFps": sample_fps, "look": effect.get("look", "fog-v2")}
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
    cached_video: Path | None = None
    cached_report: dict[str, Any] | None = None
    cached_look_report: dict[str, Any] | None = None
    reused_reviewed_render = False
    for look_report_path in (ROOT / "work/heditor-capacidades").rglob("depth-look-v02-report.json"):
        if effect.get("look", "fog-v2") == "depth-sequence-v1":
            break
        report_path = look_report_path.parent / "report.json"
        if not report_path.is_file():
            continue
        try:
            candidate = read_json(report_path)
            candidate_look = read_json(look_report_path)
            candidate_source = candidate.get("source", {})
            candidate_sampling = candidate.get("sampling", {}).get("sampleFps")
            # The first V02 proof predates sampling metadata but its exact 2 fps is recorded in docs/configuracao.md.
            sampling_matches = candidate_sampling is not None and abs(float(candidate_sampling) - sample_fps) < 1e-6
            if candidate_sampling is None and abs(sample_fps - 2.0) < 1e-6 and "--sample-fps 2" in (ROOT / "docs/configuracao.md").read_text(encoding="utf-8"):
                sampling_matches = True
            if (candidate.get("status") == "passed" and candidate_look.get("status") == "passed"
                    and candidate_source.get("sha256") == source_hash
                    and abs(float(candidate_source.get("sourceStart", -1)) - float(clip["sourceStart"])) < 1e-6
                    and abs(float(candidate_source.get("duration", -1)) - float(clip["duration"])) < 1e-6
                    and sampling_matches):
                candidate_video = Path(candidate_look["output"]["fogVideo"])
                if candidate_video.is_file():
                    cached_video, cached_report, cached_look_report = candidate_video, candidate, candidate_look
                    reused_reviewed_render = True
                    break
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue

    if effect.get("look", "fog-v2") == "depth-sequence-v1":
        bundled_model = HEDITOR_MATTE_HOME / "assets/models/depth_anything_v2_small.onnx"
        model_candidates = [bundled_model, *sorted((ROOT / "work/heditor-capacidades").glob("*/runtime/assets/models/depth_anything_v2_small.onnx"))]
        model_source = next((path for path in model_candidates if path.is_file() and path.stat().st_size > 1_000_000), None)
        work_dir = ROOT / "work/heditor-capacidades/cineflux-depth-sequence" / fingerprint
        command = [
            sys.executable, str(ROOT / "scripts/cineflux-depth-sequence.py"),
            "--source", str(source), "--work-dir", str(work_dir),
            "--source-start", number(clip["sourceStart"]), "--duration", number(clip["duration"]),
            "--sample-fps", number(sample_fps),
        ]
        if model_source:
            command += ["--model-source", str(model_source)]
        sequence_process = run_command(command)
        log_path = project / "analysis/depth-sequence-attempt.log"
        log_path.write_text(sequence_process.stdout or "", encoding="utf-8")
        sequence_report_path = work_dir / "depth-sequence-report.json"
        if sequence_process.returncode != 0 or not sequence_report_path.is_file():
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-sequence", "exitCode": sequence_process.returncode,
                       "log": str(log_path), "attemptReport": str(sequence_report_path)}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("A sequência integrada de profundidade falhou; consulte o log e o relatório de tentativa.", summary)
        sequence_report = read_json(sequence_report_path)
        sequence_identity = sequence_report.get("identity", {})
        if (sequence_report.get("status") != "passed"
                or any(sequence_identity.get(key) != identity.get(key)
                       for key in ("sourceSha256", "sourceStart", "duration", "sampleFps", "look"))):
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-sequence", "attemptReport": str(sequence_report_path),
                       "sequenceStatus": sequence_report.get("status")}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("O relatório da sequência diverge do job ou não foi aprovado.", summary)
        cached_report = sequence_report
        cached_look_report = sequence_report
        cached_video = Path(sequence_report["output"]["sequenceVideo"])
        reused_reviewed_render = bool(sequence_report.get("depthMap", {}).get("reused"))
    elif cached_video is None:
        bundled_model = HEDITOR_MATTE_HOME / "assets/models/depth_anything_v2_small.onnx"
        model_candidates = [bundled_model, *sorted((ROOT / "work/heditor-capacidades").glob("*/runtime/assets/models/depth_anything_v2_small.onnx"))]
        model_source = next((path for path in model_candidates if path.is_file() and path.stat().st_size > 1_000_000), None)
        work_dir = ROOT / "work/heditor-capacidades/cineflux-flow-depth" / fingerprint
        command = [
            sys.executable, str(ROOT / "scripts/cineflux-depth-map.py"),
            "--source", str(source), "--work-dir", str(work_dir),
            "--source-start", number(clip["sourceStart"]), "--duration", number(clip["duration"]),
            "--sample-fps", number(sample_fps),
        ]
        if model_source:
            command += ["--model-source", str(model_source)]
        map_process = run_command(command)
        log_path = project / "analysis/depth-map-attempt.log"
        log_path.write_text(map_process.stdout, encoding="utf-8")
        depth_report_path = work_dir / "report.json"
        if map_process.returncode != 0 or not depth_report_path.is_file():
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-map", "exitCode": map_process.returncode, "log": str(log_path),
                       "attemptReport": str(depth_report_path)}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("A geração do mapa falhou após as tentativas internas registradas pelo script.", summary)
        depth_report = read_json(depth_report_path)
        if depth_report.get("status") != "passed":
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-map", "attemptReport": str(depth_report_path), "mapStatus": depth_report.get("status")}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("A geração do mapa de profundidade não foi aprovada.", summary)
        look_process = run_command([sys.executable, str(ROOT / "scripts/cineflux-depth-look.py"), "--work-dir", str(work_dir)])
        look_log_path = project / "analysis/depth-look-attempt.log"
        look_log_path.write_text(look_process.stdout, encoding="utf-8")
        look_report_path = work_dir / "depth-look-v02-report.json"
        if look_process.returncode != 0 or not look_report_path.is_file():
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-look", "exitCode": look_process.returncode, "log": str(look_log_path),
                       "attemptReport": str(look_report_path)}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("A renderização do look V02 falhou após as tentativas registradas pelo script.", summary)
        look_report = read_json(look_report_path)
        if look_report.get("status") != "passed":
            summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                       "stage": "depth-look", "attemptReport": str(look_report_path)}
            write_json(project / "analysis/depth-summary.json", summary)
            raise DepthPreparationFailure("O look V02 não foi aprovado.", summary)
        cached_report, cached_look_report = depth_report, look_report
        cached_video = Path(look_report["output"]["fogVideo"])

    if not cached_video.is_file():
        raise DepthPreparationFailure("O vídeo cacheado do look de profundidade está ausente.", {
            "status": "failed", "fingerprint": fingerprint, "identity": identity, "sourceArtifact": str(cached_video),
        })
    probe = ffprobe(cached_video)
    video_stream = next((stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"), None)
    if (not video_stream or int(video_stream.get("width", 0)) != int(job["profile"]["width"])
            or int(video_stream.get("height", 0)) != int(job["profile"]["height"])
            or abs(duration_of(probe) - float(clip["duration"])) > 0.12):
        raise DepthPreparationFailure("O vídeo processado não corresponde às dimensões/duração do job.", {
            "status": "failed", "fingerprint": fingerprint, "identity": identity, "probe": probe,
        })
    model_hash = (cached_report or {}).get("modelSha256")
    summary = {
        "status": "passed", "fingerprint": fingerprint, "identity": identity,
        "modelSha256": model_hash, "modelBytes": (cached_report or {}).get("modelBytes"),
        "inferenceSeconds": (cached_report or {}).get("inferenceSeconds"),
        "lookAttempts": (cached_look_report or {}).get("attempts", []),
        "reusedReviewedRender": reused_reviewed_render,
        "sourceArtifact": str(cached_video), "probe": probe,
    }
    if effect.get("look", "fog-v2") == "depth-sequence-v1":
        sequence_report = cached_report or {}
        summary["depthSequence"] = sequence_report.get("components", {})
        summary["pointsPerFrame"] = sequence_report.get("components", {}).get("pointCloud", {}).get("pointsPerFrame")
        summary["reusedDepthMap"] = sequence_report.get("depthMap", {}).get("reused", False)
    artifact_dir = project / "analysis/depth" / fingerprint
    artifact_dir.mkdir(parents=True, exist_ok=True)
    local_video = artifact_dir / "depth-look.mp4"
    if not local_video.is_file():
        shutil.copy2(cached_video, local_video)
    summary["jobArtifact"] = str(local_video)
    write_json(artifact_dir / "depth-summary.json", summary)
    write_json(project / "analysis/depth-summary.json", summary)
    return {"summary": summary, "video": local_video}


def prepare_depth_photo_parallax(project: Path, job: dict[str, Any], effect: dict[str, Any]) -> dict[str, Any]:
    """Run Heditor still_layers locally with a pinned model and reusable outputs."""
    config = effect.get("config", {})
    assets = (project / "assets").resolve()
    image = (assets / str(config.get("stillImage", ""))).resolve()
    if not image.is_relative_to(assets) or not image.is_file():
        raise DepthPhotoParallaxFailure("A imagem para o parallax deve existir dentro de assets/ do job.", {
            "status": "failed", "stage": "source-image", "path": str(image),
        })
    depthkit_path = HEDITOR_MATTE_SOURCE / "skills/heditor/scripts/reelkit/depthkit.py"
    helper = ROOT / "scripts/cineflux-depth-photo-parallax.py"
    model_candidates = [HEDITOR_MATTE_HOME / "assets/models/depth_anything_v2_small.onnx"]
    model_candidates.extend((ROOT / "work/heditor-capacidades").rglob("depth_anything_v2_small.onnx"))
    model_source = next((path for path in model_candidates if path.is_file() and sha256(path) == HEDITOR_DEPTH_MODEL_SHA256), None)
    if model_source is None:
        raise DepthPhotoParallaxFailure("Modelo de profundidade local fixado por hash não encontrado; nenhum download foi iniciado.", {
            "status": "failed", "stage": "model", "expectedSha256": HEDITOR_DEPTH_MODEL_SHA256,
            "dependenciesInstalled": False,
        })
    model_home = model_source.parents[2]
    identity = {
        "imageSha256": sha256(image),
        "modelSha256": HEDITOR_DEPTH_MODEL_SHA256,
        "depthkitSha256": sha256(depthkit_path),
        "helperSha256": sha256(helper),
        "cut": float(config.get("cut", 0.52)),
        "soft": float(config.get("soft", 0.2)),
        "blur": float(config.get("blur", 6.0)),
        "size": int(config.get("modelSize", 518)),
        "quality": int(config.get("webpQuality", 88)),
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
    cache_root = project / "analysis/depth-photo-parallax" / fingerprint
    summary_path = cache_root / "summary.json"
    if summary_path.is_file():
        cached = read_json(summary_path)
        outputs = cached.get("outputs", {})
        paths = {key: Path(value.get("path", "")) for key, value in outputs.items() if isinstance(value, dict)}
        if cached.get("status") == "passed" and all(path.is_file() for path in paths.values()) and all(
                sha256(paths[key]) == outputs[key].get("sha256") for key in paths):
            cached["reused"] = True
            return {"summary": cached, "background": paths["background"],
                    "foreground": paths["foreground"], "depthMap": paths["depthMap"]}

    cache_root.mkdir(parents=True, exist_ok=True)
    prior_attempts = sorted(cache_root.glob("attempt-*"), key=lambda item: int(item.name.split("-")[-1]))
    attempt_number = len(prior_attempts) + 1
    if attempt_number > 5:
        raise DepthPhotoParallaxFailure("O limite de cinco tentativas do preparo do parallax foi atingido.", {
            "status": "failed", "fingerprint": fingerprint, "attemptsUsed": len(prior_attempts),
            "maxAttempts": 5, "identity": identity, "cacheDirectory": str(cache_root),
        })
    attempt_dir = cache_root / f"attempt-{attempt_number}"
    output_dir = attempt_dir / "layers"
    attempt_dir.mkdir(parents=True, exist_ok=False)
    command = [
        sys.executable, str(helper), "--image", str(image), "--output-dir", str(output_dir),
        "--model-home", str(model_home), "--cut", number(identity["cut"]),
        "--soft", number(identity["soft"]), "--blur", number(identity["blur"]),
        "--size", str(identity["size"]), "--quality", str(identity["quality"]),
    ]
    process = run_command(command)
    log_path = attempt_dir / "preparation.log"
    log_path.write_text(process.stdout or "", encoding="utf-8")
    helper_report_path = output_dir / "depth-photo-parallax-report.json"
    if process.returncode != 0 or not helper_report_path.is_file():
        summary = {
            "status": "failed", "fingerprint": fingerprint, "identity": identity,
            "stage": "heditor-still-layers", "attempt": attempt_number,
            "exitCode": process.returncode, "log": str(log_path),
            "helperReport": str(helper_report_path), "dependenciesInstalled": False,
        }
        write_json(attempt_dir / "summary.json", summary)
        raise DepthPhotoParallaxFailure("Heditor still_layers não preparou as camadas locais; consulte o relatório da tentativa.", summary)
    helper_report = read_json(helper_report_path)
    if (helper_report.get("status") != "passed"
            or helper_report.get("source", {}).get("sha256") != identity["imageSha256"]
            or helper_report.get("model", {}).get("sha256") != HEDITOR_DEPTH_MODEL_SHA256):
        summary = {
            "status": "failed", "fingerprint": fingerprint, "identity": identity,
            "stage": "report-validation", "attempt": attempt_number,
            "helperReport": str(helper_report_path), "dependenciesInstalled": False,
        }
        write_json(attempt_dir / "summary.json", summary)
        raise DepthPhotoParallaxFailure("O relatório/camadas do parallax divergem dos hashes fixados.", summary)

    outputs = helper_report.get("outputs", {})
    named_paths = {
        "background": Path(outputs.get("background", {}).get("path", "")),
        "foreground": Path(outputs.get("foreground", {}).get("path", "")),
        "depthMap": Path(outputs.get("depthMap", {}).get("path", "")),
    }
    if not all(path.is_file() and sha256(path) == outputs[key].get("sha256") for key, path in named_paths.items()):
        raise DepthPhotoParallaxFailure("Uma camada aprovada está ausente ou diverge do hash registrado.", {
            "status": "failed", "fingerprint": fingerprint, "identity": identity,
            "stage": "output-hash", "attempt": attempt_number, "helperReport": str(helper_report_path),
        })
    summary = {
        **helper_report,
        "fingerprint": fingerprint,
        "identity": identity,
        "attemptsUsed": attempt_number,
        "maxAttempts": 5,
        "attemptDirectory": str(attempt_dir),
        "modelHome": str(model_home),
        "reused": False,
    }
    write_json(summary_path, summary)
    write_json(project / "analysis/depth-photo-parallax-summary.json", summary)
    return {"summary": summary, **named_paths}


def prepare_rgb_edge_look(project: Path, job: dict[str, Any], matte_path: Path | None = None) -> dict[str, Any]:
    """Prepare/reuse Heditor's RGB Canny edge look for one full source segment."""
    effect = job["effects"][0]
    config = effect.get("config", {})
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    profile = job["profile"]
    keep_person = bool(config.get("keepPerson", False))
    if keep_person and (matte_path is None or not matte_path.is_file()):
        raise ValueError("rgb-edge-look.keepPerson requer o matte local preparado antes do processamento.")
    helper = ROOT / "scripts/cineflux-rgb-edge.py"
    implementation = HEDITOR_MATTE_SOURCE / "skills/heditor/scripts/reelkit/depthkit.py"
    identity = {
        "sourceSha256": sha256(source),
        "sourceStart": float(clip["sourceStart"]),
        "duration": float(clip["duration"]),
        "fps": int(profile["fps"]),
        "color": str(config.get("color", "#B46CFF")),
        "glow": float(config.get("glow", 3)),
        "dim": float(config.get("dim", 0.12)),
        "keepPerson": keep_person,
        "matteSha256": sha256(matte_path) if matte_path else None,
        "implementationSha256": sha256(implementation),
        "helperSha256": sha256(helper),
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]
    cache_dir = project / "analysis/rgb-edge" / fingerprint
    cache_dir.mkdir(parents=True, exist_ok=True)
    output = cache_dir / "rgb-edge-look.mp4"
    work_dir = cache_dir / "heditor-work"
    attempt_log = cache_dir / "attempt.log"
    helper_report = work_dir / "report.json"
    if output.is_file() and helper_report.is_file():
        try:
            cached = read_json(helper_report)
            if cached.get("status") == "passed" and cached.get("output", {}).get("sha256") == sha256(output):
                summary = {"status": "passed", "fingerprint": fingerprint, "identity": identity,
                           "implementation": cached.get("implementation"), "config": cached.get("config"),
                           "inputClip": cached.get("inputClip"), "output": cached.get("output"),
                           "matte": cached.get("matte"), "reused": True, "attempts": []}
                write_json(project / "analysis/rgb-edge-summary.json", summary)
                return {"summary": summary, "video": output}
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            pass

    command = [
        sys.executable, str(helper), "--source", str(source), "--work-dir", str(work_dir),
        "--output", str(output), "--source-start", number(clip["sourceStart"]),
        "--duration", number(clip["duration"]), "--fps", str(int(profile["fps"])),
        "--color", str(config.get("color", "#B46CFF")), "--glow", number(config.get("glow", 3)),
        "--dim", number(config.get("dim", 0.12)),
    ]
    if keep_person:
        command += ["--keep-person", "--matte", str(matte_path)]
    process = run_command(command)
    attempt_log.write_text(process.stdout or "", encoding="utf-8")
    if process.returncode != 0 or not helper_report.is_file() or not output.is_file():
        summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                   "stage": "rgb-edge-look", "exitCode": process.returncode, "log": str(attempt_log),
                   "attemptReport": str(helper_report)}
        write_json(project / "analysis/rgb-edge-summary.json", summary)
        raise RuntimeError("A preparação do contorno RGB falhou; consulte analysis/rgb-edge-summary.json e o log da tentativa.")
    prepared = read_json(helper_report)
    if prepared.get("status") != "passed" or prepared.get("output", {}).get("sha256") != sha256(output):
        summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                   "stage": "rgb-edge-look-validation", "attemptReport": str(helper_report),
                   "helperStatus": prepared.get("status")}
        write_json(project / "analysis/rgb-edge-summary.json", summary)
        raise RuntimeError("A validação técnica do contorno RGB não foi aprovada.")
    summary = {"status": "passed", "fingerprint": fingerprint, "identity": identity,
               "implementation": prepared.get("implementation"), "config": prepared.get("config"),
               "inputClip": prepared.get("inputClip"), "output": prepared.get("output"),
               "matte": prepared.get("matte"), "reused": False,
               "attempts": [{"attempt": 1, "status": "passed", "log": str(attempt_log)}]}
    write_json(cache_dir / "summary.json", summary)
    write_json(project / "analysis/rgb-edge-summary.json", summary)
    return {"summary": summary, "video": output}


def prepare_tracking(project: Path, job: dict[str, Any]) -> dict[str, Any]:
    """Generate or reuse a point track and map source pixels into the output stage."""
    effect = job["effects"][0]
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    profile = job["profile"]
    point = [float(effect["sourcePoint"]["x"]), float(effect["sourcePoint"]["y"])]
    analysis_fps = float(effect.get("analysisFps", 15))
    identity = {
        "sourceSha256": sha256(source),
        "sourceStart": float(clip["sourceStart"]),
        "duration": float(clip["duration"]),
        "point": point,
        "analysisFps": analysis_fps,
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
    cache_root = project / "analysis" / "tracking" / fingerprint
    cache_root.mkdir(parents=True, exist_ok=True)
    attempts: list[dict[str, Any]] = []
    accepted_report: dict[str, Any] | None = None
    accepted_track: dict[str, Any] | None = None
    accepted_attempt: Path | None = None

    for attempt_number in range(1, 4):
        attempt_dir = cache_root / f"attempt-{attempt_number}"
        report_path = attempt_dir / "report.json"
        track_path = attempt_dir / "qa/track.json"
        if attempt_dir.exists():
            if report_path.is_file() and track_path.is_file():
                cached_report = read_json(report_path)
                cached_track = read_json(track_path)
                if cached_report.get("status") == "passed" and cached_track.get("frames"):
                    accepted_report, accepted_track, accepted_attempt = cached_report, cached_track, attempt_dir
                    attempts.append({"attempt": attempt_number, "status": "passed", "reused": True})
                    break
                attempts.append({"attempt": attempt_number, "status": cached_report.get("status", "incomplete"), "reused": True})
            else:
                attempts.append({"attempt": attempt_number, "status": "incomplete", "reused": True})
            continue

        command = [
            sys.executable, str(ROOT / "scripts/cineflux-track.py"),
            "--source", str(source), "--work-dir", str(attempt_dir),
            "--source-start", number(clip["sourceStart"]), "--duration", number(clip["duration"]),
            "--fps", number(analysis_fps), "--point", f"{point[0]},{point[1]}",
        ]
        process = run_command(command)
        log_path = cache_root / "logs" / f"attempt-{attempt_number}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(process.stdout, encoding="utf-8")
        status = "failed"
        if report_path.is_file():
            try:
                candidate_report = read_json(report_path)
                candidate_track = read_json(track_path) if track_path.is_file() else {}
                status = str(candidate_report.get("status", "failed"))
                if process.returncode == 0 and status == "passed" and candidate_track.get("frames"):
                    accepted_report, accepted_track, accepted_attempt = candidate_report, candidate_track, attempt_dir
                    attempts.append({"attempt": attempt_number, "status": "passed", "reused": False, "log": str(log_path)})
                    break
            except (OSError, json.JSONDecodeError):
                status = "invalid-report"
        attempts.append({"attempt": attempt_number, "status": status, "exitCode": process.returncode, "log": str(log_path)})

    if accepted_report is None or accepted_track is None or accepted_attempt is None:
        summary = {
            "status": "failed", "fingerprint": fingerprint, "identity": identity,
            "attempts": attempts, "maxAttempts": 3, "cacheDirectory": str(cache_root),
        }
        write_json(cache_root / "summary.json", summary)
        raise TrackingFailure("O tracking não atingiu o critério de validade após até três tentativas.", summary)

    source_probe = ffprobe(source)
    source_video = next(item for item in source_probe["streams"] if item.get("codec_type") == "video")
    source_width, source_height = int(source_video["width"]), int(source_video["height"])
    target_width, target_height = int(profile["width"]), int(profile["height"])
    scale = max(target_width / source_width, target_height / source_height)
    crop_x = (source_width * scale - target_width) / 2
    crop_y = (source_height * scale - target_height) / 2
    composition_points: list[dict[str, Any]] = []
    valid_count = 0
    visible_count = 0
    for frame in accepted_track["frames"]:
        valid = bool(frame.get("ok", [False])[0])
        point_xy = frame.get("pts", [[None, None]])[0]
        x = y = None
        if valid and isinstance(point_xy, list) and len(point_xy) == 2:
            x = float(point_xy[0]) * scale - crop_x
            y = float(point_xy[1]) * scale - crop_y
            valid_count += 1
            if 0 <= x < target_width and 0 <= y < target_height:
                visible_count += 1
            else:
                valid = False
        composition_points.append({"time": float(frame.get("t", 0)), "valid": valid, "x": round(x, 3) if valid and x is not None else None,
                                   "y": round(y, 3) if valid and y is not None else None})
    total_count = len(composition_points)
    source_valid_percent = float(accepted_report["points"][0]["validPercent"])
    visible_percent = round(100 * visible_count / max(1, total_count), 2)
    if source_valid_percent < 90 or visible_percent < 90:
        summary = {
            "status": "needs-review", "fingerprint": fingerprint, "identity": identity,
            "sourceValidPercent": source_valid_percent, "stageVisiblePercent": visible_percent,
            "attempts": attempts, "trackReport": str(accepted_attempt / "report.json"),
        }
        write_json(cache_root / "summary.json", summary)
        raise TrackingFailure("A trajetória existe, mas não mantém o ponto válido/visível em 90% dos quadros.", summary)

    summary = {
        "status": "passed", "fingerprint": fingerprint, "identity": identity,
        "sourceValidPercent": source_valid_percent, "stageVisiblePercent": visible_percent,
        "validFrames": valid_count, "totalFrames": total_count, "attempts": attempts,
        "cacheDirectory": str(cache_root), "trackReport": str(accepted_attempt / "report.json"),
    }
    write_json(cache_root / "summary.json", summary)
    write_json(project / "analysis/tracking/latest-summary.json", summary)
    return {"summary": summary, "compositionPoints": composition_points}


def prepare_plane_tracking(project: Path, job: dict[str, Any], effect: dict[str, Any]) -> dict[str, Any]:
    """Track four source-space corners and create a per-sample Heditor plane transform."""
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    profile = job["profile"]
    effect_start = float(effect["timelineStart"])
    effect_duration = float(effect["duration"])
    clip_timeline_start = float(clip.get("timelineStart", 0))
    source_offset = effect_start - clip_timeline_start
    tracking_source_start = float(clip["sourceStart"]) + source_offset
    if source_offset < -1e-6 or effect_duration < 0.4 or source_offset + effect_duration > float(clip["duration"]) + 1e-6:
        raise PlaneTrackingFailure("A janela de tracking do plano precisa caber no trecho de origem.", {"status": "failed", "stage": "window-validation"})
    config = effect.get("config", {})
    tracking = config.get("tracking", {}) if isinstance(config, dict) else {}
    source_quad = [[float(point[0]), float(point[1])] for point in tracking.get("sourceQuad", [])]
    analysis_fps = float(tracking.get("analysisFps", 15))
    source_hash = sha256(source)
    source_probe = ffprobe(source)
    stream = next((item for item in source_probe.get("streams", []) if item.get("codec_type") == "video"), None)
    if stream is None:
        raise PlaneTrackingFailure("Não há stream de vídeo para rastrear o plano.", {"status": "failed", "stage": "probe"})
    source_size = (int(stream["width"]), int(stream["height"]))
    target_size = (int(profile["width"]), int(profile["height"]))
    reelkit = (ROOT / "vendor/heditor/skills/heditor/scripts/reelkit").resolve()
    implementation = reelkit / "depthkit.py"
    identity = {
        "sourceSha256": source_hash,
        "sourceStart": tracking_source_start,
        "duration": effect_duration,
        "sourceQuad": source_quad,
        "analysisFps": analysis_fps,
        "sourceSize": list(source_size),
        "targetSize": list(target_size),
        "heditorDepthkitSha256": sha256(implementation),
        "cinefluxFlowSha256": sha256(Path(__file__).resolve()),
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]
    cache_dir = project / "analysis" / "plane-tracking" / fingerprint
    cache_dir.mkdir(parents=True, exist_ok=True)

    prior_attempts = sorted(cache_dir.glob("attempt-*"), key=lambda item: int(item.name.split("-")[-1]))
    for prior in prior_attempts:
        report_path = prior / "report.json"
        track_path = prior / "track.json"
        if report_path.is_file() and track_path.is_file():
            try:
                report = read_json(report_path)
                track = read_json(track_path)
                if report.get("status") == "passed" and track.get("keyframes"):
                    summary = report["summary"]
                    summary["reused"] = True
                    return {"summary": summary, "keyframes": track["keyframes"]}
            except (OSError, KeyError, TypeError, json.JSONDecodeError):
                continue

    attempt_number = len(prior_attempts) + 1
    if attempt_number > 5:
        summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                   "attemptsUsed": len(prior_attempts), "maxAttempts": 5, "cacheDirectory": str(cache_dir)}
        raise PlaneTrackingFailure("O limite de cinco tentativas do tracking de plano foi atingido.", summary)

    attempt_dir = cache_dir / f"attempt-{attempt_number}"
    attempt_dir.mkdir(parents=True, exist_ok=False)
    report_path = attempt_dir / "report.json"
    track_path = attempt_dir / "track.json"
    tracker_work = attempt_dir / "tracker-work"
    tracker_source = tracker_work / "composition/assets/camera-hd.mp4"
    tracker_source.parent.mkdir(parents=True)
    shutil.copy2(source, tracker_source)
    try:
        if not implementation.is_file():
            raise FileNotFoundError(f"Heditor ReelKit ausente: {implementation}")
        added_path = str(reelkit) not in sys.path
        if added_path:
            sys.path.insert(0, str(reelkit))
        try:
            import depthkit as heditor_depthkit  # type: ignore[import-not-found]

            if Path(heditor_depthkit.__file__).resolve() != implementation:
                raise RuntimeError(f"depthkit importado de local inesperado: {heditor_depthkit.__file__}")
            raw_frames = heditor_depthkit.track_points(
                tracker_work, tracking_source_start, source_quad,
                t1=tracking_source_start + effect_duration,
                video="camera-hd.mp4", step=1 / analysis_fps, out=str(attempt_dir / "track-raw.json"),
            )
        finally:
            if added_path:
                sys.path.remove(str(reelkit))

        if len(raw_frames) > 1800:
            raise ValueError("plane-mapped-text tracking aceita até 1800 amostras por plano.")
        raw_frames = [frame for frame in raw_frames
                      if float(frame.get("t", tracking_source_start)) - tracking_source_start <= effect_duration + 1e-6]
        if not raw_frames:
            raise ValueError("O tracking do plano não retornou amostras dentro da janela configurada.")
        write_json(attempt_dir / "track-raw.json", raw_frames)

        def valid_stage_quad(points: list[list[float]]) -> bool:
            if len(points) != 4 or any(not (0 <= point[0] < target_size[0] and 0 <= point[1] < target_size[1]) for point in points):
                return False
            crosses = []
            for index in range(4):
                a, b, c = points[index], points[(index + 1) % 4], points[(index + 2) % 4]
                crosses.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
            area = abs(sum(points[index][0] * points[(index + 1) % 4][1] - points[(index + 1) % 4][0] * points[index][1] for index in range(4))) / 2
            return area >= 1000 and all(abs(value) >= 1 for value in crosses) and (all(value > 0 for value in crosses) or all(value < 0 for value in crosses))

        keyframes: list[dict[str, Any]] = []
        per_corner_valid = [0, 0, 0, 0]
        valid_frame_count = 0
        held_frames: list[int] = []
        last_transform: str | None = None
        first_centroid: tuple[float, float] | None = None
        max_centroid_displacement = 0.0
        max_corner_displacements = [0.0, 0.0, 0.0, 0.0]
        first_stage_quad: list[list[float]] | None = None
        for frame_index, frame in enumerate(raw_frames):
            raw_points = frame.get("pts", [])
            raw_ok = frame.get("ok", [])
            if len(raw_points) != 4 or len(raw_ok) != 4:
                raise ValueError(f"Quadro {frame_index} retornou quantidade de pontos/flags diferente de quatro.")
            corner_flags = [bool(value) for value in raw_ok]
            for point_index, is_valid in enumerate(corner_flags):
                per_corner_valid[point_index] += int(is_valid)
            stage_quad = [
                [round(float(value), 3) for value in heditor_depthkit.to_stage(
                    point, source_size, (0, 0, target_size[0], target_size[1]))]
                for point in raw_points
            ]
            frame_valid = all(corner_flags) and valid_stage_quad(stage_quad)
            time_value = round(max(0.0, float(frame.get("t", tracking_source_start)) - tracking_source_start), 4)
            if frame_valid:
                valid_frame_count += 1
                if first_stage_quad is None:
                    first_stage_quad = stage_quad
                    first_centroid = (sum(point[0] for point in stage_quad) / 4, sum(point[1] for point in stage_quad) / 4)
                centroid = (sum(point[0] for point in stage_quad) / 4, sum(point[1] for point in stage_quad) / 4)
                if first_centroid is not None:
                    max_centroid_displacement = max(max_centroid_displacement, math.hypot(centroid[0] - first_centroid[0], centroid[1] - first_centroid[1]))
                if first_stage_quad is not None:
                    for point_index in range(4):
                        max_corner_displacements[point_index] = max(max_corner_displacements[point_index], math.hypot(
                            stage_quad[point_index][0] - first_stage_quad[point_index][0],
                            stage_quad[point_index][1] - first_stage_quad[point_index][1],
                        ))
                matrix = heditor_plane_matrix3d(float(config.get("planeWidth", 360)), float(config.get("planeHeight", 210)), stage_quad)
                last_transform = matrix
                held = False
            else:
                held_frames.append(frame_index)
                if last_transform is None:
                    initial_quad = [[float(point[0]), float(point[1])] for point in source_quad]
                    initial_stage = [list(heditor_depthkit.to_stage(point, source_size, (0, 0, target_size[0], target_size[1]))) for point in initial_quad]
                    last_transform = heditor_plane_matrix3d(float(config.get("planeWidth", 360)), float(config.get("planeHeight", 210)), initial_stage)
                matrix = last_transform
                held = True
            keyframes.append({"time": time_value, "transform": matrix, "held": held,
                              "quad": stage_quad if frame_valid else None})

        total_frames = len(raw_frames)
        corner_percent = [round(100 * count / max(1, total_frames), 2) for count in per_corner_valid]
        valid_frame_percent = round(100 * valid_frame_count / max(1, total_frames), 2)
        max_hold_run = 0
        current_hold_run = 0
        for frame in keyframes:
            current_hold_run = current_hold_run + 1 if frame["held"] else 0
            max_hold_run = max(max_hold_run, current_hold_run)
        summary = {
            "status": "passed" if total_frames and valid_frame_percent >= 90 and min(corner_percent, default=0) >= 90 and max_hold_run <= 3 and max_centroid_displacement >= 5 else "needs-review",
            "fingerprint": fingerprint,
            "identity": identity,
            "tracker": "Heditor depthkit.track_points / OpenCV pyramidal Lucas-Kanade",
            "matrix": "Heditor depthkit.plane_matrix3d por quadro; pontos fonte convertidos por depthkit.to_stage",
            "attemptsUsed": attempt_number,
            "maxAttempts": 5,
            "frames": total_frames,
            "validFrames": valid_frame_count,
            "validFramePercent": valid_frame_percent,
            "validPercentByCorner": corner_percent,
            "heldFrames": held_frames,
            "maxConsecutiveHeldFrames": max_hold_run,
            "maxCentroidDisplacementStagePx": round(max_centroid_displacement, 2),
            "maxCornerDisplacementStagePx": [round(value, 2) for value in max_corner_displacements],
            "sourceMotionThresholdStagePx": 5,
            "dependencyInstalled": False,
            "trackFile": str(track_path),
            "cacheDirectory": str(cache_dir),
        }
        write_json(track_path, {"frames": raw_frames, "keyframes": keyframes})
        write_json(attempt_dir / "track-summary.json", summary)
        write_json(report_path, {"status": summary["status"], "summary": summary,
                                 "sourceCopy": {"path": str(tracker_source), "sha256": sha256(tracker_source)},
                                 "attempt": attempt_number})
        write_json(project / "analysis/plane-tracking/latest-summary.json", summary)
        if summary["status"] != "passed":
            raise PlaneTrackingFailure("O plano rastreado não atingiu os critérios de validade, estabilidade ou movimento.", summary)
        return {"summary": summary, "keyframes": keyframes}
    except PlaneTrackingFailure:
        raise
    except Exception as error:
        summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                   "attemptsUsed": attempt_number, "maxAttempts": 5,
                   "error": f"{type(error).__name__}: {error}", "cacheDirectory": str(cache_dir)}
        write_json(report_path, {"status": "failed", "summary": summary, "attempt": attempt_number})
        write_json(project / "analysis/plane-tracking/latest-summary.json", summary)
        raise PlaneTrackingFailure("A preparação do tracking de plano falhou.", summary) from error


def prepare_hand_tracking(project: Path, job: dict[str, Any], effect: dict[str, Any]) -> dict[str, Any]:
    """Prepare hand landmarks in output-stage coordinates using Heditor ReelKit."""
    source = timeline_source(project, job)
    clip = job["sourceSegment"]
    profile = job["profile"]
    tracking = effect.get("tracking", {})
    effect_start = float(effect["timelineStart"])
    effect_duration = float(effect["duration"])
    clip_timeline_start = float(clip.get("timelineStart", 0))
    source_offset = effect_start - clip_timeline_start
    tracking_source_start = float(clip["sourceStart"]) + source_offset
    if source_offset < -1e-6 or effect_duration < 0.4 or source_offset + effect_duration > float(clip["duration"]) + 1e-6:
        raise HandTrackingFailure("A janela do tracking de mãos precisa caber no trecho de origem.", {"status": "failed", "stage": "window-validation"})
    analysis_fps = float(tracking.get("analysisFps", 15))
    max_hands = int(tracking.get("maxHands", 2))
    selected_sides = list(tracking.get("sides", ["Left", "Right"]))
    min_score = float(tracking.get("minScore", 0.25))
    source_hash = sha256(source)
    source_probe = ffprobe(source)
    stream = next((item for item in source_probe.get("streams", []) if item.get("codec_type") == "video"), None)
    if stream is None:
        raise HandTrackingFailure("Não há stream de vídeo para rastrear as mãos.", {"status": "failed", "stage": "probe"})
    source_size = (int(stream["width"]), int(stream["height"]))
    target_size = (int(profile["width"]), int(profile["height"]))
    reelkit = (ROOT / "vendor/heditor/skills/heditor/scripts/reelkit").resolve()
    implementation = reelkit / "depthkit.py"
    imported_track: Path | None = None
    imported_track_hash: str | None = None
    configured_track = tracking.get("trackFile")
    if configured_track:
        imported_track = (project / str(configured_track)).resolve()
        if not imported_track.is_relative_to(project.resolve()) or not imported_track.is_file():
            raise HandTrackingFailure("O arquivo de landmarks precisa existir dentro dos assets/analysis do trabalho.", {"status": "failed", "stage": "track-file"})
        imported_track_hash = sha256(imported_track)
        expected_track_hash = tracking.get("trackSha256")
        if expected_track_hash and expected_track_hash != imported_track_hash:
            raise HandTrackingFailure("O hash do arquivo de landmarks diverge do registrado no job.", {"status": "failed", "stage": "track-hash"})

    heditor_home = Path(os.environ.get("HEDITOR_HOME", str(HEDITOR_MATTE_HOME))).expanduser().resolve()
    model_path = heditor_home / "assets/models/hand_landmarker.task"
    model_hash = sha256(model_path) if model_path.is_file() else tracking.get("modelSha256")
    declared_model_hash = tracking.get("modelSha256")
    if model_path.is_file() and declared_model_hash and declared_model_hash != model_hash:
        raise HandTrackingFailure("O hash declarado do modelo de mãos diverge do arquivo local.", {"status": "failed", "stage": "model-hash"})
    identity = {
        "sourceSha256": source_hash,
        "sourceStart": tracking_source_start,
        "duration": effect_duration,
        "analysisFps": analysis_fps,
        "maxHands": max_hands,
        "sides": selected_sides,
        "minScore": min_score,
        "sourceSize": list(source_size),
        "targetSize": list(target_size),
        "sourceTrackSha256": imported_track_hash,
        "handModelSha256": model_hash,
        "heditorDepthkitSha256": sha256(implementation),
        "cinefluxFlowSha256": sha256(Path(__file__).resolve()),
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]
    cache_root = project / "analysis/hand-tracking" / fingerprint
    cache_root.mkdir(parents=True, exist_ok=True)
    prepared_path = cache_root / "prepared.json"
    summary_path = cache_root / "summary.json"
    if prepared_path.is_file() and summary_path.is_file():
        cached = read_json(prepared_path)
        summary = read_json(summary_path)
        if summary.get("status") == "passed" and cached.get("frames"):
            summary["reused"] = True
            return {"summary": summary, "frames": cached["frames"]}

    prior_attempts = sorted(cache_root.glob("attempt-*"), key=lambda item: int(item.name.split("-")[-1]))
    attempt_number = len(prior_attempts) + 1
    if attempt_number > 5:
        summary = {"status": "failed", "fingerprint": fingerprint, "attemptsUsed": len(prior_attempts),
                   "maxAttempts": 5, "identity": identity, "cacheDirectory": str(cache_root)}
        raise HandTrackingFailure("O limite de cinco tentativas do tracking de mãos foi atingido.", summary)
    attempt_dir = cache_root / f"attempt-{attempt_number}"
    attempt_dir.mkdir(parents=True, exist_ok=False)
    try:
        if not implementation.is_file():
            raise FileNotFoundError(f"Heditor ReelKit ausente: {implementation}")
        if imported_track is not None:
            raw_frames = read_json(imported_track)
            if not isinstance(raw_frames, list):
                raise ValueError("O arquivo de landmarks do Heditor deve conter uma lista de amostras.")
            raw_track_source = {"kind": "imported-heditor-track", "path": str(imported_track),
                                "sha256": imported_track_hash, "modelSha256": model_hash}
        else:
            if not model_path.is_file() or model_hash != HEDITOR_HAND_MODEL_SHA256:
                raise FileNotFoundError(
                    "O modelo Heditor hand_landmarker.task não está instalado com o hash esperado. "
                    f"Esperado em {model_path} com SHA-256 {HEDITOR_HAND_MODEL_SHA256}."
                )
            if str(reelkit) not in sys.path:
                sys.path.insert(0, str(reelkit))
            os.environ["HEDITOR_HOME"] = str(heditor_home)
            import depthkit as heditor_depthkit  # type: ignore[import-not-found]
            if Path(heditor_depthkit.__file__).resolve() != implementation:
                raise RuntimeError(f"depthkit importado de local inesperado: {heditor_depthkit.__file__}")
            tracker_work = attempt_dir / "tracker-work"
            tracker_source = tracker_work / "composition/assets/source.mp4"
            tracker_source.parent.mkdir(parents=True)
            shutil.copy2(source, tracker_source)
            raw_frames = heditor_depthkit.track_hands(
                tracker_work, tracking_source_start, t1=tracking_source_start + effect_duration,
                video="source.mp4", step=1 / analysis_fps, max_hands=max_hands,
                out=str(attempt_dir / "track-raw.json"),
            )
            raw_track_source = {"kind": "heditor-track-hands", "implementation": str(implementation),
                                "modelPath": str(model_path), "modelSha256": model_hash}

        scale = max(target_size[0] / source_size[0], target_size[1] / source_size[1])
        offset_x = (target_size[0] - source_size[0] * scale) / 2
        offset_y = (target_size[1] - source_size[1] * scale) / 2

        def to_stage(point: list[float]) -> list[float]:
            return [round(float(point[0]) * scale + offset_x, 3), round(float(point[1]) * scale + offset_y, 3)]

        prepared_frames: list[dict[str, Any]] = []
        detected_by_side = {side: 0 for side in selected_sides}
        path_by_side = {side: 0.0 for side in selected_sides}
        previous_by_side: dict[str, list[float]] = {}
        for raw in raw_frames:
            absolute_time = float(raw.get("t", tracking_source_start))
            relative_time = absolute_time - tracking_source_start
            if relative_time < -1e-4 or relative_time > effect_duration + 1e-4:
                continue
            hands: list[dict[str, Any]] = []
            for hand in raw.get("hands", []):
                side = hand.get("side")
                if side not in selected_sides or float(hand.get("score", 0)) < min_score:
                    continue
                points = hand.get("pts")
                if not isinstance(points, list) or len(points) != 21:
                    raise ValueError(f"A amostra {absolute_time:.3f}s de {side} não contém os 21 landmarks esperados.")
                stage_points = [to_stage(point) for point in points]
                palm = to_stage(hand.get("palm", [0, 0]))
                hand_size = float(hand.get("size", 0)) * scale
                if not math.isfinite(hand_size) or hand_size <= 1:
                    continue
                if any(not (math.isfinite(x) and math.isfinite(y)) for x, y in stage_points):
                    raise ValueError(f"A amostra {absolute_time:.3f}s de {side} contém coordenadas inválidas.")
                detected_by_side[side] += 1
                if side in previous_by_side:
                    path_by_side[side] += math.hypot(palm[0] - previous_by_side[side][0], palm[1] - previous_by_side[side][1])
                previous_by_side[side] = palm
                hands.append({"side": side, "score": float(hand.get("score", 0)), "points": stage_points,
                              "palm": palm, "size": round(hand_size, 3)})
            prepared_frames.append({"time": round(max(0.0, relative_time), 4), "hands": hands})

        total = len(prepared_frames)
        frames_with_hands = sum(bool(frame["hands"]) for frame in prepared_frames)
        presence_percent = round(100 * frames_with_hands / max(1, total), 2)
        valid_side_frames = {side: count for side, count in detected_by_side.items()}
        total_hands = sum(detected_by_side.values())
        movement = max(path_by_side.values(), default=0.0)
        if total < 8 or presence_percent < 80 or movement < 10:
            summary = {"status": "needs-review", "fingerprint": fingerprint, "identity": identity,
                       "frames": total, "framesWithHands": frames_with_hands, "presencePercent": presence_percent,
                       "detectionsBySide": valid_side_frames, "pathLengthBySideStagePx": {key: round(value, 2) for key, value in path_by_side.items()},
                       "attemptsUsed": attempt_number, "maxAttempts": 5, "cacheDirectory": str(cache_root)}
            write_json(attempt_dir / "report.json", {"status": "needs-review", "summary": summary, "source": raw_track_source})
            write_json(summary_path, summary)
            raise HandTrackingFailure("O rastreamento de mãos não atingiu o critério mínimo de presença e movimento.", summary)
        summary = {
            "status": "passed", "fingerprint": fingerprint, "identity": identity,
            "tracker": "Heditor depthkit.track_hands / MediaPipe Hand Landmarker",
            "frames": total, "framesWithHands": frames_with_hands, "presencePercent": presence_percent,
            "detectionsBySide": valid_side_frames, "detectionsTotal": total_hands,
            "pathLengthBySideStagePx": {key: round(value, 2) for key, value in path_by_side.items()},
            "maxHands": max_hands, "analysisFps": analysis_fps, "attemptsUsed": attempt_number,
            "maxAttempts": 5, "sourceTrack": raw_track_source, "cacheDirectory": str(cache_root),
        }
        write_json(prepared_path, {"frames": prepared_frames})
        write_json(summary_path, summary)
        write_json(attempt_dir / "report.json", {"status": "passed", "summary": summary, "source": raw_track_source})
        write_json(project / "analysis/hand-tracking/latest-summary.json", summary)
        return {"summary": summary, "frames": prepared_frames}
    except HandTrackingFailure:
        raise
    except Exception as error:
        summary = {"status": "failed", "fingerprint": fingerprint, "identity": identity,
                   "attemptsUsed": attempt_number, "maxAttempts": 5,
                   "error": f"{type(error).__name__}: {error}", "cacheDirectory": str(cache_root)}
        write_json(attempt_dir / "report.json", {"status": "failed", "summary": summary})
        write_json(summary_path, summary)
        write_json(project / "analysis/hand-tracking/latest-summary.json", summary)
        raise HandTrackingFailure("A preparação do tracking de mãos falhou.", summary) from error


def hyperframes_env() -> tuple[list[str], dict[str, str]]:
    candidates: list[Path] = []
    configured_node = os.environ.get("CINEFLUX_NODE")
    if BUNDLED_NODE.is_file():
        candidates.append(BUNDLED_NODE)
    elif configured_node:
        candidates.append(Path(configured_node).expanduser())
    else:
        raise FileNotFoundError(
            f"Node do kit CineFlux não foi preparado: {BUNDLED_NODE}. "
            "Execute scripts/setup-cineflux.ps1; o script usa apenas runtimes locais do projeto."
        )
    compatible_nodes: list[tuple[tuple[int, int, int], Path]] = []
    configured_compatible: tuple[tuple[int, int, int], Path] | None = None
    observed_versions: list[str] = []
    seen_nodes: set[str] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            key = str(resolved).casefold()
            if key in seen_nodes or not resolved.is_file():
                continue
            seen_nodes.add(key)
            version_result = run_command([str(resolved), "--version"])
            version_match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", version_result.stdout.strip())
            if version_result.returncode or not version_match:
                observed_versions.append(f"{resolved}: não foi possível consultar a versão")
                continue
            version = tuple(int(part) for part in version_match.groups())
            version_text = ".".join(str(part) for part in version)
            observed_versions.append(f"{resolved}: {version_text}")
            if MIN_NODE_VERSION <= version < MAX_NODE_VERSION_EXCLUSIVE:
                compatible = (version, resolved)
                compatible_nodes.append(compatible)
                if configured_node and key == str(Path(configured_node).expanduser().resolve()).casefold():
                    configured_compatible = compatible
        except OSError as error:
            observed_versions.append(f"{candidate}: {error}")
    if not compatible_nodes:
        versions = "; ".join(observed_versions) if observed_versions else "nenhuma instalação encontrada"
        raise FileNotFoundError(
            "O CineFlux requer Node.js >= 22.19.0 e < 23.0.0; runtime configurado: "
            + versions + ". Execute scripts/setup-cineflux.ps1 ou corrija CINEFLUX_NODE."
        )
    # Use the explicitly configured or kit-pinned runtime; never silently fall back to PATH.
    _, node = configured_compatible or compatible_nodes[0]
    if not HYPERFRAMES_CLI.is_file() or not GSAP.is_file():
        raise FileNotFoundError(
            f"HyperFrames/GSAP locais não encontrados em {NODE_MODULES}; nenhuma instalação automática será feita."
        )
    env = os.environ.copy()
    env["HYPERFRAMES_CACHE_DIR"] = str(ROOT / "work/hyperframes-cache")
    env["PATH"] = str(node.parent) + os.pathsep + str(NODE_MODULES / ".bin") + os.pathsep + env.get("PATH", "")
    if not env.get("HYPERFRAMES_BROWSER_PATH"):
        browser_root = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell"
        if browser_root.exists():
            candidates = sorted(browser_root.glob("win64-*/chrome-headless-shell-win64/chrome-headless-shell.exe"))
            if candidates:
                env["HYPERFRAMES_BROWSER_PATH"] = str(candidates[-1])
    return [str(node), str(HYPERFRAMES_CLI)], env


HYPERFRAMES_TIMEOUT_SECONDS = {"lint": 120, "check": 180, "snapshot": 300, "render": 600}


def run_hyperframes(
    base: list[str], env: dict[str, str], composition: Path, command: list[str], log_path: Path,
    *, timeout_seconds: int | None = None,
) -> str:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    stage = command[0] if command else "unknown"
    timeout = timeout_seconds or HYPERFRAMES_TIMEOUT_SECONDS.get(stage, 300)
    argv = base + command
    metadata_path = log_path.with_name(log_path.name + ".run.json")
    started_at = utc_now()
    started_clock = time.monotonic()
    metadata: dict[str, Any] = {
        "stage": stage,
        "command": argv,
        "workingDirectory": str(composition),
        "outputLog": str(log_path),
        "startedAt": started_at,
        "timeoutSeconds": timeout,
        "status": "starting",
        "exitCode": None,
    }
    write_json(metadata_path, metadata)
    process = None

    def stop_process_tree() -> str:
        if process is None or process.poll() is not None:
            return ""
        termination_output = ""
        if os.name == "nt":
            try:
                stopped = subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", check=False, timeout=15,
                )
                termination_output = stopped.stdout[-2000:]
            except (OSError, subprocess.TimeoutExpired) as error:
                termination_output = f"taskkill falhou: {error}"
        if process.poll() is None:
            process.kill()
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            termination_output += "\nO processo não encerrou após kill()."
        return termination_output

    try:
        with log_path.open("w", encoding="utf-8", newline="") as output_log:
            process = subprocess.Popen(
                argv, cwd=str(composition), env=env, stdout=output_log, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
            metadata.update({"status": "running", "pid": process.pid})
            write_json(metadata_path, metadata)
            try:
                exit_code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired as error:
                metadata.update({"status": "timed_out", "timeoutDetectedAt": utc_now()})
                metadata["terminationOutput"] = stop_process_tree()
                exit_code = process.returncode
                metadata.update({
                    "finishedAt": utc_now(), "elapsedSeconds": round(time.monotonic() - started_clock, 3),
                    "exitCode": exit_code,
                })
                write_json(metadata_path, metadata)
                raise RuntimeError(
                    f"HyperFrames {stage} excedeu {timeout}s; código após encerramento: {exit_code}; "
                    f"saída: {log_path}; registro: {metadata_path}."
                ) from error

        metadata.update({
            "status": "passed" if exit_code == 0 else "failed",
            "finishedAt": utc_now(),
            "elapsedSeconds": round(time.monotonic() - started_clock, 3),
            "exitCode": exit_code,
        })
        write_json(metadata_path, metadata)
        if exit_code:
            raise RuntimeError(
                f"HyperFrames {stage} falhou ({exit_code}); saída: {log_path}; registro: {metadata_path}."
            )
        return log_path.read_text(encoding="utf-8", errors="replace")
    except Exception as error:
        if process is not None and process.poll() is None:
            metadata["terminationOutput"] = stop_process_tree()
        if metadata.get("status") != "timed_out":
            metadata.update({"status": "failed", "error": str(error)})
            if process is not None:
                metadata["exitCode"] = process.poll()
            metadata.update({
                "finishedAt": utc_now(), "elapsedSeconds": round(time.monotonic() - started_clock, 3),
            })
        write_json(metadata_path, metadata)
        raise


def parse_check(text: str) -> dict[str, Any]:
    match = re.search(r'(?s)\{\s*"ok"\s*:\s*(?:true|false).*', text)
    if not match:
        raise RuntimeError("hyperframes check não retornou o JSON de validação.")
    cleaned = re.sub(r"(?<![A-Za-z])(?:-?Infinity|NaN)(?![A-Za-z])", "null", match.group(0))
    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"JSON do HyperFrames inválido: {error}") from error
    if result.get("ok") is not True:
        raise RuntimeError(f"hyperframes check reprovou: {json.dumps(result, ensure_ascii=False)[:2500]}")
    return result


def measure_audio_sync(source: Path, output: Path, job: dict[str, Any], version_dir: Path) -> dict[str, Any]:
    import numpy as np

    clip = job["sourceSegment"]
    sample_rate = 4000
    with tempfile.TemporaryDirectory(prefix="audio-sync-", dir=version_dir) as temporary:
        temp = Path(temporary)
        expected_wav = temp / "source.wav"
        output_wav = temp / "output.wav"
        commands = [
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", number(clip["sourceStart"]), "-i", str(source), "-t", number(clip["duration"]), "-map", "0:a:0", "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(expected_wav)],
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(output), "-map", "0:a:0", "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(output_wav)],
        ]
        for command in commands:
            process = run_command(command)
            if process.returncode:
                raise RuntimeError(f"Falha ao extrair áudio para medição de sincronismo: {process.stdout[-1000:]}")
        def samples(path: Path) -> Any:
            with wave.open(str(path), "rb") as audio:
                frames = audio.readframes(audio.getnframes())
            return np.frombuffer(frames, dtype="<i2").astype(np.float64)
        reference = samples(expected_wav)
        rendered = samples(output_wav)

    if reference.size < sample_rate or rendered.size < sample_rate:
        return {"status": "inconclusive-short-audio", "sampleRate": sample_rate}
    reference -= reference.mean()
    rendered -= rendered.mean()
    if np.std(reference) < 1.0 or np.std(rendered) < 1.0:
        return {"status": "inconclusive-near-silence", "sampleRate": sample_rate}

    max_lag = min(int(sample_rate * 0.2), max(1, reference.size // 4))
    best = {"correlation": -1.0, "lagSamples": 0}
    for lag in range(-max_lag, max_lag + 1, 4):
        if lag >= 0:
            left, right = rendered[lag:], reference[: min(reference.size, rendered.size - lag)]
        else:
            left, right = rendered[: min(rendered.size, reference.size + lag)], reference[-lag:]
        count = min(left.size, right.size)
        if count < sample_rate:
            continue
        left, right = left[:count], right[:count]
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        score = float(np.dot(left, right) / denominator) if denominator else -1.0
        if score > best["correlation"]:
            best = {"correlation": score, "lagSamples": lag}
    lag_seconds = best["lagSamples"] / sample_rate
    result = {"status": "passed", "sampleRate": sample_rate, "correlation": round(best["correlation"], 5), "lagSeconds": round(lag_seconds, 4)}
    if abs(lag_seconds) > 0.08 or best["correlation"] < 0.15:
        result["status"] = "failed"
        raise RuntimeError(f"A correlação de áudio encontrou possível dessincronização: {result}")
    return result


def validate_output(path: Path, source: Path, job: dict[str, Any], source_has_audio: bool, version_dir: Path) -> dict[str, Any]:
    probe = ffprobe(path)
    streams = probe.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    profile = job["profile"]
    if not video or int(video.get("width", 0)) != int(profile["width"]) or int(video.get("height", 0)) != int(profile["height"]):
        raise RuntimeError("FFprobe não confirmou as dimensões do perfil de saída.")
    if source_has_audio and not audio:
        raise RuntimeError("A fonte contém áudio, mas a saída não preservou faixa de áudio.")
    target_duration = float(job["sourceSegment"]["duration"])
    actual_duration = duration_of(probe)
    if abs(actual_duration - target_duration) > 0.12:
        raise RuntimeError(f"Duração de saída {actual_duration:.3f}s difere do trecho {target_duration:.3f}s.")
    (version_dir / "output-probe.json").write_text(json.dumps(probe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    audio_sync = measure_audio_sync(source, path, job, version_dir) if source_has_audio else {"status": "source-has-no-audio"}
    decode = run_command(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"])
    (version_dir / "decode.log").write_text(decode.stdout, encoding="utf-8")
    if decode.returncode:
        raise RuntimeError(f"FFmpeg não decodificou o arquivo integralmente; ver {version_dir / 'decode.log'}.")
    return {"probe": probe, "audioSync": audio_sync, "decodeExit": decode.returncode}


def edition_report_path(output: Path) -> Path:
    return output.with_name(output.stem + ".report.md")


def write_edition_report(output: Path, job: dict[str, Any], report: dict[str, Any]) -> Path:
    destination = edition_report_path(output)
    relative_output = output.resolve().relative_to(ROOT).as_posix()
    relative_report = destination.resolve().relative_to(ROOT).as_posix()
    mode = str(report.get("mode", "preview"))
    technical = report.get("postReview", {}).get("technical") or report.get("technical") or {}
    probe = technical.get("probe") or {}
    streams = probe.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), {})
    audio_sync = technical.get("audioSync") or {}
    post_review = report.get("postReview", {})
    render_status = str(report.get("status", "unknown"))
    verified = post_review.get("status") == "passed"
    profile = job.get("editingProfile")
    if profile:
        profile_text = (
            f"{profile.get('name', 'perfil editável')} — {profile.get('pattern', 'padrão')} "
            f"({profile.get('source', 'origem não registrada')}; SHA-256 {profile.get('sha256', 'não registrado')})"
        )
    else:
        profile_text = "Nenhum perfil persistente foi registrado como aplicado."
    request = str(job.get("request") or "Não informado").replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    lines = [
        "# Relatório da edição",
        "",
        f"- Tipo: {mode}",
        f"- Pedido desta edição: {request}",
        "- O pedido acima é pontual; não foi salvo como preferência persistente.",
        f"- Perfil persistente aplicado: {profile_text}",
    ]
    style_preset = job.get("stylePreset")
    if style_preset:
        lines.append(
            f"- Referência visual Heditor: {style_preset.get('name')} ({style_preset.get('profilePath')}); "
            "registrada separadamente do perfil pessoal."
        )
    else:
        lines.append("- Referência visual Heditor: nenhuma.")
    lines.extend([
        f"- Saída: {relative_output}",
        f"- Relatório: {relative_report}",
        f"- Render: {render_status}; prazo configurado: {report.get('renderTimeoutSeconds', 'não registrado')} s",
        f"- Rótulos de diagnóstico no MP4: {'sim, opt-in' if report.get('diagnosticLabels') else 'não'}",
        "",
        "## Efeitos",
        "",
        "| Efeito | Intervalo no job | Planejado | Renderizado | Verificado |",
        "| --- | ---: | --- | --- | --- |",
    ])
    effects = job.get("effects", [])
    if not effects:
        lines.append("| Nenhum | — | não | — | — |")
    else:
        output_exists = output.is_file() and render_status == "passed"
        verified_text = "QA técnico aprovado" if verified else "pendente de verify"
        for effect in effects:
            start = float(effect.get("timelineStart", 0))
            end = start + float(effect.get("duration", 0))
            label = str(effect.get("id", "efeito")).replace("|", "\\|")
            rendered_text = "sim" if output_exists else "não"
            lines.append(
                f"| {label} | {start:.2f}–{end:.2f} s | sim | {rendered_text} | {verified_text}; "
                "revisão visual pendente |"
            )
    if technical:
        frame_rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or "n/d"
        video_duration = video.get("duration", probe.get("format", {}).get("duration", "n/d"))
        lines.extend([
            "",
            "## Checagens de áudio e vídeo",
            "",
            f"- Vídeo: {video.get('codec_name', 'ausente')}, {video.get('width', 'n/d')}×{video.get('height', 'n/d')}, "
            f"{frame_rate} fps, {video_duration} s.",
            f"- Áudio: {audio.get('codec_name', 'ausente')}, {audio.get('sample_rate', 'n/d')} Hz, "
            f"{audio.get('channels', 'n/d')} canais.",
            f"- Sincronismo: {audio_sync.get('status', 'não medido')}; "
            f"correlação {audio_sync.get('correlation', 'n/d')}; atraso {audio_sync.get('lagSeconds', 'n/d')} s.",
            f"- Decodificação integral: código {technical.get('decodeExit', 'não executada')}.",
            f"- QA pós-render: {'aprovado' if verified else 'ainda não executado ou não aprovado'}. "
            "Esse QA confirma integridade técnica do arquivo; não substitui a revisão visual do efeito.",
        ])
        music = job.get("audio", {}).get("backgroundMusic")
        if music:
            lines.append(
                f"- Música fornecida: {music.get('path', 'n/d')} "
                f"(SHA-256 {music.get('sha256', 'n/d')}; ganho {music.get('gainDb', 'n/d')} dB)."
            )
        else:
            lines.append("- Música de fundo: nenhuma; narração original preservada.")
        for effect in job.get("effects", []):
            caption_source = effect.get("captionSource")
            if not caption_source:
                continue
            audio_source = caption_source.get("renderAudioSource", {})
            transcript = caption_source.get("transcriptionMetadata", {})
            lines.append(
                f"- Legendas: arquivo {caption_source.get('fileName', 'n/d')} "
                f"(SHA-256 {caption_source.get('sha256', 'n/d')}), relógio {caption_source.get('timebase', 'n/d')}; "
                f"mídia de áudio usada pelo render {audio_source.get('path', 'n/d')} "
                f"(SHA-256 {audio_source.get('sha256', 'n/d')})."
            )
            if transcript.get("status") == "verified":
                lines.append(
                    f"  Transcrição local de origem vinculada ao SHA-256 "
                    f"{transcript.get('sourceSha256', 'n/d')} ({transcript.get('engine', 'ASR local')}, "
                    f"{transcript.get('languageDetected', 'idioma n/d')}); o arquivo de metadados conferiu."
                )
            else:
                lines.append("  Metadados ASR pareados não encontrados; a origem temporal das legendas requer revisão.")
    elif report.get("error"):
        lines.extend(["", "## Falha", "", str(report["error"]).replace("\n", " ")])
    lines.append("")
    destination.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return destination


def mix_user_music(rendered: Path, output: Path, project: Path, music: dict[str, Any],
                   duration: float, source_has_audio: bool, version_dir: Path) -> dict[str, Any]:
    music_path = project_asset(project, str(music["path"]), "faixa musical")
    temporary = output.with_name(output.stem + ".music-mix.tmp.mp4")
    gain_db = float(music["gainDb"])
    fade_in = min(float(music["fadeInSeconds"]), duration)
    fade_out = min(float(music["fadeOutSeconds"]), duration)
    track_duration = duration if music.get("loop") else min(duration, duration_of(ffprobe(music_path)))
    filters: list[str] = []
    if source_has_audio:
        filters.append("[0:a:0]aresample=48000,volume=1[narration]")
        music_chain = f"[1:a:0]aresample=48000,volume={gain_db:.3f}dB"
        if fade_in > 0:
            music_chain += f",afade=t=in:st=0:d={fade_in:.3f}"
        if fade_out > 0:
            fade_start = max(0.0, track_duration - fade_out)
            music_chain += f",afade=t=out:st={fade_start:.3f}:d={fade_out:.3f}"
        filters.append(music_chain + "[music]")
        filters.append("[narration][music]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,aformat=channel_layouts=stereo,alimiter=limit=0.98:attack=5:release=50[mix]")
    else:
        music_chain = f"[1:a:0]aresample=48000,volume={gain_db:.3f}dB"
        if fade_in > 0:
            music_chain += f",afade=t=in:st=0:d={fade_in:.3f}"
        if fade_out > 0:
            fade_start = max(0.0, track_duration - fade_out)
            music_chain += f",afade=t=out:st={fade_start:.3f}:d={fade_out:.3f}"
        filters.append(music_chain + f",apad=pad_dur={duration:.3f},atrim=duration={duration:.3f},aformat=channel_layouts=stereo,alimiter=limit=0.98:attack=5:release=50[mix]")

    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(rendered)]
    if music.get("loop"):
        command += ["-stream_loop", "-1"]
    command += [
        "-i", str(music_path), "-filter_complex", ";".join(filters),
        "-map", "0:v:0", "-map", "[mix]", "-map_metadata", "0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-t", f"{duration:.3f}", "-movflags", "+faststart", str(temporary),
    ]
    process = run_command(command)
    log_path = version_dir / "logs" / "music-mix.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(process.stdout, encoding="utf-8")
    if process.returncode or not temporary.is_file():
        raise RuntimeError(f"FFmpeg não conseguiu mixar a música fornecida; consulte {log_path}: {process.stdout[-1500:]}")
    probe = ffprobe(temporary)
    if not any(stream.get("codec_type") == "audio" for stream in probe.get("streams", [])):
        temporary.unlink(missing_ok=True)
        raise RuntimeError("FFprobe não encontrou áudio na saída mixada.")
    temporary.replace(output)
    return {
        "status": "passed",
        "inputSha256": music["sha256"],
        "projectCopy": music["path"],
        "gainDb": gain_db,
        "fadeInSeconds": fade_in,
        "fadeOutSeconds": fade_out,
        "loop": bool(music.get("loop")),
        "narrationPreserved": source_has_audio,
        "limiter": "0.98 peak",
        "outputAudioCodec": next(stream.get("codec_name") for stream in probe.get("streams", []) if stream.get("codec_type") == "audio"),
    }


def cmd_transcribe(args: argparse.Namespace) -> None:
    project = ensure_project_path(args.project)
    job = load_job(project)
    source = timeline_source(project, job)
    source_probe = ffprobe(source)
    if not any(stream.get("codec_type") == "audio" for stream in source_probe.get("streams", [])):
        raise ValueError("Não há faixa de áudio na fonte para transcrever.")
    model_dir = ROOT / "assets/asr/faster-whisper-small"
    needed = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
    missing = [name for name in needed if not (model_dir / name).is_file()]
    if missing:
        raise FileNotFoundError("Modelo faster-whisper small local incompleto; ausentes: " + ", ".join(missing))
    try:
        from faster_whisper import WhisperModel
        from importlib.metadata import version as package_version
    except ImportError as error:
        raise RuntimeError("faster-whisper não está instalado no .venv do CineFlux. Execute scripts/setup-cineflux.ps1.") from error

    transcription_dir = project / "analysis" / "transcriptions"
    transcription_dir.mkdir(parents=True, exist_ok=True)
    index = 1
    while (transcription_dir / f"transcript-v{index:02d}-small.json").exists():
        index += 1
    transcript_path = transcription_dir / f"transcript-v{index:02d}-small.json"
    text_path = transcript_path.with_suffix(".txt")
    metadata_path = transcript_path.with_suffix(".meta.json")
    clip = job["sourceSegment"]
    with tempfile.TemporaryDirectory(prefix="cineflux-asr-") as temporary:
        audio_file = Path(temporary) / "source-segment.wav"
        extract = run_command([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", number(clip["sourceStart"]), "-i", str(source),
            "-t", number(clip["duration"]), "-map", "0:a:0", "-vn",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio_file),
        ])
        if extract.returncode or not audio_file.is_file():
            raise RuntimeError(f"Falha ao preparar o áudio local para transcrição: {extract.stdout[-1200:]}")
        model = WhisperModel(str(model_dir), device="cpu", compute_type="int8")
        segments, info = model.transcribe(
            str(audio_file), language=args.language, beam_size=5,
            word_timestamps=True, vad_filter=True, condition_on_previous_text=False,
        )
        cue_data: list[dict[str, Any]] = []
        transcript_text: list[str] = []
        word_count = 0
        for segment in segments:
            words = []
            for word in segment.words or []:
                word_text = str(word.word or "").strip()
                if not word_text:
                    continue
                word_start = max(0.0, min(float(clip["duration"]), float(word.start)))
                word_end = max(word_start, min(float(clip["duration"]), float(word.end)))
                words.append({"text": word_text, "start": round(word_start, 3), "end": round(word_end, 3)})
            if words:
                for offset in range(0, len(words), 5):
                    group = words[offset:offset + 5]
                    cue_data.append({
                        "start": group[0]["start"], "end": group[-1]["end"], "words": group,
                    })
                transcript_text.append(str(segment.text or "").strip())
                word_count += len(words)

    write_json(transcript_path, cue_data)
    text_path.write_text(" ".join(value for value in transcript_text if value).strip() + "\n", encoding="utf-8")
    model_hashes = {name: sha256(model_dir / name) for name in needed}
    metadata = {
        "createdAt": utc_now(), "engine": "faster-whisper", "engineVersion": package_version("faster-whisper"),
        "model": "Systran/faster-whisper-small", "modelRevision": "536b0662742c02347bc0e980a01041f333bce120",
        "modelFilesSha256": model_hashes, "modelSizeBytes": sum((model_dir / name).stat().st_size for name in needed),
        "device": "cpu", "computeType": "int8", "languageRequested": args.language or "auto",
        "languageDetected": getattr(info, "language", None),
        "languageProbability": round(float(getattr(info, "language_probability", 0.0)), 5),
        "timebase": "segment", "source": source.relative_to(project).as_posix(), "sourceSha256": sha256(source),
        "sourceSegment": copy.deepcopy(clip), "durationSeconds": float(clip["duration"]),
        "wordCount": word_count, "cueCount": len(cue_data),
        "outputs": {"cues": transcript_path.name, "plainText": text_path.name},
    }
    write_json(metadata_path, metadata)
    print(f"Transcrição local ({metadata['languageDetected'] or 'idioma não detectado'}): {text_path}")
    print(f"Cues temporizados: {transcript_path} ({word_count} palavras)")
    print(f"Metadados e hashes do modelo: {metadata_path}")


def cmd_propose_edl(args: argparse.Namespace) -> None:
    _cmd_propose_edl(args, globals())


def cmd_review_edl(args: argparse.Namespace) -> None:
    _cmd_review_edl(args, globals())


def cmd_apply_edl(args: argparse.Namespace) -> None:
    _cmd_apply_edl(args, globals())


def cmd_revert_edl(args: argparse.Namespace) -> None:
    _cmd_revert_edl(args, globals())


def cmd_analyze_audio_energy(args: argparse.Namespace) -> None:
    project = ensure_project_path(args.project)
    job = load_job(project)
    validate_job(project, job)
    source = timeline_source(project, job)
    source_probe = ffprobe(source)
    if not any(stream.get("codec_type") == "audio" for stream in source_probe.get("streams", [])):
        raise ValueError("Não há faixa de áudio na fonte para analisar.")
    clip = job["sourceSegment"]
    fps = int(args.fps or job["profile"]["fps"])
    if fps not in (24, 25, 30, 60) or fps != int(job["profile"]["fps"]):
        raise ValueError("A análise deve usar o FPS do perfil do job (24, 25, 30 ou 60).")
    try:
        import numpy as np
    except ImportError as error:
        raise RuntimeError("A análise espectral requer NumPy do lock Python do CineFlux.") from error

    analysis_dir = project / "analysis/audio-energy"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    version = 1
    while (analysis_dir / f"energy-v{version:02d}.json").exists():
        version += 1
    output_path = analysis_dir / f"energy-v{version:02d}.json"
    log_path = analysis_dir / f"energy-v{version:02d}.log"
    sample_rate = 22050
    window_size = 2048
    frame_count = round(float(clip["duration"]) * fps)
    with tempfile.TemporaryDirectory(prefix="cineflux-audio-energy-") as temporary:
        raw_path = Path(temporary) / "voice-segment.f32le"
        extraction = run_command([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", number(clip["sourceStart"]), "-i", str(source),
            "-t", number(clip["duration"]), "-map", "0:a:0", "-vn",
            "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_f32le", "-f", "f32le", str(raw_path),
        ])
        log_path.write_text(extraction.stdout, encoding="utf-8")
        if extraction.returncode or not raw_path.is_file() or raw_path.stat().st_size < 4:
            raise RuntimeError(f"FFmpeg não conseguiu extrair a faixa de voz local: {extraction.stdout[-1200:]}")
        audio = np.fromfile(raw_path, dtype="<f4")

    # One deterministic, overlapping FFT window per output frame. Thirty
    # logarithmic bands are grouped into low, mid and high voice energy.
    frequencies = np.fft.rfftfreq(window_size, d=1.0 / sample_rate)
    edges = np.geomspace(70.0, 8000.0, 31)
    bins_by_bar: list[Any] = []
    for lower, upper in zip(edges[:-1], edges[1:]):
        indices = np.flatnonzero((frequencies >= lower) & (frequencies < upper))
        if not len(indices):
            indices = np.asarray([int(np.argmin(np.abs(frequencies - ((lower + upper) / 2.0))))])
        bins_by_bar.append(indices)
    hann = np.hanning(window_size).astype(np.float32)
    hann_scale = max(float(hann.sum()), 1e-8)
    raw_spectra = np.zeros((frame_count, 30), dtype=np.float64)
    raw_rms = np.zeros(frame_count, dtype=np.float64)
    hop = sample_rate / fps
    for frame_index in range(frame_count):
        center = int(round((frame_index + 0.5) * hop))
        left = center - window_size // 2
        right = left + window_size
        window = np.zeros(window_size, dtype=np.float32)
        source_left = max(0, left)
        source_right = min(len(audio), right)
        if source_right > source_left:
            window[source_left - left:source_right - left] = audio[source_left:source_right]
        raw_rms[frame_index] = float(np.sqrt(np.mean(np.square(window, dtype=np.float64))))
        spectrum = np.abs(np.fft.rfft(window * hann)) / hann_scale
        for bar_index, bins in enumerate(bins_by_bar):
            raw_spectra[frame_index, bar_index] = float(np.sqrt(np.mean(np.square(spectrum[bins], dtype=np.float64))))

    bar_scales = np.percentile(raw_spectra, 95, axis=0)
    bar_scales = np.where(bar_scales > 1e-12, bar_scales, 1.0)
    normalized_bars = np.clip(raw_spectra / bar_scales, 0.0, 1.0) ** 0.72
    rms_scale = max(float(np.percentile(raw_rms, 95)), 1e-12)
    normalized_rms = np.clip(raw_rms / rms_scale, 0.0, 1.0) ** 0.72
    frames = []
    for frame_index in range(frame_count):
        bars = normalized_bars[frame_index]
        frames.append({
            "time": round(frame_index / fps, 5),
            "rms": round(float(normalized_rms[frame_index]), 5),
            "bars": [round(float(value), 5) for value in bars],
            "bandEnergy": {
                "low": round(float(np.mean(bars[0:10])), 5),
                "mid": round(float(np.mean(bars[10:20])), 5),
                "high": round(float(np.mean(bars[20:30])), 5),
            },
        })
    profile = {
        "schemaVersion": 1,
        "algorithm": "rfft-log-30band-v1",
        "source": source.relative_to(project).as_posix(),
        "sourceSha256": sha256(source),
        "sourceSegment": {"sourceStart": float(clip["sourceStart"]), "duration": float(clip["duration"])},
        "analysis": {
            "engine": "FFmpeg PCM + NumPy RFFT",
            "sampleRate": sample_rate,
            "frameRate": fps,
            "frameCount": frame_count,
            "windowSamples": window_size,
            "frequencyRangeHz": [70, 8000],
            "barCount": 30,
            "barGroups": {"low": [0, 10], "mid": [10, 20], "high": [20, 30]},
            "normalization": "per-band 95th percentile, clipped to 0–1, power 0.72",
            "rmsP95": round(rms_scale, 8),
        },
        "frames": frames,
    }
    write_json(output_path, profile)
    print(f"Energia local analisada: {output_path}")
    print(f"Fonte: {profile['sourceSha256']} · {frame_count} quadros · {fps} fps · 30 bandas")
    print(f"SHA-256 da análise: {sha256(output_path)}")


def render_version(
    project: Path, version: str, mode: str, quality: str, workers: int,
    render_timeout_seconds: int = 600, diagnostic_labels: bool = False,
) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", version):
        raise ValueError("Nome de versão inválido.")
    if not 30 <= render_timeout_seconds <= 86400:
        raise ValueError("--render-timeout-seconds deve ficar entre 30 e 86400.")
    job = load_job(project)
    job["testLabelInPreview"] = bool(diagnostic_labels) if mode == "preview" else False
    version_dir = project / "versions" / version
    if version_dir.exists():
        raise FileExistsError(f"Versão existente preservada: {version_dir}")
    version_dir.mkdir(parents=True)
    render_dir = version_dir / ("exports" if mode == "final" else "previews")
    render_dir.mkdir()
    output = render_dir / ("final.mp4" if mode == "final" else "preview.mp4")
    music = job.get("audio", {}).get("backgroundMusic")
    render_target = render_dir / ("pre-mix.mp4" if music else output.name)
    log_dir = version_dir / "logs"
    checks: dict[str, Any] = {
        "mode": mode, "version": version, "startedAt": utc_now(), "attempts": [],
        "renderTimeoutSeconds": render_timeout_seconds, "diagnosticLabels": bool(diagnostic_labels),
    }
    try:
        tracking_data: dict[str, dict[str, Any]] = {}
        tracking_summaries: dict[str, Any] = {}
        hand_tracking_data: dict[str, dict[str, Any]] = {}
        hand_tracking_summaries: dict[str, Any] = {}
        plane_tracking_data: dict[str, dict[str, Any]] = {}
        plane_tracking_summaries: dict[str, Any] = {}
        depth_data = None
        depth_photo_data = None
        rgb_edge_data = None
        physics_data = None
        product_scene_data = None
        matte_data: dict[str, dict[str, Any]] = {}
        matte_summaries: dict[str, Any] = {}
        for effect_index, effect in enumerate(job["effects"]):
            single_effect_job = {**job, "effects": [effect]}
            effect_id = effect["id"]
            artifact_key = effect_data_key(effect, effect_index)
            if effect_id == "point-tracking-overlay":
                try:
                    tracking_data[artifact_key] = prepare_tracking(project, single_effect_job)
                    tracking_summaries[artifact_key] = tracking_data[artifact_key]["summary"]
                    write_json(version_dir / f"tracking-summary-{artifact_key}.json", tracking_data[artifact_key]["summary"])
                except TrackingFailure as error:
                    tracking_summaries[artifact_key] = error.summary
                    checks["trackingInstances"] = tracking_summaries
                    raise
            elif effect_id == "hand-tracking-overlay":
                try:
                    hand_tracking_data[artifact_key] = prepare_hand_tracking(project, job, effect)
                    hand_tracking_summaries[artifact_key] = hand_tracking_data[artifact_key]["summary"]
                    write_json(version_dir / f"hand-tracking-summary-{artifact_key}.json", hand_tracking_data[artifact_key]["summary"])
                except HandTrackingFailure as error:
                    hand_tracking_summaries[artifact_key] = error.summary
                    checks["handTracking"] = hand_tracking_summaries
                    raise
            elif effect_id == "plane-mapped-text" and effect.get("config", {}).get("tracking") is not None:
                try:
                    plane_tracking_data[artifact_key] = prepare_plane_tracking(project, job, effect)
                    plane_tracking_summaries[artifact_key] = plane_tracking_data[artifact_key]["summary"]
                    write_json(version_dir / f"plane-tracking-summary-{artifact_key}.json", plane_tracking_data[artifact_key]["summary"])
                except PlaneTrackingFailure as error:
                    plane_tracking_summaries[artifact_key] = error.summary
                    checks["planeTracking"] = plane_tracking_summaries
                    raise
            elif effect_id == "depth-map-look":
                try:
                    depth_data = prepare_depth_look(project, single_effect_job)
                    checks["depth"] = depth_data["summary"]
                except DepthPreparationFailure as error:
                    checks["depth"] = error.summary
                    raise
            elif effect_id == "depth-photo-parallax":
                try:
                    depth_photo_data = prepare_depth_photo_parallax(project, job, effect)
                    checks["depthPhotoParallax"] = depth_photo_data["summary"]
                except DepthPhotoParallaxFailure as error:
                    checks["depthPhotoParallax"] = error.summary
                    raise
            elif effect_id == "rgb-edge-look":
                matte_path = None
                if effect.get("config", {}).get("keepPerson", False):
                    try:
                        matte_data[artifact_key] = prepare_subject_matte(project, single_effect_job)
                        matte_summaries[artifact_key] = matte_data[artifact_key]["summary"]
                        matte_path = Path(matte_data[artifact_key]["mask"])
                        write_json(version_dir / f"matte-summary-{artifact_key}.json", matte_data[artifact_key]["summary"])
                    except MattePreparationFailure as error:
                        matte_summaries[artifact_key] = error.summary
                        checks["matteInstances"] = matte_summaries
                        raise
                rgb_edge_data = prepare_rgb_edge_look(project, single_effect_job, matte_path)
                checks["rgbEdge"] = rgb_edge_data["summary"]
            elif effect_id == "threejs-product-occlusion":
                product_scene_data = prepare_threejs_product_scene(project)
                checks["threejsProduct"] = product_scene_data["summary"]
                write_json(version_dir / "threejs-product-summary.json", product_scene_data["summary"])
                try:
                    matte_data[artifact_key] = prepare_subject_matte(project, single_effect_job)
                    matte_summaries[artifact_key] = matte_data[artifact_key]["summary"]
                    write_json(version_dir / f"matte-summary-{artifact_key}.json", matte_data[artifact_key]["summary"])
                except MattePreparationFailure as error:
                    matte_summaries[artifact_key] = error.summary
                    checks["matteInstances"] = matte_summaries
                    raise
            elif effect_id == "threejs-physics-scene":
                try:
                    physics_data = prepare_physics_scene(project, single_effect_job)
                    checks["threeScene"] = physics_data["summary"]
                    write_json(version_dir / "three-scene-summary.json", physics_data["summary"])
                except PhysicsSceneFailure as error:
                    checks["threeScene"] = error.summary
                    raise
            elif effect_uses_subject_matte(effect):
                try:
                    matte_data[artifact_key] = prepare_subject_matte(project, single_effect_job)
                    matte_summaries[artifact_key] = matte_data[artifact_key]["summary"]
                    write_json(version_dir / f"matte-summary-{artifact_key}.json", matte_data[artifact_key]["summary"])
                except MattePreparationFailure as error:
                    matte_summaries[artifact_key] = error.summary
                    checks["matteInstances"] = matte_summaries
                    raise
        if tracking_summaries:
            checks["tracking"] = next(iter(tracking_summaries.values())) if len(tracking_summaries) == 1 else tracking_summaries
            if len(tracking_summaries) > 1:
                checks["trackingInstances"] = tracking_summaries
        if hand_tracking_summaries:
            checks["handTracking"] = next(iter(hand_tracking_summaries.values())) if len(hand_tracking_summaries) == 1 else hand_tracking_summaries
            if len(hand_tracking_summaries) > 1:
                checks["handTrackingInstances"] = hand_tracking_summaries
        if plane_tracking_summaries:
            checks["planeTracking"] = next(iter(plane_tracking_summaries.values())) if len(plane_tracking_summaries) == 1 else plane_tracking_summaries
        if matte_summaries:
            checks["matte"] = next(iter(matte_summaries.values())) if len(matte_summaries) == 1 else matte_summaries
            if len(matte_summaries) > 1:
                checks["matteInstances"] = matte_summaries
        composition = create_composition(
            project, version_dir, job, mode, tracking_data=tracking_data, hand_tracking_data=hand_tracking_data,
            plane_tracking_data=plane_tracking_data,
            depth_data=depth_data,
            depth_photo_data=depth_photo_data,
            rgb_edge_data=rgb_edge_data, physics_data=physics_data,
            product_scene_data=product_scene_data, matte_data=matte_data,
        )
        base, env = hyperframes_env()
        active_source = timeline_source(project, job)
        source_probe = ffprobe(active_source)
        source_has_audio = any(stream.get("codec_type") == "audio" for stream in source_probe.get("streams", []))
        run_hyperframes(base, env, composition, ["lint"], log_dir / "lint.log")
        # Warnings remain in the report without blocking source-paced captions; only
        # HyperFrames errors stop the pipeline and prevent a preview/export.
        check_output = run_hyperframes(base, env, composition, ["check", "--samples", "7", "--json"], log_dir / "check.json")
        checks["qualityCheck"] = parse_check(check_output)
        times = sorted({0.2, min(job["sourceSegment"]["duration"] * 0.5, job["sourceSegment"]["duration"] - 0.1), job["sourceSegment"]["duration"] - 0.1})
        at = ",".join(number(item) for item in times)
        run_hyperframes(base, env, composition, ["snapshot", "--at", at, "--output", str(version_dir / "snapshots"), "--no-end"], log_dir / "snapshot.log")
        run_hyperframes(
            base, env, composition,
            ["render", "--fps", str(job["profile"]["fps"]), "--quality", quality, "--workers", str(workers), "--output", str(render_target)],
            log_dir / "render.log", timeout_seconds=render_timeout_seconds,
        )
        if music:
            checks["musicMix"] = mix_user_music(
                render_target, output, project, music, float(job["sourceSegment"]["duration"]),
                source_has_audio, version_dir,
            )
        output_check = validate_output(output, active_source, job, source_has_audio, version_dir)
        if music:
            render_target.unlink(missing_ok=True)
        checks.update({"status": "passed", "completedAt": utc_now(), "output": str(output), "technical": output_check})
    except Exception as error:
        checks.update({"status": "failed", "completedAt": utc_now(), "error": str(error)})
        write_json(version_dir / "report.json", checks)
        write_edition_report(output, job, checks)
        raise
    write_json(version_dir / "report.json", checks)
    checks["humanReadableReport"] = edition_report_path(output).relative_to(ROOT).as_posix()
    write_json(version_dir / "report.json", checks)
    write_edition_report(output, job, checks)
    return output


def cmd_init(args: argparse.Namespace) -> None:
    project = ensure_project_path(args.project)
    source = Path(args.source).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Vídeo de origem não encontrado: {source}")
    if source.suffix.lower() not in SUPPORTED_VIDEO:
        raise ValueError(f"Formato não suportado no primeiro incremento: {source.suffix}")
    if project.exists():
        raise FileExistsError(f"Projeto existente preservado: {project}")
    selected_style = style_preset_selection(getattr(args, "style_preset", None))
    selected_editing_profile = editing_profile_record(args.use_editing_profile)
    if args.effect_start < 0 or args.effect_duration < 0.4 or args.scale > 1.3 or args.scale < 1.01:
        raise ValueError("Parâmetros de efeito fora dos limites validados.")
    if args.music_fade_in > args.duration or args.music_fade_out > args.duration:
        raise ValueError("Os fades da música não podem ultrapassar a duração inicial do trecho.")
    inspected_music = inspect_user_music(
        args.music_track, gain_db=args.music_gain_db, fade_in=args.music_fade_in,
        fade_out=args.music_fade_out, loop=args.music_loop,
    ) if args.music_track else None
    inspected = inspect_source(source, project, args.source_start, args.duration)
    job = initial_job(
        inspected["source"], args.source_start, args.duration, args, selected_style,
        selected_editing_profile,
    )
    if inspected_music:
        job["audio"]["backgroundMusic"] = prepare_user_music(project, inspected_music)
    validate_job(project, job)
    write_json(project / "job.json", job)
    (project / "README.md").write_text(
        "# Trabalho CineFlux\n\n"
        "Edite `job.json` para revisar intervalos e parâmetros. Cada prévia/final usa uma pasta de versão nova; não renomeie nem sobrescreva a origem.\n\n"
        + (f"- Preset Heditor: {selected_style['taskId']} · {selected_style['name']} (`{selected_style['profilePath']}`)\n" if selected_style else "- Preset Heditor: não selecionado\n")
        + (f"- Perfil persistente aplicado: {selected_editing_profile['name']} · {selected_editing_profile['pattern']} (`{selected_editing_profile['source']}`)\n" if selected_editing_profile else "- Perfil persistente aplicado: nenhum; o pedido desta edição fica separado no campo `request`.\n")
        + ("- Nenhum efeito inicial foi selecionado; acrescente somente adaptadores úteis à narrativa.\n" if args.no_effect else "- `init` cria um punch-in genérico inicial; revise-o ou remova-o se não apoiar a narrativa. São renderizados somente os itens explícitos em `effects`. Consulte `specs/heditor-estilos-49/crosswalk.json`; mapeamento de adaptador não declara paridade semântica do estilo.\n")
        + "- Fonte local: `assets/source.mp4`\n"
        "- Análise e quadros: `analysis/`\n"
        "- Saídas e evidências: `versions/`\n",
        encoding="utf-8",
    )
    print(f"Projeto: {project}")
    print(f"Job: {project / 'job.json'}")
    print(f"Análise: {project / 'analysis'}")
    print(f"Fonte preservada: {source}")
    print(f"SHA-256 original/cópia: {inspected['manifest']['sourceSha256']} / {inspected['manifest']['localCopySha256']}")
    print(f"Áudio original: {'sim' if job['audio']['preserveOriginalNarration'] else 'não'}")
    print(f"Preset Heditor: {selected_style['taskId'] + ' · ' + selected_style['name'] if selected_style else 'não selecionado'}")
    print(f"Perfil persistente aplicado: {selected_editing_profile['name'] + ' · ' + selected_editing_profile['pattern'] if selected_editing_profile else 'nenhum'}")
    print(f"Efeitos iniciais: {len(job['effects'])}")
    print(f"Música fornecida: {'sim (' + job['audio']['backgroundMusic']['path'] + ')' if job['audio']['backgroundMusic'] else 'não'}")


def cmd_render(args: argparse.Namespace, mode: str) -> None:
    project = ensure_project_path(args.project)
    output = render_version(
        project, args.version, mode, args.quality, args.workers,
        getattr(args, "render_timeout_seconds", 600),
        getattr(args, "diagnostic_labels", False),
    )
    print(f"Versão {args.version} ({mode}) aprovada: {output}")
    if mode == "final":
        job = load_job(project)
        export_id = re.sub(r"[^A-Za-z0-9_-]+", "-", str(job.get("projectId", project.name))).strip("-_") or project.name
        destination_dir = ROOT / "outbox"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{export_id}-{args.version}.mp4"
        if destination.exists():
            raise FileExistsError(f"Exportação existente preservada: {destination}")
        destination_report = edition_report_path(destination)
        if destination_report.exists():
            raise FileExistsError(f"Relatório de exportação existente preservado: {destination_report}")
        shutil.copy2(output, destination)
        version_report = read_json(project / "versions" / args.version / "report.json")
        write_edition_report(destination, job, version_report)
        print(f"Cópia para entrega: {destination}")
        print(f"Relatório da cópia: {destination_report}")
    print(f"Relatório: {project / 'versions' / args.version / 'report.json'}")
    print(f"Relatório legível ao lado do MP4: {edition_report_path(output)}")
    print(f"Quadros: {project / 'versions' / args.version / 'snapshots'}")


def store_job_effect(job: dict[str, Any], effect_index: int, effect: dict[str, Any]) -> None:
    if effect_index == len(job["effects"]):
        job["effects"].append(effect)
    else:
        job["effects"][effect_index] = effect


def cmd_revise(args: argparse.Namespace) -> None:
    project = ensure_project_path(args.project)
    job = load_job(project)
    if args.add_effect and not args.effect_id:
        raise ValueError("--add-effect requer --effect-id explícito.")
    if args.add_effect and args.effect_instance:
        raise ValueError("Use --add-effect ou --effect-instance; não ambos.")
    audio_before = copy.deepcopy(job["audio"])
    default_effect_id = job["effects"][0]["id"] if job["effects"] else None
    requested_effect_id = args.effect_id or (
        "point-tracking-overlay" if args.tracking_point else
        "hand-tracking-overlay" if args.hands_file else
        "plane-mapped-text" if args.plane_map_file else
        "depth-photo-parallax" if args.depth_photo_parallax_file else
        "rgb-edge-look" if args.rgb_edge_file else
        "kinetic-captions" if args.captions_file else
        "audio-reactive-visualizer" if args.audio_energy_file or args.audio_cues_file else
        "phone-counters" if args.phone_counters_file else
        "animated-cards" if args.cards_file else
        "floating-notification" if args.notifications_file else
        "css-3d-card" if args.css3d_file else
        "newspaper-headline" if args.headline_file else
        "orbit-animation" if args.orbit_file else
        "time-lapse-dawn" if args.timelapse_file else
        "letter-by-letter-title" if args.letter_title_file else
        "gsap-text-plugin" if args.text_plugin_file else
        "title-zoom" if args.title_zoom_file else
        "motion-path" if args.motion_path_file else
        "gsap-ease-pack" if args.ease_pack_file else
        "gsap-physics-2d" if args.physics_2d_file else
        "deterministic-scramble-text" if args.scramble_text_file else
        "svg-motion" if args.svg_motion_file else
        "ai-reveal-split" if args.ai_reveal_file else
        "kinetic-stamp" if args.stamp_file else
        "whip-pan-burst" if args.whip_pan_file else
        "reticle-zoom" if args.reticle_zoom_file else
        "crt-monitor-frame" if args.crt_monitor_file else
        "crt-channel-switch" if args.channel_switch_file else
        "runway-clearance" if args.runway_file else
        "data-exit-declaration" if args.declaration_file else
        "data-inspection" if args.inspection_file else
        "data-route" if args.route_file else
        "crt-role-tint" if args.role_tint_file else
        "crt-power-off-cta" if args.power_off_file else
        "split-flap-board" if args.split_flap_file else
        "parallax-2p5d" if args.parallax_file else
        "proof-fullscreen-layout" if args.proof_fullscreen_file else
        "proof-window-layout" if args.proof_window_file else
        "video-inset-morph" if args.video_inset_file else
        "digital-rack-focus" if args.focus_blur_radius is not None or args.focus_ramp_duration is not None else
        default_effect_id
    )
    if requested_effect_id is None:
        raise ValueError("Este job não tem efeito inicial; informe --effect-id e --add-effect para acrescentar um.")
    if args.effect_instance:
        selected_instances = [
            (index, item) for index, item in enumerate(job["effects"])
            if item.get("instanceId") == args.effect_instance
        ]
        if len(selected_instances) != 1:
            raise ValueError(f"instanceId {args.effect_instance!r} não identifica exatamente uma ocorrência do job.")
        selected_index, selected_effect = selected_instances[0]
        if args.effect_id and selected_effect.get("id") != args.effect_id:
            raise ValueError("--effect-id não corresponde ao adaptador selecionado por --effect-instance.")
        existing_index = selected_index
        requested_effect_id = str(selected_effect["id"])
    else:
        existing_matches = [index for index, item in enumerate(job["effects"]) if item.get("id") == requested_effect_id]
        if args.add_effect and existing_matches:
            raise ValueError(f"{requested_effect_id} já existe no job; --add-effect só acrescenta um ID novo.")
        if len(existing_matches) > 1:
            raise ValueError(
                f"O job tem mais de uma ocorrência de {requested_effect_id}; informe --effect-instance para revisar uma delas."
            )
        existing_index = existing_matches[0] if existing_matches else None
    if existing_index is None and len(job["effects"]) == 1 and not args.add_effect:
        existing_index = 0
    effect_index = existing_index if existing_index is not None else len(job["effects"])
    if existing_index is None:
        before_snapshot = None
        before = {
            "timelineStart": float(args.effect_start if args.effect_start is not None else 0),
            "duration": float(args.effect_duration if args.effect_duration is not None else job["sourceSegment"]["duration"]),
        }
        effect = {"id": None, **before}
    else:
        effect = copy.deepcopy(job["effects"][existing_index])
        before = copy.deepcopy(effect)
        before_snapshot = copy.deepcopy(effect)
    if requested_effect_id != effect["id"]:
        if requested_effect_id == "point-tracking-overlay":
            if not args.tracking_point:
                raise ValueError("Ao selecionar point-tracking-overlay, use --tracking-point x,y na imagem de origem.")
            try:
                track_x, track_y = (float(part.strip()) for part in args.tracking_point.split(",", maxsplit=1))
            except (ValueError, TypeError) as error:
                raise ValueError("--tracking-point deve usar coordenadas de origem x,y.") from error
            effect = {
                "id": "point-tracking-overlay", "label": EFFECT_LABELS["point-tracking-overlay"],
                "timelineStart": float(before.get("timelineStart", 0)),
                "duration": float(before.get("duration", job["sourceSegment"]["duration"])),
                "sourcePoint": {"x": track_x, "y": track_y},
                "analysisFps": float(args.tracking_fps or 15), "markerLabel": args.marker_label or "PONTO RASTREADO",
            }
        elif requested_effect_id == "hand-tracking-overlay":
            effect = {
                "id": "hand-tracking-overlay", "label": EFFECT_LABELS["hand-tracking-overlay"],
                "timelineStart": float(before.get("timelineStart", 0)),
                "duration": float(before.get("duration", job["sourceSegment"]["duration"])),
                "tracking": {"analysisFps": 15, "maxHands": 2, "sides": ["Left", "Right"],
                             "trailSeconds": 0.55, "anchorOffset": 1.2, "baseSize": 190},
            }
        elif requested_effect_id == "plane-mapped-text":
            if not args.plane_map_file:
                raise ValueError("Ao selecionar plane-mapped-text, informe --plane-map-file com texto, dimensões e os quatro pontos do plano.")
            effect = {
                "id": "plane-mapped-text", "label": EFFECT_LABELS["plane-mapped-text"],
                "timelineStart": float(before.get("timelineStart", 0)),
                "duration": float(before.get("duration", job["sourceSegment"]["duration"])),
                "config": {},
            }
        elif requested_effect_id == "text-behind-subject":
            effect = {
                "id": "text-behind-subject", "label": EFFECT_LABELS["text-behind-subject"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "text": args.matte_text or "TEXTO ATRÁS DA PESSOA",
            }
        elif requested_effect_id == "subject-background-reveal":
            effect = {
                "id": "subject-background-reveal", "label": EFFECT_LABELS["subject-background-reveal"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
            }
        elif requested_effect_id == "audio-reactive-visualizer":
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "audio-reactive-visualizer", "label": EFFECT_LABELS["audio-reactive-visualizer"],
                "timelineStart": 0, "duration": clip_duration,
                "energyData": {},
                "ecgCues": [{"start": 0, "end": clip_duration, "state": "calm", "label": "VOZ LOCAL"}],
                "panel": {"right": 50, "bottom": 100, "width": 980, "height": 320},
            }
        elif requested_effect_id == "kinetic-captions":
            if not args.captions_file:
                raise ValueError("Ao selecionar kinetic-captions, informe --captions-file com uma transcrição temporizada revisada.")
            effect = {
                "id": "kinetic-captions", "label": EFFECT_LABELS["kinetic-captions"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "cues": [], "captionHold": 0.45, "fontSize": 58, "bottom": 240,
                "maxWidth": min(950, int(job["profile"]["width"]) - 100),
                "activeColor": "#caff62", "activeTextColor": "#caff62",
            }
        elif requested_effect_id == "animated-cards":
            if not args.cards_file:
                raise ValueError("Ao selecionar animated-cards, informe --cards-file com 2 a 4 cartões JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "animated-cards", "label": EFFECT_LABELS["animated-cards"],
                "timelineStart": min(0.4, max(0.0, clip_duration - 1.0)),
                "duration": min(3.7, clip_duration), "cards": [],
                "bottom": 350, "stagger": 0.2, "accent": "#caff62",
            }
        elif requested_effect_id == "phone-counters":
            if not args.phone_counters_file:
                raise ValueError("Ao selecionar phone-counters, informe --phone-counters-file com 2 a 4 métricas JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "phone-counters", "label": EFFECT_LABELS["phone-counters"],
                "timelineStart": min(0.2, max(0.0, clip_duration - 1.8)),
                "duration": min(3.7, clip_duration), "stats": [],
                "right": 42, "bottom": 410, "accent": "#caff62",
            }
        elif requested_effect_id == "floating-notification":
            if not args.notifications_file:
                raise ValueError("Ao selecionar floating-notification, informe --notifications-file com 1 a 3 itens JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "floating-notification", "label": EFFECT_LABELS["floating-notification"],
                "timelineStart": min(1.2, max(0.0, clip_duration - 0.7)),
                "duration": min(2.5, clip_duration), "items": [],
                "bottom": 350, "corner": "right", "accent": "#caff62",
            }
        elif requested_effect_id == "css-3d-card":
            if not args.css3d_file:
                raise ValueError("Ao selecionar css-3d-card, informe --css3d-file com um objeto JSON de conteúdo.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "css-3d-card", "label": EFFECT_LABELS["css-3d-card"],
                "timelineStart": min(0.35, max(0.0, clip_duration - 2.4)),
                "duration": min(3.7, clip_duration), "content": {},
                "bottom": 500, "perspective": 900, "rotationX": 22, "rotationY": 58, "depth": 44,
            }
        elif requested_effect_id == "newspaper-headline":
            if not args.headline_file:
                raise ValueError("Ao selecionar newspaper-headline, informe --headline-file com o conteúdo editorial em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "newspaper-headline", "label": EFFECT_LABELS["newspaper-headline"],
                "timelineStart": min(0.18, max(0.0, clip_duration - 2.8)),
                "duration": min(4.15, clip_duration), "content": {},
                "bottom": 250, "accent": "#caff62",
            }
        elif requested_effect_id == "orbit-animation":
            if not args.orbit_file:
                raise ValueError("Ao selecionar orbit-animation, informe --orbit-file com o centro, raio e itens em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "orbit-animation", "label": EFFECT_LABELS["orbit-animation"],
                "timelineStart": min(0.28, max(0.0, clip_duration - 2.2)),
                "duration": min(3.7, clip_duration), "config": {},
            }
        elif requested_effect_id == "time-lapse-dawn":
            if not args.timelapse_file:
                raise ValueError("Ao selecionar time-lapse-dawn, informe --timelapse-file com a configuração em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 3.0))
            effect = {
                "id": "time-lapse-dawn", "label": EFFECT_LABELS["time-lapse-dawn"],
                "timelineStart": timeline_start, "duration": min(4.0, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "letter-by-letter-title":
            if not args.letter_title_file:
                raise ValueError("Ao selecionar letter-by-letter-title, informe --letter-title-file com texto e tempos em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.15, max(0.0, clip_duration - 1.6))
            effect = {
                "id": "letter-by-letter-title", "label": EFFECT_LABELS["letter-by-letter-title"],
                "timelineStart": timeline_start, "duration": min(3.0, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "gsap-text-plugin":
            if not args.text_plugin_file:
                raise ValueError("Ao selecionar gsap-text-plugin, informe --text-plugin-file com fromText/toText e modo em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 1.5))
            effect = {
                "id": "gsap-text-plugin", "label": EFFECT_LABELS["gsap-text-plugin"],
                "timelineStart": timeline_start, "duration": min(2.4, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "title-zoom":
            if not args.title_zoom_file:
                raise ValueError("Ao selecionar title-zoom, informe --title-zoom-file com texto e parâmetros em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(2.02, max(0.0, clip_duration - 1.2))
            effect_duration = min(2.3, clip_duration - timeline_start)
            effect = {
                "id": "title-zoom", "label": EFFECT_LABELS["title-zoom"],
                "timelineStart": timeline_start, "duration": effect_duration, "config": {},
            }
        elif requested_effect_id == "video-inset-morph":
            if not args.video_inset_file:
                raise ValueError("Ao selecionar video-inset-morph, informe --video-inset-file com title e parâmetros JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(2.02, max(0.0, clip_duration - 1.2))
            effect_duration = min(2.3, clip_duration - timeline_start)
            effect = {
                "id": "video-inset-morph", "label": EFFECT_LABELS["video-inset-morph"],
                "timelineStart": timeline_start, "duration": effect_duration, "config": {},
            }
        elif requested_effect_id == "proof-window-layout":
            if not args.proof_window_file:
                raise ValueError("Ao selecionar proof-window-layout, informe --proof-window-file com a imagem local e os parâmetros JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.16, max(0.0, clip_duration - 1.2))
            effect = {
                "id": "proof-window-layout", "label": EFFECT_LABELS["proof-window-layout"],
                "timelineStart": timeline_start, "duration": min(4.2, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "proof-fullscreen-layout":
            if not args.proof_fullscreen_file:
                raise ValueError("Ao selecionar proof-fullscreen-layout, informe --proof-fullscreen-file com a imagem local e os parâmetros JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(1.25, max(0.0, clip_duration - 2.6))
            effect = {
                "id": "proof-fullscreen-layout", "label": EFFECT_LABELS["proof-fullscreen-layout"],
                "timelineStart": timeline_start, "duration": min(2.6, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "svg-motion":
            if not args.svg_motion_file:
                raise ValueError("Ao selecionar svg-motion, informe --svg-motion-file com path, viewBox e nós em JSON.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.25, max(0.0, clip_duration - 2.5))
            effect = {
                "id": "svg-motion", "label": EFFECT_LABELS["svg-motion"],
                "timelineStart": timeline_start, "duration": min(3.8, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "svg-morph":
            if not args.morph_source_path or not args.morph_target_path:
                raise ValueError("Ao adicionar svg-morph, informe --morph-source-path e --morph-target-path com paths SVG válidos.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "svg-morph", "label": EFFECT_LABELS["svg-morph"],
                "timelineStart": float(before.get("timelineStart", 0)),
                "duration": float(before.get("duration", clip_duration)),
                "viewBox": "0 0 320 280",
                "sourcePath": args.morph_source_path,
                "targetPath": args.morph_target_path,
                "sourceLabel": args.morph_source_label or "FORMA A",
                "targetLabel": args.morph_target_label or "FORMA B",
                "fillColor": "#17232a", "strokeColor": "#caff62", "strokeWidth": 11,
                "ease": args.morph_ease or "power2.inOut",
                "panel": {"width": 390, "height": 370, "right": 50, "bottom": 220},
            }
        elif requested_effect_id == "motion-path":
            if not args.motion_path_file:
                raise ValueError("Ao selecionar motion-path, informe --motion-path-file com path SVG e parâmetros do movimento.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 2.4))
            effect = {
                "id": "motion-path", "label": EFFECT_LABELS["motion-path"],
                "timelineStart": timeline_start, "duration": min(4.0, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "gsap-ease-pack":
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 3.2))
            effect = {
                "id": "gsap-ease-pack", "label": EFFECT_LABELS["gsap-ease-pack"],
                "timelineStart": timeline_start, "duration": min(4.0, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "gsap-physics-2d":
            if not args.physics_2d_file:
                raise ValueError("Ao selecionar gsap-physics-2d, informe --physics-2d-file com parâmetros JSON para Physics2D/PhysicsProps.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 3.2))
            effect = {
                "id": "gsap-physics-2d", "label": EFFECT_LABELS["gsap-physics-2d"],
                "timelineStart": timeline_start, "duration": min(4.0, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "deterministic-scramble-text":
            if not args.scramble_text_file:
                raise ValueError("Ao selecionar deterministic-scramble-text, informe --scramble-text-file com texto, caracteres, seed e fps.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = min(0.2, max(0.0, clip_duration - 0.25))
            effect = {
                "id": "deterministic-scramble-text", "label": EFFECT_LABELS["deterministic-scramble-text"],
                "timelineStart": timeline_start, "duration": min(3.8, clip_duration - timeline_start), "config": {},
            }
        elif requested_effect_id == "parallax-2p5d":
            if not args.parallax_file:
                raise ValueError("Ao selecionar parallax-2p5d, informe --parallax-file com planos, deslocamentos e acento.")
            clip_duration = float(job["sourceSegment"]["duration"])
            timeline_start = 0.0
            effect = {
                "id": "parallax-2p5d", "label": EFFECT_LABELS["parallax-2p5d"],
                "timelineStart": timeline_start, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "depth-photo-parallax":
            if not args.depth_photo_parallax_file:
                raise ValueError("Ao selecionar depth-photo-parallax, informe --depth-photo-parallax-file com imagem e parâmetros.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "depth-photo-parallax", "label": EFFECT_LABELS["depth-photo-parallax"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "ai-reveal-split":
            if not args.ai_reveal_file:
                raise ValueError("Ao selecionar ai-reveal-split, informe --ai-reveal-file com still, rótulos e parâmetros do wipe.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "ai-reveal-split", "label": EFFECT_LABELS["ai-reveal-split"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "kinetic-stamp":
            if not args.stamp_file:
                raise ValueError("Ao selecionar kinetic-stamp, informe --stamp-file com texto, posição e tempos do carimbo.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "kinetic-stamp", "label": EFFECT_LABELS["kinetic-stamp"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "whip-pan-burst":
            if not args.whip_pan_file:
                raise ValueError("Ao selecionar whip-pan-burst, informe --whip-pan-file com direção e parâmetros da rajada.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "whip-pan-burst", "label": EFFECT_LABELS["whip-pan-burst"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "reticle-zoom":
            if not args.reticle_zoom_file:
                raise ValueError("Ao selecionar reticle-zoom, informe --reticle-zoom-file com escala, foco e mira.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "reticle-zoom", "label": EFFECT_LABELS["reticle-zoom"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "crt-monitor-frame":
            if not args.crt_monitor_file:
                raise ValueError("Ao selecionar crt-monitor-frame, informe --crt-monitor-file com os tempos e a cor.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "crt-monitor-frame", "label": EFFECT_LABELS["crt-monitor-frame"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "crt-channel-switch":
            if not args.channel_switch_file:
                raise ValueError("Ao selecionar crt-channel-switch, informe --channel-switch-file com dock e tempos.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "crt-channel-switch", "label": EFFECT_LABELS["crt-channel-switch"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "runway-clearance":
            if not args.runway_file:
                raise ValueError("Ao selecionar runway-clearance, informe --runway-file com o dock e os tempos de pista.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "runway-clearance", "label": EFFECT_LABELS["runway-clearance"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "data-exit-declaration":
            if not args.declaration_file:
                raise ValueError("Ao selecionar data-exit-declaration, informe --declaration-file com o formulário, a cabine e o acento.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "data-exit-declaration", "label": EFFECT_LABELS["data-exit-declaration"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "data-inspection":
            if not args.inspection_file:
                raise ValueError("Ao selecionar data-inspection, informe --inspection-file com cabine, tempos e monitor.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "data-inspection", "label": EFFECT_LABELS["data-inspection"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "data-route":
            if not args.route_file:
                raise ValueError("Ao selecionar data-route, informe --route-file com tempos e rótulos da rota ilustrativa.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "data-route", "label": EFFECT_LABELS["data-route"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "crt-role-tint":
            if not args.role_tint_file:
                raise ValueError("Ao selecionar crt-role-tint, informe --role-tint-file com os intervalos e o crossfade.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "crt-role-tint", "label": EFFECT_LABELS["crt-role-tint"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "crt-power-off-cta":
            if not args.power_off_file:
                raise ValueError("Ao selecionar crt-power-off-cta, informe --power-off-file com o desligamento, board e handle.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "crt-power-off-cta", "label": EFFECT_LABELS["crt-power-off-cta"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "split-flap-board":
            if not args.split_flap_file:
                raise ValueError("Ao selecionar split-flap-board, informe --split-flap-file com textos, tempos e estado.")
            clip_duration = float(job["sourceSegment"]["duration"])
            effect = {
                "id": "split-flap-board", "label": EFFECT_LABELS["split-flap-board"],
                "timelineStart": 0.0, "duration": clip_duration, "config": {},
            }
        elif requested_effect_id == "digital-rack-focus":
            clip_duration = float(job["sourceSegment"]["duration"])
            pulse_duration = min(0.72, clip_duration)
            effect = {
                "id": "digital-rack-focus", "label": EFFECT_LABELS["digital-rack-focus"],
                "timelineStart": min(2.45, max(0.0, clip_duration - pulse_duration)),
                "duration": pulse_duration, "focusDuration": min(0.18, pulse_duration * 0.35),
                "blurRadius": 11, "targetLayer": "video-stage",
            }
        elif requested_effect_id == "digital-punch-in":
            effect = {
                "id": "digital-punch-in", "label": EFFECT_LABELS["digital-punch-in"],
                "timelineStart": float(before.get("timelineStart", 0)),
                "duration": float(before.get("duration", 1.25)), "peakScale": 1.14,
                "settleScale": 1.08, "focus": {"x": 50, "y": 50},
                "reason": "Demonstrar o punch-in digital com intensidade revisável.",
            }
        elif requested_effect_id == "depth-map-look":
            effect = {
                "id": "depth-map-look", "label": EFFECT_LABELS["depth-map-look"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "look": args.depth_look or "fog-v2", "sampleFps": float(args.depth_sample_fps or 2),
            }
        elif requested_effect_id == "rgb-edge-look":
            effect = {
                "id": "rgb-edge-look", "label": EFFECT_LABELS["rgb-edge-look"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "config": {"color": "#B46CFF", "glow": 3, "dim": 0.12, "keepPerson": False},
            }
        elif requested_effect_id == "threejs-physics-scene":
            effect = {
                "id": "threejs-physics-scene", "label": EFFECT_LABELS["threejs-physics-scene"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "sceneId": args.scene_id or "multibody-9-body",
                "panel": {"right": 46, "bottom": 190, "width": 468, "height": 660},
            }
        elif requested_effect_id == "threejs-product-occlusion":
            effect = {
                "id": "threejs-product-occlusion", "label": EFFECT_LABELS["threejs-product-occlusion"],
                "timelineStart": 0, "duration": float(job["sourceSegment"]["duration"]),
                "sceneId": args.scene_id or "modular-camera",
            }
        else:
            raise ValueError(f"O adaptador {requested_effect_id} não possui um construtor no comando revise.")
    if args.tracking_point and effect["id"] == "point-tracking-overlay":
        try:
            track_x, track_y = (float(part.strip()) for part in args.tracking_point.split(",", maxsplit=1))
        except (ValueError, TypeError) as error:
            raise ValueError("--tracking-point deve usar coordenadas de origem x,y.") from error
        effect["sourcePoint"] = {"x": track_x, "y": track_y}
    if args.tracking_fps is not None and effect["id"] == "point-tracking-overlay":
        effect["analysisFps"] = args.tracking_fps
    if args.marker_label is not None and effect["id"] == "point-tracking-overlay":
        effect["markerLabel"] = args.marker_label
    if args.hand_sides and effect["id"] == "hand-tracking-overlay":
        effect.setdefault("tracking", {})["sides"] = list(args.hand_sides)
    if args.hands_model_sha256 and effect["id"] == "hand-tracking-overlay":
        if not re.fullmatch(r"[0-9a-fA-F]{64}", args.hands_model_sha256):
            raise ValueError("--hands-model-sha256 deve conter 64 caracteres hexadecimais.")
        effect.setdefault("tracking", {})["modelSha256"] = args.hands_model_sha256.lower()
    if args.depth_sample_fps is not None and effect["id"] == "depth-map-look":
        effect["sampleFps"] = args.depth_sample_fps
    if args.depth_look is not None and effect["id"] == "depth-map-look":
        effect["look"] = args.depth_look
    if args.rgb_edge_file:
        if effect["id"] != "rgb-edge-look":
            raise ValueError("--rgb-edge-file só se aplica a rgb-edge-look.")
        rgb_edge_path = Path(args.rgb_edge_file).expanduser().resolve()
        if not rgb_edge_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do contorno RGB não encontrado: {rgb_edge_path}")
        if rgb_edge_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do contorno RGB excede o limite local de 1 MB.")
        config = read_json(rgb_edge_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do contorno RGB deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": rgb_edge_path.name, "sha256": sha256(rgb_edge_path)}
    if args.plane_map_file:
        if effect["id"] != "plane-mapped-text":
            raise ValueError("--plane-map-file só se aplica a plane-mapped-text.")
        plane_path = Path(args.plane_map_file).expanduser().resolve()
        if not plane_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do mapeamento de plano não encontrado: {plane_path}")
        if plane_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do mapeamento de plano excede o limite local de 1 MB.")
        config = read_json(plane_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do mapeamento de plano deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": plane_path.name, "sha256": sha256(plane_path)}
    if args.hands_file:
        if effect["id"] != "hand-tracking-overlay":
            raise ValueError("--hands-file só se aplica a hand-tracking-overlay.")
        hands_path = Path(args.hands_file).expanduser().resolve()
        if not hands_path.is_file():
            raise FileNotFoundError(f"Arquivo de landmarks de mãos não encontrado: {hands_path}")
        if hands_path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("O arquivo de landmarks de mãos excede o limite local de 64 MB.")
        raw_hands = read_json(hands_path)
        if not isinstance(raw_hands, list) or not raw_hands or any(not isinstance(frame, dict) for frame in raw_hands):
            raise ValueError("--hands-file deve conter uma lista não vazia de amostras Heditor track_hands.")
        track_destination = project / "analysis/hand-tracking/imported-track.json"
        track_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(hands_path, track_destination)
        tracking = effect.setdefault("tracking", {"analysisFps": 15, "maxHands": 2, "sides": ["Left", "Right"]})
        if not isinstance(tracking, dict):
            raise ValueError("hand-tracking-overlay.tracking deve ser um objeto JSON.")
        tracking["trackFile"] = track_destination.relative_to(project).as_posix()
        tracking["trackSha256"] = sha256(track_destination)
        effect["configSource"] = {"fileName": hands_path.name, "sha256": sha256(hands_path)}
    if args.scene_id is not None and effect["id"] == "threejs-physics-scene":
        effect["sceneId"] = args.scene_id
    if args.matte_text is not None:
        if effect["id"] != "text-behind-subject":
            raise ValueError("--matte-text só se aplica a text-behind-subject.")
        effect["text"] = args.matte_text
    if args.captions_file:
        if effect["id"] != "kinetic-captions":
            raise ValueError("--captions-file só se aplica a kinetic-captions.")
        captions_path = Path(args.captions_file).expanduser().resolve()
        if not captions_path.is_file():
            raise FileNotFoundError(f"Arquivo de legendas temporizadas não encontrado: {captions_path}")
        cues, caption_source = load_caption_cues(
            captions_path, float(job["sourceSegment"]["sourceStart"]),
            float(job["sourceSegment"]["duration"]), args.captions_timebase,
            args.caption_hold,
        )
        active_audio_source = timeline_source(project, job)
        caption_source["renderAudioSource"] = {
            "path": active_audio_source.relative_to(project).as_posix(),
            "sha256": sha256(active_audio_source),
            "sourceSegment": copy.deepcopy(job["sourceSegment"]),
        }
        metadata_path = captions_path.with_suffix(".meta.json")
        if metadata_path.is_file():
            metadata = read_json(metadata_path)
            metadata_source = metadata.get("source")
            metadata_source_path = project_asset(project, str(metadata_source or ""), "origem da transcrição")
            if not metadata_source_path.is_file() or sha256(metadata_source_path) != metadata.get("sourceSha256"):
                raise ValueError(
                    "A transcrição não corresponde mais à mídia registrada no .meta.json. "
                    "Transcreva novamente a fonte montada antes de aplicar legendas."
                )
            caption_source["transcriptionMetadata"] = {
                "status": "verified",
                "fileName": metadata_path.name,
                "sha256": sha256(metadata_path),
                "source": metadata_source,
                "sourceSha256": metadata.get("sourceSha256"),
                "sourceSegment": metadata.get("sourceSegment"),
                "engine": metadata.get("engine"),
                "model": metadata.get("model"),
                "languageDetected": metadata.get("languageDetected"),
            }
        else:
            caption_source["transcriptionMetadata"] = {"status": "not-found"}
        effect["cues"] = cues
        effect["captionSource"] = caption_source
        effect["captionHold"] = args.caption_hold
        effect.pop("activeTextColor", None)
        effect.pop("activeBackgroundColor", None)
    if args.audio_energy_file:
        if effect["id"] != "audio-reactive-visualizer":
            raise ValueError("--audio-energy-file só se aplica a audio-reactive-visualizer.")
        input_path = Path(args.audio_energy_file).expanduser().resolve()
        if not input_path.is_file() or input_path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("Arquivo local de análise de energia ausente ou acima de 32 MB.")
        energy = read_json(input_path)
        if not isinstance(energy, dict) or energy.get("schemaVersion") != 1 or energy.get("algorithm") != "rfft-log-30band-v1":
            raise ValueError("--audio-energy-file deve conter uma análise CineFlux rfft-log-30band-v1.")
        analysis_dir = project / "analysis/audio-energy"
        analysis_dir.mkdir(parents=True, exist_ok=True)
        energy_hash = sha256(input_path)
        destination = analysis_dir / f"imported-energy-{energy_hash[:16]}.json"
        if input_path.resolve() != destination.resolve():
            shutil.copy2(input_path, destination)
        effect["energyData"] = {"file": destination.relative_to(project).as_posix(), "sha256": sha256(destination)}
    if args.audio_cues_file:
        if effect["id"] != "audio-reactive-visualizer":
            raise ValueError("--audio-cues-file só se aplica a audio-reactive-visualizer.")
        input_path = Path(args.audio_cues_file).expanduser().resolve()
        if not input_path.is_file() or input_path.stat().st_size > 1024 * 1024:
            raise ValueError("Arquivo JSON local de cues ECG ausente ou acima de 1 MB.")
        cue_document = read_json(input_path)
        cues = cue_document.get("cues") if isinstance(cue_document, dict) else cue_document
        if not isinstance(cues, list):
            raise ValueError("--audio-cues-file deve conter um array de cues ou um objeto com cues.")
        analysis_dir = project / "analysis/audio-energy"
        analysis_dir.mkdir(parents=True, exist_ok=True)
        cue_hash = sha256(input_path)
        destination = analysis_dir / f"imported-ecg-cues-{cue_hash[:16]}.json"
        if input_path.resolve() != destination.resolve():
            shutil.copy2(input_path, destination)
        effect["ecgCues"] = cues
        effect["ecgCuesSource"] = {"file": destination.relative_to(project).as_posix(), "sha256": sha256(destination)}
    if args.cards_file:
        if effect["id"] != "animated-cards":
            raise ValueError("--cards-file só se aplica a animated-cards.")
        cards_path = Path(args.cards_file).expanduser().resolve()
        if not cards_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de cartões não encontrado: {cards_path}")
        if cards_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de cartões excede o limite local de 1 MB.")
        cards = read_json(cards_path)
        if not isinstance(cards, list):
            raise ValueError("O arquivo JSON de cartões deve conter um array.")
        effect["cards"] = cards
        effect["cardSource"] = {"fileName": cards_path.name, "sha256": sha256(cards_path)}
    if args.phone_counters_file:
        if effect["id"] != "phone-counters":
            raise ValueError("--phone-counters-file só se aplica a phone-counters.")
        counters_path = Path(args.phone_counters_file).expanduser().resolve()
        if not counters_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de phone-counters não encontrado: {counters_path}")
        if counters_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de phone-counters excede o limite local de 1 MB.")
        stats = read_json(counters_path)
        if not isinstance(stats, list):
            raise ValueError("O arquivo JSON de phone-counters deve conter um array de métricas.")
        effect["stats"] = stats
        effect["counterSource"] = {"fileName": counters_path.name, "sha256": sha256(counters_path)}
    if args.notifications_file:
        if effect["id"] != "floating-notification":
            raise ValueError("--notifications-file só se aplica a floating-notification.")
        notifications_path = Path(args.notifications_file).expanduser().resolve()
        if not notifications_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de notificações não encontrado: {notifications_path}")
        if notifications_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de notificações excede o limite local de 1 MB.")
        notifications = read_json(notifications_path)
        if not isinstance(notifications, list):
            raise ValueError("O arquivo JSON de notificações deve conter um array.")
        effect["items"] = notifications
        effect["notificationSource"] = {"fileName": notifications_path.name, "sha256": sha256(notifications_path)}
    if args.css3d_file:
        if effect["id"] != "css-3d-card":
            raise ValueError("--css3d-file só se aplica a css-3d-card.")
        css3d_path = Path(args.css3d_file).expanduser().resolve()
        if not css3d_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do cartão 3D CSS não encontrado: {css3d_path}")
        if css3d_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do cartão 3D CSS excede o limite local de 1 MB.")
        content = read_json(css3d_path)
        if not isinstance(content, dict):
            raise ValueError("O arquivo JSON do cartão 3D CSS deve conter um objeto.")
        effect["content"] = content
        effect["contentSource"] = {"fileName": css3d_path.name, "sha256": sha256(css3d_path)}
        if content.get("mode") == "full-frame-glass-slab" and args.effect_label is None:
            effect["label"] = "D15 · PLACA DE VIDRO INTEGRAL"
    if args.headline_file:
        if effect["id"] != "newspaper-headline":
            raise ValueError("--headline-file só se aplica a newspaper-headline.")
        headline_path = Path(args.headline_file).expanduser().resolve()
        if not headline_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON da manchete editorial não encontrado: {headline_path}")
        if headline_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON da manchete editorial excede o limite local de 1 MB.")
        content = read_json(headline_path)
        if not isinstance(content, dict):
            raise ValueError("O arquivo JSON da manchete editorial deve conter um objeto.")
        effect["content"] = content
        effect["contentSource"] = {"fileName": headline_path.name, "sha256": sha256(headline_path)}
    if args.orbit_file:
        if effect["id"] != "orbit-animation":
            raise ValueError("--orbit-file só se aplica a orbit-animation.")
        orbit_path = Path(args.orbit_file).expanduser().resolve()
        if not orbit_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON da órbita não encontrado: {orbit_path}")
        if orbit_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON da órbita excede o limite local de 1 MB.")
        config = read_json(orbit_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON da órbita deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": orbit_path.name, "sha256": sha256(orbit_path)}
    if args.timelapse_file:
        if effect["id"] != "time-lapse-dawn":
            raise ValueError("--timelapse-file só se aplica a time-lapse-dawn.")
        timelapse_path = Path(args.timelapse_file).expanduser().resolve()
        if not timelapse_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do time-lapse não encontrado: {timelapse_path}")
        if timelapse_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do time-lapse excede o limite local de 1 MB.")
        config = read_json(timelapse_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do time-lapse deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": timelapse_path.name, "sha256": sha256(timelapse_path)}
    if args.letter_title_file:
        if effect["id"] != "letter-by-letter-title":
            raise ValueError("--letter-title-file só se aplica a letter-by-letter-title.")
        title_path = Path(args.letter_title_file).expanduser().resolve()
        if not title_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do título letra a letra não encontrado: {title_path}")
        if title_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do título letra a letra excede o limite local de 1 MB.")
        config = read_json(title_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do título letra a letra deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": title_path.name, "sha256": sha256(title_path)}
    if args.text_plugin_file:
        if effect["id"] != "gsap-text-plugin":
            raise ValueError("--text-plugin-file só se aplica a gsap-text-plugin.")
        text_plugin_path = Path(args.text_plugin_file).expanduser().resolve()
        if not text_plugin_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do TextPlugin não encontrado: {text_plugin_path}")
        if text_plugin_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do TextPlugin excede o limite local de 1 MB.")
        config = read_json(text_plugin_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do TextPlugin deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": text_plugin_path.name, "sha256": sha256(text_plugin_path)}
    if args.title_zoom_file:
        if effect["id"] != "title-zoom":
            raise ValueError("--title-zoom-file só se aplica a title-zoom.")
        title_path = Path(args.title_zoom_file).expanduser().resolve()
        if not title_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do zoom tipográfico não encontrado: {title_path}")
        if title_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do zoom tipográfico excede o limite local de 1 MB.")
        config = read_json(title_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do zoom tipográfico deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": title_path.name, "sha256": sha256(title_path)}
    if args.video_inset_file:
        if effect["id"] != "video-inset-morph":
            raise ValueError("--video-inset-file só se aplica a video-inset-morph.")
        inset_path = Path(args.video_inset_file).expanduser().resolve()
        if not inset_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do video-inset-morph não encontrado: {inset_path}")
        if inset_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do video-inset-morph excede o limite local de 1 MB.")
        config = read_json(inset_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do video-inset-morph deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": inset_path.name, "sha256": sha256(inset_path)}
    if args.proof_window_file:
        if effect["id"] != "proof-window-layout":
            raise ValueError("--proof-window-file só se aplica a proof-window-layout.")
        proof_config_path = Path(args.proof_window_file).expanduser().resolve()
        if not proof_config_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON da janela de prova não encontrado: {proof_config_path}")
        if proof_config_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON da janela de prova excede o limite local de 1 MB.")
        config = read_json(proof_config_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON da janela de prova deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": proof_config_path.name, "sha256": sha256(proof_config_path)}
    if args.proof_fullscreen_file:
        if effect["id"] != "proof-fullscreen-layout":
            raise ValueError("--proof-fullscreen-file só se aplica a proof-fullscreen-layout.")
        proof_config_path = Path(args.proof_fullscreen_file).expanduser().resolve()
        if not proof_config_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON da prova em tela cheia não encontrado: {proof_config_path}")
        if proof_config_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON da prova em tela cheia excede o limite local de 1 MB.")
        config = read_json(proof_config_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON da prova em tela cheia deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": proof_config_path.name, "sha256": sha256(proof_config_path)}
    if args.svg_motion_file:
        if effect["id"] != "svg-motion":
            raise ValueError("--svg-motion-file só se aplica a svg-motion.")
        svg_motion_path = Path(args.svg_motion_file).expanduser().resolve()
        if not svg_motion_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do desenho SVG não encontrado: {svg_motion_path}")
        if svg_motion_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de svg-motion excede o limite local de 1 MB.")
        config = read_json(svg_motion_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de svg-motion deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": svg_motion_path.name, "sha256": sha256(svg_motion_path)}
    if args.motion_path_file:
        if effect["id"] != "motion-path":
            raise ValueError("--motion-path-file só se aplica a motion-path.")
        motion_path_path = Path(args.motion_path_file).expanduser().resolve()
        if not motion_path_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do MotionPath não encontrado: {motion_path_path}")
        if motion_path_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do MotionPath excede o limite local de 1 MB.")
        config = read_json(motion_path_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do MotionPath deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": motion_path_path.name, "sha256": sha256(motion_path_path)}
    if args.ease_pack_file:
        if effect["id"] != "gsap-ease-pack":
            raise ValueError("--ease-pack-file só se aplica a gsap-ease-pack.")
        ease_pack_path = Path(args.ease_pack_file).expanduser().resolve()
        if not ease_pack_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de gsap-ease-pack não encontrado: {ease_pack_path}")
        if ease_pack_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de gsap-ease-pack excede o limite local de 1 MB.")
        config = read_json(ease_pack_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de gsap-ease-pack deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": ease_pack_path.name, "sha256": sha256(ease_pack_path)}
    if args.physics_2d_file:
        if effect["id"] != "gsap-physics-2d":
            raise ValueError("--physics-2d-file só se aplica a gsap-physics-2d.")
        physics_2d_path = Path(args.physics_2d_file).expanduser().resolve()
        if not physics_2d_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de gsap-physics-2d não encontrado: {physics_2d_path}")
        if physics_2d_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de gsap-physics-2d excede o limite local de 1 MB.")
        config = read_json(physics_2d_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de gsap-physics-2d deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": physics_2d_path.name, "sha256": sha256(physics_2d_path)}
    if args.scramble_text_file:
        if effect["id"] != "deterministic-scramble-text":
            raise ValueError("--scramble-text-file só se aplica a deterministic-scramble-text.")
        scramble_text_path = Path(args.scramble_text_file).expanduser().resolve()
        if not scramble_text_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de deterministic-scramble-text não encontrado: {scramble_text_path}")
        if scramble_text_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de deterministic-scramble-text excede o limite local de 1 MB.")
        config = read_json(scramble_text_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de deterministic-scramble-text deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": scramble_text_path.name, "sha256": sha256(scramble_text_path)}
    if args.parallax_file:
        if effect["id"] != "parallax-2p5d":
            raise ValueError("--parallax-file só se aplica a parallax-2p5d.")
        parallax_path = Path(args.parallax_file).expanduser().resolve()
        if not parallax_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do parallax não encontrado: {parallax_path}")
        if parallax_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do parallax excede o limite local de 1 MB.")
        config = read_json(parallax_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do parallax deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": parallax_path.name, "sha256": sha256(parallax_path)}
    if args.depth_photo_parallax_file:
        if effect["id"] != "depth-photo-parallax":
            raise ValueError("--depth-photo-parallax-file só se aplica a depth-photo-parallax.")
        depth_photo_path = Path(args.depth_photo_parallax_file).expanduser().resolve()
        if not depth_photo_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de depth-photo-parallax não encontrado: {depth_photo_path}")
        if depth_photo_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de depth-photo-parallax excede 1 MB.")
        config = read_json(depth_photo_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de depth-photo-parallax deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": depth_photo_path.name, "sha256": sha256(depth_photo_path)}
    if args.ai_reveal_file:
        if effect["id"] != "ai-reveal-split":
            raise ValueError("--ai-reveal-file só se aplica a ai-reveal-split.")
        ai_reveal_path = Path(args.ai_reveal_file).expanduser().resolve()
        if not ai_reveal_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do split/wipe não encontrado: {ai_reveal_path}")
        if ai_reveal_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do split/wipe excede o limite local de 1 MB.")
        config = read_json(ai_reveal_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do split/wipe deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": ai_reveal_path.name, "sha256": sha256(ai_reveal_path)}
    if args.stamp_file:
        if effect["id"] != "kinetic-stamp":
            raise ValueError("--stamp-file só se aplica a kinetic-stamp.")
        stamp_path = Path(args.stamp_file).expanduser().resolve()
        if not stamp_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do carimbo não encontrado: {stamp_path}")
        if stamp_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do carimbo excede o limite local de 1 MB.")
        config = read_json(stamp_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do carimbo deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": stamp_path.name, "sha256": sha256(stamp_path)}
    if args.whip_pan_file:
        if effect["id"] != "whip-pan-burst":
            raise ValueError("--whip-pan-file só se aplica a whip-pan-burst.")
        whip_pan_path = Path(args.whip_pan_file).expanduser().resolve()
        if not whip_pan_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON do whip pan não encontrado: {whip_pan_path}")
        if whip_pan_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON do whip pan excede o limite local de 1 MB.")
        config = read_json(whip_pan_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON do whip pan deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": whip_pan_path.name, "sha256": sha256(whip_pan_path)}
    if args.reticle_zoom_file:
        if effect["id"] != "reticle-zoom":
            raise ValueError("--reticle-zoom-file só se aplica a reticle-zoom.")
        reticle_path = Path(args.reticle_zoom_file).expanduser().resolve()
        if not reticle_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de reticle-zoom não encontrado: {reticle_path}")
        if reticle_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de reticle-zoom excede o limite local de 1 MB.")
        config = read_json(reticle_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de reticle-zoom deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": reticle_path.name, "sha256": sha256(reticle_path)}
    if args.crt_monitor_file:
        if effect["id"] != "crt-monitor-frame":
            raise ValueError("--crt-monitor-file só se aplica a crt-monitor-frame.")
        crt_path = Path(args.crt_monitor_file).expanduser().resolve()
        if not crt_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de crt-monitor-frame não encontrado: {crt_path}")
        if crt_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de crt-monitor-frame excede o limite local de 1 MB.")
        config = read_json(crt_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de crt-monitor-frame deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": crt_path.name, "sha256": sha256(crt_path)}
    if args.channel_switch_file:
        if effect["id"] != "crt-channel-switch":
            raise ValueError("--channel-switch-file só se aplica a crt-channel-switch.")
        channel_switch_path = Path(args.channel_switch_file).expanduser().resolve()
        if not channel_switch_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de crt-channel-switch não encontrado: {channel_switch_path}")
        if channel_switch_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de crt-channel-switch excede o limite local de 1 MB.")
        config = read_json(channel_switch_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de crt-channel-switch deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": channel_switch_path.name, "sha256": sha256(channel_switch_path)}
    if args.runway_file:
        if effect["id"] != "runway-clearance":
            raise ValueError("--runway-file só se aplica a runway-clearance.")
        runway_path = Path(args.runway_file).expanduser().resolve()
        if not runway_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de runway-clearance não encontrado: {runway_path}")
        if runway_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de runway-clearance excede o limite local de 1 MB.")
        config = read_json(runway_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de runway-clearance deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": runway_path.name, "sha256": sha256(runway_path)}
    if args.declaration_file:
        if effect["id"] != "data-exit-declaration":
            raise ValueError("--declaration-file só se aplica a data-exit-declaration.")
        declaration_path = Path(args.declaration_file).expanduser().resolve()
        if not declaration_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de data-exit-declaration não encontrado: {declaration_path}")
        if declaration_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de data-exit-declaration excede o limite local de 1 MB.")
        config = read_json(declaration_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de data-exit-declaration deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": declaration_path.name, "sha256": sha256(declaration_path)}
    if args.inspection_file:
        if effect["id"] != "data-inspection":
            raise ValueError("--inspection-file só se aplica a data-inspection.")
        inspection_path = Path(args.inspection_file).expanduser().resolve()
        if not inspection_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de data-inspection não encontrado: {inspection_path}")
        if inspection_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de data-inspection excede o limite local de 1 MB.")
        config = read_json(inspection_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de data-inspection deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": inspection_path.name, "sha256": sha256(inspection_path)}
    if args.route_file:
        if effect["id"] != "data-route":
            raise ValueError("--route-file só se aplica a data-route.")
        route_path = Path(args.route_file).expanduser().resolve()
        if not route_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de data-route não encontrado: {route_path}")
        if route_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de data-route excede o limite local de 1 MB.")
        config = read_json(route_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de data-route deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": route_path.name, "sha256": sha256(route_path)}
    if args.split_flap_file:
        if effect["id"] != "split-flap-board":
            raise ValueError("--split-flap-file só se aplica a split-flap-board.")
        split_flap_path = Path(args.split_flap_file).expanduser().resolve()
        if not split_flap_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de split-flap-board não encontrado: {split_flap_path}")
        if split_flap_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de split-flap-board excede o limite local de 1 MB.")
        config = read_json(split_flap_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de split-flap-board deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": split_flap_path.name, "sha256": sha256(split_flap_path)}
    if args.role_tint_file:
        if effect["id"] != "crt-role-tint":
            raise ValueError("--role-tint-file só se aplica a crt-role-tint.")
        role_tint_path = Path(args.role_tint_file).expanduser().resolve()
        if not role_tint_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de crt-role-tint não encontrado: {role_tint_path}")
        if role_tint_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de crt-role-tint excede o limite local de 1 MB.")
        config = read_json(role_tint_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de crt-role-tint deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": role_tint_path.name, "sha256": sha256(role_tint_path)}
    if args.power_off_file:
        if effect["id"] != "crt-power-off-cta":
            raise ValueError("--power-off-file só se aplica a crt-power-off-cta.")
        power_off_path = Path(args.power_off_file).expanduser().resolve()
        if not power_off_path.is_file():
            raise FileNotFoundError(f"Arquivo JSON de crt-power-off-cta não encontrado: {power_off_path}")
        if power_off_path.stat().st_size > 1024 * 1024:
            raise ValueError("O arquivo JSON de crt-power-off-cta excede o limite local de 1 MB.")
        config = read_json(power_off_path)
        if not isinstance(config, dict):
            raise ValueError("O arquivo JSON de crt-power-off-cta deve conter um objeto.")
        effect["config"] = config
        effect["configSource"] = {"fileName": power_off_path.name, "sha256": sha256(power_off_path)}
    if args.focus_blur_radius is not None:
        if effect["id"] != "digital-rack-focus":
            raise ValueError("--focus-blur-radius só se aplica a digital-rack-focus.")
        effect["blurRadius"] = args.focus_blur_radius
    if args.focus_ramp_duration is not None:
        if effect["id"] != "digital-rack-focus":
            raise ValueError("--focus-ramp-duration só se aplica a digital-rack-focus.")
        effect["focusDuration"] = args.focus_ramp_duration
    caption_parameters = {
        "skin": args.caption_skin,
        "speaker": args.caption_speaker,
        "fontSize": args.caption_font_size,
        "bottom": args.caption_bottom,
        "maxWidth": args.caption_max_width,
        "activeColor": args.caption_active_color,
    }
    if any(value is not None for value in caption_parameters.values()):
        if effect["id"] != "kinetic-captions":
            raise ValueError("--caption-* só se aplica a kinetic-captions.")
        for key, value in caption_parameters.items():
            if value is not None:
                effect[key] = value
        if args.caption_skin is not None and args.caption_active_color is None:
            effect["activeColor"] = "#ffb000" if args.caption_skin == "radio-transmission" else "#caff62"
    if args.caption_hold != 0.45 and not args.captions_file:
        raise ValueError("Ajustar --caption-hold requer importar --captions-file para recalcular os grupos.")
    if args.scale is not None:
        if effect["id"] != "digital-punch-in":
            raise ValueError("--scale só se aplica a digital-punch-in.")
        effect["peakScale"] = args.scale
        effect["settleScale"] = min(effect["settleScale"], args.scale)
    if args.effect_start is not None:
        effect["timelineStart"] = args.effect_start
    if args.effect_duration is not None:
        effect["duration"] = args.effect_duration
    if args.effect_label is not None:
        effect["label"] = args.effect_label
    morph_changes = {
        "sourcePath": args.morph_source_path,
        "targetPath": args.morph_target_path,
        "ease": args.morph_ease,
        "sourceLabel": args.morph_source_label,
        "targetLabel": args.morph_target_label,
    }
    if any(value is not None for value in morph_changes.values()):
        if effect["id"] != "svg-morph":
            raise ValueError("Parâmetros --morph-* só se aplicam a svg-morph.")
        for key, value in morph_changes.items():
            if value is not None:
                effect[key] = value
    current_music = job["audio"].get("backgroundMusic")
    if args.remove_music and args.music_track:
        raise ValueError("Use --remove-music ou --music-track em uma revisão, não os dois.")
    if args.remove_music:
        if not current_music:
            raise ValueError("O trabalho não tem música para remover.")
        job["audio"]["backgroundMusic"] = None
    elif args.music_track:
        inspected_music = inspect_user_music(
            args.music_track,
            gain_db=args.music_gain_db if args.music_gain_db is not None else float((current_music or {}).get("gainDb", -24)),
            fade_in=args.music_fade_in if args.music_fade_in is not None else float((current_music or {}).get("fadeInSeconds", 0.4)),
            fade_out=args.music_fade_out if args.music_fade_out is not None else float((current_music or {}).get("fadeOutSeconds", 0.8)),
            loop=args.music_loop if args.music_loop is not None else bool((current_music or {}).get("loop", True)),
        )
        job["audio"]["backgroundMusic"] = prepare_user_music(project, inspected_music)
    elif any(value is not None for value in (args.music_gain_db, args.music_fade_in, args.music_fade_out, args.music_loop)):
        if not current_music:
            raise ValueError("Informe --music-track antes de ajustar ganho ou fades.")
        if args.music_gain_db is not None:
            current_music["gainDb"] = args.music_gain_db
        if args.music_fade_in is not None:
            current_music["fadeInSeconds"] = args.music_fade_in
        if args.music_fade_out is not None:
            current_music["fadeOutSeconds"] = args.music_fade_out
        if args.music_loop is not None:
            current_music["loop"] = args.music_loop
    store_job_effect(job, effect_index, effect)
    job["revision"] = int(job.get("revision", 1)) + 1
    job.setdefault("revisionHistory", []).append({
        "revision": job["revision"],
        "at": utc_now(),
        "reason": args.reason,
        "before": before_snapshot,
        "after": copy.deepcopy(effect),
        "audioBefore": audio_before,
        "audioAfter": copy.deepcopy(job["audio"]),
    })
    validate_job(project, job)
    write_json(project / "job.json", job)
    cmd_render(args, "preview")


def cmd_verify(args: argparse.Namespace) -> None:
    project = ensure_project_path(args.project)
    version_dir = project / "versions" / args.version
    report_path = version_dir / "report.json"
    if not report_path.is_file():
        raise FileNotFoundError(f"Relatório da versão ausente: {report_path}")
    report = read_json(report_path)
    version_job_path = version_dir / "job.json"
    job = read_json(version_job_path) if version_job_path.is_file() else load_job(project)
    validate_job(project, job)
    mode = report.get("mode")
    output = version_dir / ("exports/final.mp4" if mode == "final" else "previews/preview.mp4")
    composition_source = version_dir / "composition/index.html"
    if not composition_source.is_file() or not output.is_file():
        raise FileNotFoundError("A composição ou o MP4 da versão estão ausentes.")
    markup = composition_source.read_text(encoding="utf-8")
    if mode == "final":
        assert_no_visible_brand_or_test_label(markup)
    if mode == "preview" and job.get("testLabelInPreview"):
        for effect in job["effects"]:
            expected_label = effect.get("label") or EFFECT_LABELS[effect["id"]]
            label_present = expected_label in visible_text(markup)
            if effect["id"] == "kinetic-captions":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addKineticCaptions" in markup)
            if effect["id"] == "phone-counters":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addPhoneCounters" in markup)
            if effect["id"] == "animated-cards":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addAnimatedCards" in markup)
            if effect["id"] == "floating-notification":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addFloatingNotifications" in markup)
            if effect["id"] == "css-3d-card":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addCss3dCard" in markup)
            if effect["id"] == "newspaper-headline":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addEditorialHeadline" in markup)
            if effect["id"] == "orbit-animation":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addOrbitAnimation" in markup)
            if effect["id"] == "time-lapse-dawn":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addTimeLapseDawn" in markup)
            if effect["id"] == "letter-by-letter-title":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addLetterByLetterTitle" in markup)
            if effect["id"] == "gsap-text-plugin":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addGsapTextPlugin" in markup)
            if effect["id"] == "title-zoom":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addTitleZoom" in markup)
            if effect["id"] == "video-inset-morph":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addVideoInsetMorph" in markup)
            if effect["id"] == "proof-window-layout":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addProofWindowLayout" in markup)
            if effect["id"] == "proof-fullscreen-layout":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addProofFullscreenLayout" in markup)
            if effect["id"] == "svg-motion":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addSvgMotion" in markup)
            if effect["id"] == "motion-path":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addMotionPath" in markup)
            if effect["id"] == "gsap-ease-pack":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addGsapEasePack" in markup)
            if effect["id"] == "gsap-physics-2d":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addGsapPhysics2D" in markup)
            if effect["id"] == "deterministic-scramble-text":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addDeterministicScrambleText" in markup)
            if effect["id"] == "kinetic-stamp":
                label_setting = '"effectLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addKineticStamp" in markup)
            if effect["id"] == "whip-pan-burst":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addWhipPanBurst" in markup)
            if effect["id"] == "reticle-zoom":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addReticleZoom" in markup)
            if effect["id"] == "crt-monitor-frame":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addCrtMonitorFrame" in markup)
            if effect["id"] == "crt-channel-switch":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addCrtChannelSwitch" in markup)
            if effect["id"] == "runway-clearance":
                label_present = label_present or (expected_label in visible_text(markup) and 'id="cf-runway-test-label"' in markup)
            if effect["id"] == "data-exit-declaration":
                label_present = label_present or (expected_label in visible_text(markup) and 'id="cf-data-exit-test-label"' in markup)
            if effect["id"] == "data-route":
                label_present = label_present or (expected_label in visible_text(markup) and 'id="cf-data-route-test-label"' in markup)
            if effect["id"] == "data-inspection":
                label_present = label_present or (expected_label in visible_text(markup) and 'id="cf-data-inspection-test-label"' in markup)
            if effect["id"] == "split-flap-board":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addSplitFlapBoard" in markup)
            if effect["id"] == "crt-role-tint":
                label_present = label_present or (expected_label in markup and 'id="cf-role-tint-label"' in markup)
            if effect["id"] == "crt-power-off-cta":
                label_setting = '"testLabel":' + inline_json(expected_label)
                label_present = label_present or ((label_setting in markup or expected_label in markup) and "CineFluxEffects.addSplitFlapBoard" in markup)
            if not label_present:
                raise RuntimeError("A prévia de teste não identifica o efeito aplicado.")
    source = timeline_source(project, job)
    source_has_audio = any(stream.get("codec_type") == "audio" for stream in ffprobe(source).get("streams", []))
    result = validate_output(output, source, job, source_has_audio, version_dir)
    report["postReview"] = {"status": "passed", "checkedAt": utc_now(), "technical": result}
    write_json(report_path, report)
    edition_report = write_edition_report(output, job, report)
    print(f"Verificação da versão {args.version} passou: {output}")
    print(f"Áudio sincronizado: {result['audioSync'].get('status')} (lag {result['audioSync'].get('lagSeconds', 'n/a')} s)")
    print(f"Relatório legível atualizado: {edition_report}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fluxo local e versionado de edição CineFlux.")
    sub = parser.add_subparsers(dest="command", required=True)
    edl_propose = sub.add_parser("propose-edl", help="Propõe cortes de pausas pelo Herk, sem renderizar nem aplicar automaticamente.")
    edl_propose.add_argument("--project", required=True)
    edl_propose.add_argument("--transcript", help="Transcrição local do trabalho; por padrão usa a mais recente.")
    edl_propose.add_argument("--gap", type=float, default=0.55)
    edl_propose.add_argument("--head-pad", type=float, default=0.22)
    edl_propose.add_argument("--tail-pad", type=float, default=0.34)
    edl_propose.set_defaults(func=cmd_propose_edl)

    edl_review = sub.add_parser("review-edl", help="Registra as decisões humanas para cada corte sugerido.")
    edl_review.add_argument("--project", required=True)
    edl_review.add_argument("--edl", help="Caminho relativo à pasta do trabalho; por padrão usa a última proposta.")
    edl_review.add_argument("--cut-decision", action="append", help="Decisão repetível no formato cut-01=cut ou cut-01=keep.")
    edl_review.add_argument("--approve-suggested", action="store_true", help="Aprova todos os cortes sugeridos após revisão explícita.")
    edl_review.add_argument("--reject-suggested", action="store_true", help="Preserva todos os intervalos sugeridos.")
    edl_review.add_argument("--reviewer", default="local-review")
    edl_review.set_defaults(func=cmd_review_edl)

    edl_apply = sub.add_parser("apply-edl", help="Aplica uma EDL aprovada, preserva a origem e remapeia o relógio do job.")
    edl_apply.add_argument("--project", required=True)
    edl_apply.add_argument("--edl", help="Caminho relativo à pasta do trabalho; por padrão usa a última proposta.")
    edl_apply.set_defaults(func=cmd_apply_edl)

    edl_revert = sub.add_parser("revert-edl", help="Restaura a configuração imediatamente anterior à EDL sem apagar arquivos.")
    edl_revert.add_argument("--project", required=True)
    edl_revert.add_argument("--edl", help="Caminho relativo à pasta do trabalho; por padrão usa a EDL aplicada.")
    edl_revert.set_defaults(func=cmd_revert_edl)

    transcribe = sub.add_parser("transcribe", help="Transcreve localmente o trecho do trabalho com faster-whisper small.")
    transcribe.add_argument("--project", required=True)
    transcribe.add_argument("--language", help="Código de idioma, por exemplo pt; omita para detecção automática.")
    transcribe.set_defaults(func=cmd_transcribe)

    audio_energy = sub.add_parser("audio-energy", help="Analisa localmente a energia de voz por quadro e gera 30 bandas determinísticas.")
    audio_energy.add_argument("--project", required=True)
    audio_energy.add_argument("--fps", type=int, choices=(24, 25, 30, 60), help="Usa o FPS do perfil do job quando omitido.")
    audio_energy.set_defaults(func=cmd_analyze_audio_energy)

    init = sub.add_parser("init", help="Inspeciona a origem e cria um trabalho local.")
    init.add_argument("--source", required=True, help="Arquivo de vídeo local.")
    init.add_argument("--project", required=True, help="Pasta nova dentro de work/cineflux-flow.")
    init.add_argument("--project-id", default="cineflux-local-edit")
    init.add_argument("--style-preset", help="Slug do preset ou ID ST01–ST49 para registrar no job; não injeta efeitos automaticamente.")
    init.add_argument("--use-editing-profile", action="store_true", help="Registra que a skill carregou .agents/skills/cineflux/meu-estilo.md para este trabalho.")
    init.add_argument("--no-effect", action="store_true", help="Começa sem efeito; use quando nenhum efeito apoiar a narrativa.")
    init.add_argument("--request", default="Demonstrar o efeito digital punch-in em uma prévia curta.")
    init.add_argument("--source-start", type=float, default=0.0)
    init.add_argument("--duration", type=float, required=True)
    init.add_argument("--effect-start", type=float, default=2.0)
    init.add_argument("--effect-duration", type=float, default=1.25)
    init.add_argument("--scale", type=float, default=1.14)
    init.add_argument("--settle-scale", type=float, default=1.08)
    init.add_argument("--focus-x", type=float, default=50.0)
    init.add_argument("--focus-y", type=float, default=50.0)
    init.add_argument("--width", type=int, default=1080)
    init.add_argument("--height", type=int, default=1920)
    init.add_argument("--fps", type=int, default=30)
    init.add_argument("--music-track", help="Arquivo de música fornecido pelo usuário para mixar com a narração original.")
    init.add_argument("--music-gain-db", type=float, default=-24.0)
    init.add_argument("--music-fade-in", type=float, default=0.4)
    init.add_argument("--music-fade-out", type=float, default=0.8)
    init.add_argument("--music-loop", action=argparse.BooleanOptionalAction, default=True)
    init.set_defaults(func=cmd_init)

    render = sub.add_parser("preview", help="Gera prévia revisável; rótulos de diagnóstico são opcionais.")
    revise = sub.add_parser("revise", help="Registra um ajuste e gera outra prévia, sem sobrescrever versões.")
    final = sub.add_parser("finalize", help="Gera arquivo final sem marca/rótulo de teste adicionado pelo projeto.")
    verify = sub.add_parser("verify", help="Revalida FFprobe, decode, sincronismo de áudio e marcações da versão.")
    for command in (render, revise, final, verify):
        command.add_argument("--project", required=True)
        command.add_argument("--version", required=True)
        command.add_argument("--quality", choices=("draft", "standard", "high"), default="draft")
        command.add_argument("--workers", type=int, choices=range(1, 9), default=2)
    for command in (render, revise, final):
        command.add_argument("--render-timeout-seconds", type=int, default=600, help="Prazo máximo do render HyperFrames (30–86400 s; padrão 600).")
    for command in (render, revise):
        command.add_argument("--diagnostic-labels", action="store_true", help="Insere rótulos de teste nesta prévia, somente para diagnóstico.")
    render.set_defaults(func=lambda args: cmd_render(args, "preview"))
    final.set_defaults(func=lambda args: cmd_render(args, "final"))
    revise.add_argument("--scale", type=float)
    revise.add_argument("--effect-start", type=float)
    revise.add_argument("--effect-duration", type=float)
    revise.add_argument("--effect-label")
    revise.add_argument("--add-effect", action="store_true", help="Acrescenta um adaptador novo sem substituir efeitos existentes; exige --effect-id não duplicado.")
    revise.add_argument("--morph-source-path")
    revise.add_argument("--morph-target-path")
    revise.add_argument("--morph-ease", choices=tuple(sorted(SVG_MORPH_EASES)))
    revise.add_argument("--morph-source-label")
    revise.add_argument("--morph-target-label")
    revise.add_argument("--effect-id", choices=("digital-punch-in", "digital-rack-focus", "animated-cards", "phone-counters", "floating-notification", "css-3d-card", "newspaper-headline", "orbit-animation", "time-lapse-dawn", "letter-by-letter-title", "title-zoom", "video-inset-morph", "proof-window-layout", "proof-fullscreen-layout", "motion-path", "gsap-ease-pack", "gsap-physics-2d", "deterministic-scramble-text", "svg-motion", "svg-morph", "gsap-text-plugin", "parallax-2p5d", "depth-photo-parallax", "ai-reveal-split", "kinetic-stamp", "whip-pan-burst", "reticle-zoom", "crt-monitor-frame", "crt-channel-switch", "runway-clearance", "data-exit-declaration", "data-inspection", "data-route", "crt-role-tint", "crt-power-off-cta", "split-flap-board", "point-tracking-overlay", "hand-tracking-overlay", "plane-mapped-text", "depth-map-look", "rgb-edge-look", "threejs-physics-scene", "threejs-product-occlusion", "audio-reactive-visualizer", "text-behind-subject", "subject-background-reveal", "kinetic-captions"))
    revise.add_argument("--effect-instance", help="instanceId único da ocorrência a revisar quando um adaptador aparece mais de uma vez.")
    revise.add_argument("--matte-text", help="Texto sobreposto atrás do sujeito para o adaptador text-behind-subject.")
    revise.add_argument("--focus-blur-radius", type=float, help="Raio em px do desfoque digital simulado.")
    revise.add_argument("--focus-ramp-duration", type=float, help="Duração, em segundos, da rampa até o pico de blur.")
    revise.add_argument("--captions-file", help="Cues temporizados em JSON ou literal window.CAPTION_CUES; declare o relógio com --captions-timebase.")
    revise.add_argument("--audio-energy-file", help="Análise local rfft-log-30band-v1 gerada por audio-energy.")
    revise.add_argument("--audio-cues-file", help="Array JSON de cues locais para o ECG ilustrativo.")
    revise.add_argument("--cards-file", help="Array JSON de 2 a 4 cartões com title/detail para o adaptador animated-cards.")
    revise.add_argument("--phone-counters-file", help="Array JSON de métricas label/value/suffix para o adaptador phone-counters.")
    revise.add_argument("--notifications-file", help="Array JSON de 1 a 3 notificações editoriais com campos temporizados para floating-notification.")
    revise.add_argument("--css3d-file", help="JSON para css-3d-card; use mode=full-frame-glass-slab para mover o quadro inteiro como placa.")
    revise.add_argument("--headline-file", help="Objeto JSON com section, masthead, headline e deck para newspaper-headline.")
    revise.add_argument("--orbit-file", help="Objeto JSON com center, radius, turns, rotor e itens para orbit-animation.")
    revise.add_argument("--timelapse-file", help="Objeto JSON com clockTurns, sunriseOpacity, indicatorStagger e caption para time-lapse-dawn.")
    revise.add_argument("--letter-title-file", help="Objeto JSON com text, stagger, revealAt e accent para letter-by-letter-title.")
    revise.add_argument("--text-plugin-file", help="Objeto JSON com fromText, toText, mode e typeDuration para gsap-text-plugin.")
    revise.add_argument("--title-zoom-file", help="Objeto JSON com text, peakScale, settleScale, accent e ease para title-zoom.")
    revise.add_argument("--video-inset-file", help="Objeto JSON com title, accent, scale e offsets percentuais para video-inset-morph.")
    revise.add_argument("--proof-window-file", help="Objeto JSON com proofImage (basename em assets), referenceLabel, splitY e accent para proof-window-layout.")
    revise.add_argument("--proof-fullscreen-file", help="Objeto JSON com proofImage (basename em assets), referenceLabel, accent e transition para proof-fullscreen-layout.")
    revise.add_argument("--svg-motion-file", help="Objeto JSON com path SVG, viewBox, stroke, drawDuration e nós para svg-motion.")
    revise.add_argument("--motion-path-file", help="Objeto JSON com path SVG, viewBox, cores, raio e autoRotate para MotionPathPlugin.")
    revise.add_argument("--ease-pack-file", help="Objeto JSON com curva customizada, bounce, wiggle e parâmetros determinísticos do EasePack.")
    revise.add_argument("--physics-2d-file", help="Objeto JSON com velocidade/ângulo/gravidade Physics2D e propriedades PhysicsProps.")
    revise.add_argument("--scramble-text-file", help="Objeto JSON com text, chars, seed e fps para embaralhamento determinístico Heditor.")
    revise.add_argument("--parallax-file", help="Objeto JSON com camadas, depthOffset, axis, easing e accent para parallax-2p5d.")
    revise.add_argument("--depth-photo-parallax-file", help="Objeto JSON com stillImage local e parâmetros de depthkit.still_layers/parallax diferencial.")
    revise.add_argument("--ai-reveal-file", help="Objeto JSON com stillImage local, rótulos e direção/tempos/acento do split/wipe.")
    revise.add_argument("--stamp-file", help="Objeto JSON com texto, tempo, posição, rotação e cor para kinetic-stamp.")
    revise.add_argument("--whip-pan-file", help="Objeto JSON com direction, start, duration, intensity e blurRadius para whip-pan-burst.")
    revise.add_argument("--reticle-zoom-file", help="Objeto JSON com tempos, escala, foco, tamanho e cor para reticle-zoom.")
    revise.add_argument("--crt-monitor-file", help="Objeto JSON com início, duração, duração da faixa luminosa e cor fosforescente para crt-monitor-frame.")
    revise.add_argument("--channel-switch-file", help="Objeto JSON com janela, dock, acento e canal final para crt-channel-switch.")
    revise.add_argument("--runway-file", help="Objeto JSON com dock CRT e tempos de espera/liberação para runway-clearance.")
    revise.add_argument("--declaration-file", help="Objeto JSON com formulário, pergunta, cabine e acento para data-exit-declaration.")
    revise.add_argument("--inspection-file", help="Objeto JSON com início, câmera da cabine, tempos de scanner e rótulos para data-inspection.")
    revise.add_argument("--route-file", help="Objeto JSON com tempos e rótulos da rota ilustrativa data-route.")
    revise.add_argument("--split-flap-file", help="Objeto JSON com textos inicial/final, título, tempos e estado para split-flap-board.")
    revise.add_argument("--role-tint-file", help="Objeto JSON com intervalo(s) de atuação e duração do crossfade para crt-role-tint.")
    revise.add_argument("--power-off-file", help="Objeto JSON com tempos do CRT power-off, transição split-flap e handle para crt-power-off-cta.")
    revise.add_argument("--captions-timebase", choices=("source", "segment"), default="source", help="Relógio dos tempos no arquivo de legendas; source é o tempo absoluto da mídia original.")
    revise.add_argument("--caption-hold", type=float, default=0.45, help="Tempo visual breve após a última palavra, limitado ao próximo cue/fim do trecho.")
    revise.add_argument("--caption-skin", choices=("kinetic", "radio-transmission"), help="Apresentação das legendas cinéticas.")
    revise.add_argument("--caption-speaker", help="Nome curto exibido na tabulação Tower da skin radio-transmission.")
    revise.add_argument("--caption-font-size", type=float)
    revise.add_argument("--caption-bottom", type=float)
    revise.add_argument("--caption-max-width", type=float)
    revise.add_argument("--caption-active-color")
    revise.add_argument("--tracking-point", help="Ponto de origem em pixels x,y para o adaptador point-tracking-overlay.")
    revise.add_argument("--tracking-fps", type=float)
    revise.add_argument("--marker-label")
    revise.add_argument("--plane-map-file", help="Objeto JSON com texto, dimensões locais e quatro pontos [x,y] do plano em pixels do stage.")
    revise.add_argument("--hands-file", help="Lista JSON local produzida por Heditor depthkit.track_hands para hand-tracking-overlay.")
    revise.add_argument("--hand-sides", nargs="+", choices=("Left", "Right"), help="Mãos a exibir no adaptador; padrão: Left e Right.")
    revise.add_argument("--hands-model-sha256", help="SHA-256 do MediaPipe hand_landmarker.task que gerou os landmarks.")
    revise.add_argument("--depth-look", choices=("fog-v2", "depth-sequence-v1"))
    revise.add_argument("--depth-sample-fps", type=float)
    revise.add_argument("--rgb-edge-file", help="Objeto JSON com color, glow, dim e keepPerson para rgb-edge-look.")
    revise.add_argument("--scene-id", choices=("multibody-9-body",))
    revise.add_argument("--reason", default="Ajuste solicitado durante revisão.")
    revise.add_argument("--music-track", help="Substitui/adiciona a faixa de música fornecida pelo usuário.")
    revise.add_argument("--remove-music", action="store_true", help="Remove a música do trabalho e mantém a narração original.")
    revise.add_argument("--music-gain-db", type=float, help="Ganho da música entre -60 e +6 dB.")
    revise.add_argument("--music-fade-in", type=float, help="Fade-in da música entre 0 e 10 segundos.")
    revise.add_argument("--music-fade-out", type=float, help="Fade-out da música entre 0 e 10 segundos.")
    revise.add_argument("--music-loop", action=argparse.BooleanOptionalAction, default=None)
    revise.set_defaults(func=cmd_revise)
    verify.set_defaults(func=cmd_verify)
    return parser


def main() -> int:
    try:
        args = build_parser().parse_args()
        args.func(args)
        return 0
    except Exception as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
