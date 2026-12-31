#!/usr/bin/env python3
"""Generate new narration locally using the pinned CineFlux Piper voice."""
import argparse
import hashlib
import importlib.metadata
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOICE_DIR = ROOT / 'assets' / 'tts' / 'pt_BR-cadu-medium'
MODEL = VOICE_DIR / 'pt_BR-cadu-medium.onnx'
CONFIG = VOICE_DIR / 'pt_BR-cadu-medium.onnx.json'
PINS = {MODEL: 'd5a662e3f606d5a49dd29ba9ce90c304ae45dd9543f8b0c773bcb0de282499de', CONFIG: '9fa837b7c1237ea5978bcd7be38c130798e8faa064f754873bb4ce5fc498bd88'}

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    ap = argparse.ArgumentParser(description='Locucao nova PT-BR, offline; nao substitui a voz original.')
    ap.add_argument('--input', required=True, type=Path, help='Arquivo de roteiro UTF-8')
    ap.add_argument('--output', required=True, type=Path, help='Novo arquivo WAV')
    ap.add_argument('--length-scale', type=float, default=1.0)
    ap.add_argument('--sentence-silence', type=float, default=0.2)
    args = ap.parse_args()
    source, out = args.input.resolve(), args.output.resolve()
    if out.suffix.lower() != '.wav' or out.exists() or out.with_suffix('.tts.json').exists():
        ap.error('Informe um WAV novo; arquivos existentes nao serao sobrescritos.')
    if not 0.65 <= args.length_scale <= 1.6 or not 0 <= args.sentence_silence <= 2:
        ap.error('Parametros de fala fora do intervalo seguro.')
    content = source.read_text(encoding='utf-8-sig')
    if not content.strip():
        ap.error('Roteiro vazio.')
    if importlib.metadata.version('piper-tts') != '1.9.2':
        ap.error('Versao Piper divergente; execute o setup CineFlux.')
    for path, expected in PINS.items():
        if not path.is_file() or sha(path) != expected:
            ap.error(f'Modelo local ausente ou alterado: {path.name}. Execute o setup CineFlux.')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cineflux-tts-', dir=out.parent) as temp:
        t = Path(temp)
        script = t / 'roteiro.txt'
        wav = t / 'render.wav'
        script.write_text(content, encoding='utf-8')
        subprocess.run([sys.executable, '-m', 'piper_tts', '--model', str(MODEL), '--config', str(CONFIG), '--input-file', str(script), '--output-file', str(wav), '--length-scale', str(args.length_scale), '--sentence-silence', str(args.sentence_silence)], check=True, timeout=600)
        with wave.open(str(wav), 'rb') as f:
            duration = f.getnframes() / f.getframerate()
            rate = f.getframerate()
            if duration <= 0 or rate != 22050:
                raise ValueError('WAV vazio ou taxa inesperada')
        # Exclusive creation prevents replacing another render.
        with out.open('xb') as f:
            f.write(wav.read_bytes())
    meta = {'engine': 'Piper', 'version': '1.9.2', 'voice': 'pt_BR-cadu-medium', 'model_sha256': PINS[MODEL], 'input_sha256': sha(source), 'output_sha256': sha(out), 'duration_seconds': duration, 'sample_rate_hz': rate, 'length_scale': args.length_scale, 'sentence_silence': args.sentence_silence, 'local': True}
    with out.with_suffix('.tts.json').open('x', encoding='utf-8') as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(json.dumps(meta, ensure_ascii=False))

if __name__ == '__main__':
    main()