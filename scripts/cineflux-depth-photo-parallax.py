#!/usr/bin/env python3
"""Prepare depth-separated still layers with the vendored Heditor depthkit."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any


DEPTH_MODEL_NAME = "depth_anything_v2_small.onnx"
DEPTH_MODEL_SHA256 = "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"
ROOT = Path(__file__).resolve().parents[1]
REELKIT = ROOT / "vendor/heditor/skills/heditor/scripts/reelkit"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--model-home", required=True, type=Path)
    parser.add_argument("--cut", type=float, default=0.52)
    parser.add_argument("--soft", type=float, default=0.2)
    parser.add_argument("--blur", type=float, default=6.0)
    parser.add_argument("--size", type=int, default=518)
    parser.add_argument("--quality", type=int, default=88)
    args = parser.parse_args()

    image = args.image.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    model_home = args.model_home.expanduser().resolve()
    model = model_home / "assets/models" / DEPTH_MODEL_NAME
    if not image.is_file():
        raise FileNotFoundError(f"Imagem local ausente: {image}")
    if not model.is_file() or sha256(model) != DEPTH_MODEL_SHA256:
        raise RuntimeError("Modelo de profundidade local ausente ou com hash diferente; download automático bloqueado.")
    if not REELKIT.is_dir():
        raise FileNotFoundError(f"Heditor ReelKit ausente: {REELKIT}")
    if not 0.1 <= args.cut <= 0.9 or not 0.05 <= args.soft <= 0.6 or not 0 <= args.blur <= 24:
        raise ValueError("Parâmetros de separação fora dos limites locais validados.")

    os.environ["HEDITOR_HOME"] = str(model_home)
    sys.path.insert(0, str(REELKIT))
    import depthkit  # noqa: E402
    from PIL import Image  # noqa: E402
    import numpy as np  # noqa: E402

    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    background_name, foreground_name = depthkit.still_layers(
        image, output_dir, cut=args.cut, soft=args.soft, blur=args.blur,
        size=args.size, quality=args.quality,
    )
    background = output_dir / background_name
    foreground = output_dir / foreground_name
    depth_map = output_dir / f"{image.stem}-depth.png"
    if not all(path.is_file() for path in (background, foreground, depth_map)):
        raise RuntimeError("Heditor still_layers não produziu as três camadas esperadas.")

    with Image.open(image) as source_image, Image.open(foreground) as foreground_image, Image.open(depth_map) as depth_image:
        rgba = foreground_image.convert("RGBA")
        alpha = np.asarray(rgba.getchannel("A"), dtype=np.uint8)
        depth = np.asarray(depth_image.convert("L"), dtype=np.uint8)
        width, height = source_image.size
        foreground_size = list(rgba.size)
        depth_size = list(depth_image.size)
        alpha_coverage = float(np.count_nonzero(alpha) / alpha.size)
        alpha_mean = float(alpha.mean() / 255.0)
        depth_range = [int(depth.min()), int(depth.max())]
    if foreground_size != [width, height] or depth_size != [width, height]:
        raise RuntimeError("As camadas do parallax não têm a mesma dimensão da imagem-fonte.")
    if alpha_coverage <= 0.01 or depth_range[0] == depth_range[1]:
        raise RuntimeError("O mapa não produziu uma camada frontal/depth observável.")

    report = {
        "status": "passed",
        "source": {"path": str(image), "sha256": sha256(image), "width": width, "height": height},
        "model": {
            "name": DEPTH_MODEL_NAME,
            "sha256": sha256(model),
            "bytes": model.stat().st_size,
            "license": "Apache-2.0",
        },
        "implementation": {
            "path": str(REELKIT / "depthkit.py"),
            "sha256": sha256(REELKIT / "depthkit.py"),
            "function": "depthkit.still_layers",
            "cut": args.cut,
            "soft": args.soft,
            "blur": args.blur,
            "size": args.size,
            "quality": args.quality,
        },
        "outputs": {
            "background": {"path": str(background), "sha256": sha256(background), "bytes": background.stat().st_size},
            "foreground": {"path": str(foreground), "sha256": sha256(foreground), "bytes": foreground.stat().st_size},
            "depthMap": {"path": str(depth_map), "sha256": sha256(depth_map), "bytes": depth_map.stat().st_size},
            "dimensions": {"width": width, "height": height},
            "foregroundAlphaCoverage": alpha_coverage,
            "foregroundAlphaMean": alpha_mean,
            "depthRange": depth_range,
        },
        "elapsedSeconds": round(time.perf_counter() - started, 3),
        "dependenciesInstalled": False,
        "lockfilesChanged": False,
        "networkUsed": False,
    }
    write_json(output_dir / "depth-photo-parallax-report.json", report)
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
