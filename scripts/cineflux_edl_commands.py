"""CLI operations that integrate the vendored Herk silence EDL with CineFlux jobs."""

from __future__ import annotations

import copy
import math
import re
import shutil
from pathlib import Path
from typing import Any

from cineflux_edl import (
    build_filter_script,
    complement_ranges,
    make_timeline_map,
    normalize_cuts,
    remap_caption_cues,
    remap_interval,
)


HERK_COMMIT = "10511e5af86fc47756ea89803b397422e2d89284"


def _project_file(project: Path, value: str | None, description: str) -> Path:
    if not value:
        raise ValueError(f"Caminho de {description} não informado.")
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = project / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(project.resolve()):
        raise ValueError(f"{description} deve ficar dentro do trabalho CineFlux.")
    if not candidate.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {candidate}")
    return candidate


def _load_edl(project: Path, job: dict[str, Any], requested: str | None, api: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    relative = requested or job.get("edl", {}).get("latestProposal")
    path = _project_file(project, relative, "EDL")
    document = api["read_json"](path)
    if not isinstance(document, dict) or document.get("schemaVersion") != 1:
        raise ValueError("Formato de EDL CineFlux não suportado.")
    return path, document


def _event(project: Path, event: dict[str, Any], api: dict[str, Any]) -> None:
    report_path = project / "execution-report.json"
    report = api["read_json"](report_path) if report_path.is_file() else {
        "schemaVersion": 1,
        "projectId": project.name,
        "pipeline": "CineFlux · Herk EDL + Heditor adapters + HyperFrames",
        "attempts": [],
        "events": [],
    }
    report.setdefault("events", []).append({"recordedAt": api["utc_now"](), **event})
    report["updatedAt"] = api["utc_now"]()
    api["write_json"](report_path, report)


def _latest_transcript(project: Path, requested: str | None) -> Path:
    if requested:
        return _project_file(project, requested, "transcrição")
    folder = project / "analysis" / "transcriptions"
    candidates = sorted(folder.glob("transcript-v*-small.json"))
    if not candidates:
        raise FileNotFoundError("Transcrição temporizada ausente; execute transcribe antes de propose-edl.")
    return candidates[-1]


def _source_cues_to_words(transcript: Any, clip_duration: float) -> list[dict[str, Any]]:
    if not isinstance(transcript, list):
        raise ValueError("A transcrição CineFlux precisa ser um array de cues temporizados.")
    words: list[dict[str, Any]] = []
    for cue in transcript:
        if not isinstance(cue, dict):
            continue
        for word in cue.get("words", []):
            if not isinstance(word, dict) or not isinstance(word.get("text"), str):
                continue
            start, end = float(word["start"]), float(word["end"])
            if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start or end > clip_duration + 1e-6:
                raise ValueError("A transcrição contém palavra com tempo inválido ou fora do trecho atual.")
            words.append({"text": word["text"], "start": start, "end": end})
    words.sort(key=lambda item: (item["start"], item["end"]))
    if not words:
        raise ValueError("A transcrição não contém palavras temporizadas para propor cortes.")
    return words


def propose_edl(args: Any, api: dict[str, Any]) -> None:
    project = api["ensure_project_path"](args.project)
    job = api["load_job"](project)
    if job.get("renderSource") or job.get("edl", {}).get("applied"):
        raise ValueError("Proponha a EDL antes de aplicá-la. Para outra montagem, inicie um novo trabalho a partir da origem preservada.")
    clip = job["sourceSegment"]
    source = api["project_asset"](project, job["source"], "mídia original")
    transcript_path = _latest_transcript(project, args.transcript)
    transcript = api["read_json"](transcript_path)
    words = _source_cues_to_words(transcript, float(clip["duration"]))
    metadata_path = transcript_path.with_suffix(".meta.json")
    metadata = api["read_json"](metadata_path) if metadata_path.is_file() else {}
    if metadata and (
        metadata.get("sourceSha256") != api["sha256"](source)
        or not math.isclose(float(metadata.get("durationSeconds", -1)), float(clip["duration"]), abs_tol=0.02)
    ):
        raise ValueError("Os metadados da transcrição não correspondem à fonte/trecho atual.")

    proposals = project / "analysis" / "edl" / "proposals"
    proposals.mkdir(parents=True, exist_ok=True)
    existing = sorted(proposals.glob("edl-v*.json"))
    numbers = [int(match.group(1)) for path in existing if (match := re.search(r"edl-v(\d+)\.json$", path.name))]
    edl_id = f"edl-v{max(numbers, default=0) + 1:02d}"
    proposal_dir = proposals / edl_id
    if proposal_dir.exists():
        raise FileExistsError(f"Proposta existente preservada: {proposal_dir}")
    proposal_dir.mkdir(parents=True)
    script = api["ROOT"] / "vendor" / "herk" / "cut-silences.mjs"
    if not script.is_file():
        raise FileNotFoundError("Adaptador Herk cut-silences ausente em vendor/herk.")
    node_command, node_env = api["hyperframes_env"]()
    transcript_input = proposal_dir / "source.json"
    api["write_json"](transcript_input, {"words": words, "audio_duration_secs": float(clip["duration"])})
    output_dir = proposal_dir / "herk"
    process = api["run_command"]([
        node_command[0], str(script), str(transcript_input), "--out-dir", str(output_dir),
        "--gap", api["number"](args.gap), "--head-pad", api["number"](args.head_pad),
        "--tail-pad", api["number"](args.tail_pad),
    ], env=node_env)
    (proposal_dir / "propose.log").write_text(process.stdout, encoding="utf-8")
    if process.returncode:
        _event(project, {"step": "propose-edl", "status": "failed", "edlId": edl_id, "error": process.stdout[-2000:]}, api)
        raise RuntimeError(f"A proposta Herk EDL falhou; veja {proposal_dir / 'propose.log'}.")
    raw_path = output_dir / "source.silence-edl.json"
    raw = api["read_json"](raw_path)
    candidates = []
    for index, cut in enumerate(raw.get("delete_ranges", []), 1):
        start, end = float(cut["start"]), float(cut["end"])
        candidates.append({
            "id": f"cut-{index:02d}", "start": round(start, 6), "end": round(end, 6),
            "sourceStart": round(float(clip["sourceStart"]) + start, 6),
            "sourceEnd": round(float(clip["sourceStart"]) + end, 6),
            "reason": "; ".join(str(value) for value in cut.get("reasons", []) if value) or "pausa/dead air sugerido pelo Herk",
            "decision": "pending",
        })
    draft_cuts = normalize_cuts([
        {"start": item["start"], "end": item["end"], "reason": item["reason"]} for item in candidates
    ], float(clip["duration"]))
    draft_keeps = complement_ranges(float(clip["duration"]), draft_cuts)
    document = {
        "schemaVersion": 1, "edlId": edl_id, "status": "proposed",
        "source": {"path": job["source"], "sha256": api["sha256"](source), "segmentStart": float(clip["sourceStart"]), "segmentDuration": float(clip["duration"])},
        "transcript": {"path": transcript_path.relative_to(project).as_posix(), "sha256": api["sha256"](transcript_path), "wordCount": len(words)},
        "proposal": {
            "component": "Herk Edit Kit · cut-silences", "componentCommit": HERK_COMMIT,
            "scriptPath": "vendor/herk/cut-silences.mjs", "scriptSha256": api["sha256"](script),
            "params": {"gapSeconds": args.gap, "headPadSeconds": args.head_pad, "tailPadSeconds": args.tail_pad},
            "rawEdlPath": raw_path.relative_to(project).as_posix(), "rawEdlSha256": api["sha256"](raw_path),
        },
        "candidateCuts": candidates,
        "proposedDuration": round(float(raw["edited_duration"]), 6),
        "proposedTimelineMap": make_timeline_map(float(clip["sourceStart"]), draft_keeps),
        "review": {"status": "pending", "required": True},
        "createdAt": api["utc_now"](),
    }
    edl_path = proposals / f"{edl_id}.json"
    api["write_json"](edl_path, document)
    lines = [
        f"# Revisão da EDL {edl_id}\n\n",
        "A proposta automática ainda não foi aplicada. Marque cada candidato como `cut` ou `keep` e execute `review-edl`.\n\n",
        f"- Origem: `{job['source']}` · SHA-256 `{document['source']['sha256']}`\n",
        f"- Transcrição: `{document['transcript']['path']}` · {len(words)} palavras\n",
        f"- Duração do trecho: {float(clip['duration']):.3f}s → sugerida {float(raw['edited_duration']):.3f}s\n",
        f"- Candidatos: {len(candidates)}\n\n",
        "| ID | Tempo do segmento | Tempo na origem | Motivo |\n| --- | ---: | ---: | --- |\n",
    ]
    for item in candidates:
        lines.append(
            f"| {item['id']} | {item['start']:.3f}–{item['end']:.3f}s | "
            f"{item['sourceStart']:.3f}–{item['sourceEnd']:.3f}s | {item['reason']} |\n"
        )
    review_path = proposals / f"{edl_id}-review.md"
    review_path.write_text("".join(lines), encoding="utf-8")
    job["edl"] = {**job.get("edl", {}), "latestProposal": edl_path.relative_to(project).as_posix(), "status": "proposed"}
    api["write_json"](project / "job.json", job)
    _event(project, {
        "step": "propose-edl", "status": "passed", "edlId": edl_id,
        "sourceSha256": document["source"]["sha256"], "transcriptSha256": document["transcript"]["sha256"],
        "edlSha256": api["sha256"](edl_path), "candidateCuts": len(candidates),
        "inputDurationSeconds": float(clip["duration"]), "proposedDurationSeconds": float(raw["edited_duration"]),
    }, api)
    print(f"EDL proposta: {edl_path}")
    print(f"Resumo para revisão: {review_path}")
    print(f"Cortes sugeridos: {len(candidates)} · duração {float(clip['duration']):.3f}s para {float(raw['edited_duration']):.3f}s")
    for item in candidates:
        print(f"  {item['id']}: {item['sourceStart']:.3f}–{item['sourceEnd']:.3f}s · {item['reason']}")


def review_edl(args: Any, api: dict[str, Any]) -> None:
    project = api["ensure_project_path"](args.project)
    job = api["load_job"](project)
    edl_path, document = _load_edl(project, job, args.edl, api)
    source = api["project_asset"](project, job["source"], "mídia original")
    if document.get("source", {}).get("sha256") != api["sha256"](source):
        raise ValueError("A EDL foi proposta para outra versão da fonte; crie uma nova proposta.")
    if args.approve_suggested and args.reject_suggested:
        raise ValueError("Não use --approve-suggested e --reject-suggested juntos.")
    decisions: dict[str, str] = {}
    for value in args.cut_decision or []:
        if "=" not in value:
            raise ValueError("--cut-decision deve usar ID=cut ou ID=keep.")
        cut_id, decision = value.split("=", 1)
        if decision not in ("cut", "keep") or cut_id in decisions:
            raise ValueError("Decisão inválida ou repetida; use uma ocorrência de ID=cut|keep.")
        decisions[cut_id] = decision
    known_ids = {str(item["id"]) for item in document.get("candidateCuts", [])}
    if set(decisions) - known_ids:
        raise ValueError("IDs de corte não encontrados na EDL: " + ", ".join(sorted(set(decisions) - known_ids)))
    for item in document.get("candidateCuts", []):
        if args.approve_suggested:
            item["decision"] = "cut"
        elif args.reject_suggested:
            item["decision"] = "keep"
        elif item["id"] in decisions:
            item["decision"] = decisions[item["id"]]
    pending = [item["id"] for item in document.get("candidateCuts", []) if item.get("decision", "pending") == "pending"]
    status = "pending" if pending else "approved"
    document["review"] = {
        "status": status, "required": True, "reviewer": args.reviewer, "reviewedAt": api["utc_now"](),
        "approvedCutCount": sum(item.get("decision") == "cut" for item in document.get("candidateCuts", [])),
        "preservedCandidateCount": sum(item.get("decision") == "keep" for item in document.get("candidateCuts", [])),
        "pendingCutIds": pending,
    }
    document["status"] = "reviewed" if status == "approved" else "proposed"
    api["write_json"](edl_path, document)
    job["edl"] = {**job.get("edl", {}), "latestProposal": edl_path.relative_to(project).as_posix(), "status": document["status"]}
    api["write_json"](project / "job.json", job)
    _event(project, {"step": "review-edl", "status": status, "edlId": document["edlId"], **document["review"]}, api)
    if pending:
        print("EDL parcialmente revisada; decisões pendentes: " + ", ".join(pending))
    else:
        print(f"EDL aprovada: {edl_path} · cortes={document['review']['approvedCutCount']} · preservados={document['review']['preservedCandidateCount']}")


def _remap_schedule(job: dict[str, Any], timeline_map: list[dict[str, float]], duration: float) -> None:
    old_duration = float(job["sourceSegment"]["duration"])
    effects = []
    for configured in job["effects"]:
        effect = copy.deepcopy(configured)
        start = float(effect["timelineStart"])
        end = start + float(effect["duration"])
        full_span = start <= 1e-6 and end >= old_duration - 1e-6
        mapped = (0.0, duration) if full_span else remap_interval(start, end, timeline_map)
        if mapped is None:
            raise ValueError(f"O efeito {effect['id']} cai inteiramente em conteúdo removido; mova-o ou preserve esse trecho na EDL.")
        effect["timelineStart"] = round(mapped[0], 6)
        effect["duration"] = round(mapped[1] - mapped[0], 6)
        minimum = 0.4 if effect["id"] == "digital-punch-in" else 0.2
        if effect["duration"] < minimum - 1e-6:
            raise ValueError(f"A EDL reduz {effect['id']} abaixo da janela mínima de {minimum:.1f}s.")
        if effect["id"] == "kinetic-captions":
            effect["cues"] = remap_caption_cues(
                effect.get("cues", []), timeline_map, duration, float(effect.get("captionHold", 0.45)),
            )
            if not effect["cues"]:
                raise ValueError("A EDL remove todas as legendas; revise as decisões de corte.")
        effects.append(effect)
    job["effects"] = effects
    windows = []
    for window in job.get("sequenceWindows", []):
        start = float(window["start"])
        end = start + float(window["duration"])
        mapped = (0.0, duration) if start <= 1e-6 and end >= old_duration - 1e-6 else remap_interval(start, end, timeline_map)
        if mapped is None:
            raise ValueError(f"A EDL remove a janela {window.get('signatureId')} inteira.")
        windows.append({**window, "start": round(mapped[0], 6), "duration": round(mapped[1] - mapped[0], 6)})
    job["sequenceWindows"] = windows


def apply_edl(args: Any, api: dict[str, Any]) -> None:
    project = api["ensure_project_path"](args.project)
    job = api["load_job"](project)
    if job.get("renderSource") or job.get("edl", {}).get("applied"):
        raise ValueError("Este trabalho já tem uma EDL aplicada; os arquivos existentes foram preservados.")
    edl_path, document = _load_edl(project, job, args.edl, api)
    if document.get("status") != "reviewed" or document.get("review", {}).get("status") != "approved":
        raise ValueError("A EDL precisa de revisão aprovada antes de aplicar os cortes.")
    source = api["project_asset"](project, job["source"], "mídia original")
    if document.get("source", {}).get("sha256") != api["sha256"](source):
        raise ValueError("A origem mudou desde a proposta EDL; crie uma nova proposta.")
    clip = job["sourceSegment"]
    proposed = document.get("source", {})
    if not math.isclose(float(proposed.get("segmentStart", -1)), float(clip["sourceStart"]), abs_tol=0.001) or not math.isclose(
        float(proposed.get("segmentDuration", -1)), float(clip["duration"]), abs_tol=0.001
    ):
        raise ValueError("O trecho do job mudou desde a proposta EDL.")
    for effect in job["effects"]:
        if effect["id"] == "audio-reactive-visualizer" and effect.get("energyData", {}).get("file"):
            raise ValueError("A análise de energia deve ser gerada depois da EDL; aplique os cortes antes do visualizador de áudio.")
        if effect.get("tracking", {}).get("trackFile") or effect.get("trackFile"):
            raise ValueError("Landmarks importados usam o relógio anterior; aplique a EDL antes do tracking ou gere landmarks novos.")
    pending = [item["id"] for item in document.get("candidateCuts", []) if item.get("decision", "pending") == "pending"]
    if pending:
        raise ValueError("A EDL ainda tem cortes sem decisão: " + ", ".join(pending))
    cuts = [
        {"start": item["start"], "end": item["end"], "reason": item.get("reason", "corte aprovado")}
        for item in document.get("candidateCuts", []) if item.get("decision") == "cut"
    ]
    normalized = normalize_cuts(cuts, float(clip["duration"]))
    keeps = complement_ranges(float(clip["duration"]), normalized)
    timeline_map = make_timeline_map(float(clip["sourceStart"]), keeps)
    output_duration = sum(item["duration"] for item in timeline_map)
    probe_source = api["ffprobe"](source)
    has_audio = any(stream.get("codec_type") == "audio" for stream in probe_source.get("streams", []))
    output_dir = project / "analysis" / "edl" / "renders" / str(document["edlId"])
    if output_dir.exists():
        raise FileExistsError(f"Render EDL existente preservado: {output_dir}")
    output_dir.mkdir(parents=True)
    filter_path = output_dir / "timeline-filter.txt"
    filter_path.write_text(build_filter_script(timeline_map, has_audio), encoding="utf-8")
    output = output_dir / "edited-source.mp4"
    partial = output_dir / "edited-source.partial.mp4"
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for segment in timeline_map:
        command.extend([
            "-ss", api["number"](float(segment["sourceStart"])),
            "-t", api["number"](float(segment["duration"])),
            "-i", str(source),
        ])
    command += ["-/filter_complex", str(filter_path), "-map", "[vout]"]
    if has_audio:
        command += ["-map", "[aout]"]
    command += ["-map_metadata", "0", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p"]
    if has_audio:
        command += ["-c:a", "aac", "-b:a", "192k"]
    command += ["-movflags", "+faststart", str(partial)]
    process = api["run_command"](command)
    (output_dir / "ffmpeg.log").write_text(process.stdout, encoding="utf-8")
    if process.returncode or not partial.is_file():
        partial.unlink(missing_ok=True)
        _event(project, {"step": "apply-edl", "status": "failed", "edlId": document["edlId"], "error": process.stdout[-2500:]}, api)
        raise RuntimeError(f"FFmpeg não compilou a EDL; veja {output_dir / 'ffmpeg.log'}.")
    probe = api["ffprobe"](partial)
    if abs(api["duration_of"](probe) - output_duration) > 0.12:
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"Duração exportada {api['duration_of'](probe):.3f}s diverge da EDL {output_duration:.3f}s.")
    if has_audio and not any(stream.get("codec_type") == "audio" for stream in probe.get("streams", [])):
        partial.unlink(missing_ok=True)
        raise RuntimeError("A timeline EDL perdeu a narração original.")
    decode = api["run_command"](["ffmpeg", "-v", "error", "-xerror", "-i", str(partial), "-f", "null", "-"])
    (output_dir / "decode.log").write_text(decode.stdout, encoding="utf-8")
    if decode.returncode:
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"A timeline EDL não decodificou integralmente; veja {output_dir / 'decode.log'}.")
    partial.replace(output)

    edl_dir = project / "analysis" / "edl" / "proposals" / str(document["edlId"])
    raw_transcript = edl_dir / "herk" / "source.silence-transcript.json"
    transcript_path = _project_file(project, document.get("transcript", {}).get("path"), "transcrição de origem")
    source_cues = api["read_json"](transcript_path)
    # Rebuild from reviewed cuts rather than trusting the original all-cuts Herk preview.
    relative_map = [{
        "sourceSegmentStart": row["sourceSegmentStart"], "sourceSegmentEnd": row["sourceSegmentEnd"],
        "timelineStart": row["timelineStart"], "duration": row["duration"],
    } for row in timeline_map]
    retimed_cues = remap_caption_cues(source_cues, relative_map, output_duration, 0.0)
    if raw_transcript.is_file():
        document["proposal"]["herkRetimedTranscriptSha256"] = api["sha256"](raw_transcript)
    retimed_path = project / "analysis" / "transcriptions" / f"transcript-{document['edlId']}-retimed.json"
    api["write_json"](retimed_path, retimed_cues)
    retimed_text = " ".join(word["text"] for cue in retimed_cues for word in cue["words"]).strip() + "\n"
    retimed_path.with_suffix(".txt").write_text(retimed_text, encoding="utf-8")
    source_metadata_path = transcript_path.with_suffix(".meta.json")
    source_metadata = api["read_json"](source_metadata_path) if source_metadata_path.is_file() else {}

    _remap_schedule(job, relative_map, output_duration)
    job["renderSource"] = output.relative_to(project).as_posix()
    job["sourceSegment"] = {"sourceStart": 0.0, "duration": round(output_duration, 6), "timelineStart": 0.0}
    music = job.get("audio", {}).get("backgroundMusic")
    if music:
        music["fadeInSeconds"] = min(float(music.get("fadeInSeconds", 0.4)), output_duration)
        music["fadeOutSeconds"] = min(float(music.get("fadeOutSeconds", 0.8)), output_duration)
    retimed_meta = {
        **source_metadata, "createdAt": api["utc_now"](), "timebase": "edited-segment",
        "source": job["renderSource"], "sourceSha256": api["sha256"](output),
        "sourceSegment": copy.deepcopy(job["sourceSegment"]), "sourceTranscript": document["transcript"]["path"],
        "sourceTranscriptSha256": document["transcript"]["sha256"], "edlId": document["edlId"],
        "durationSeconds": output_duration, "wordCount": sum(len(cue["words"]) for cue in retimed_cues),
        "outputs": {"cues": retimed_path.name, "plainText": retimed_path.with_suffix(".txt").name},
    }
    api["write_json"](retimed_path.with_suffix(".meta.json"), retimed_meta)

    backup = output_dir / "job-before-apply.json"
    if backup.exists():
        raise FileExistsError(f"Snapshot anterior existente preservado: {backup}")
    shutil.copy2(project / "job.json", backup)
    job["edl"] = {
        "latestProposal": edl_path.relative_to(project).as_posix(), "status": "applied",
        "applied": {
            "edlId": document["edlId"], "renderSource": job["renderSource"], "renderSourceSha256": api["sha256"](output),
            "timelineMap": timeline_map, "retimedTranscript": retimed_path.relative_to(project).as_posix(),
            "jobBeforeApply": backup.relative_to(project).as_posix(),
        },
    }
    api["validate_job"](project, job)
    api["write_json"](project / "job.json", job)
    document["status"] = "applied"
    document["appliedTimelineMap"] = timeline_map
    document["applied"] = {
        "status": "passed", "appliedAt": api["utc_now"](), "output": output.relative_to(project).as_posix(),
        "outputSha256": api["sha256"](output), "outputProbe": probe, "outputDuration": output_duration,
        "timelineMap": timeline_map, "filterScriptSha256": api["sha256"](filter_path), "decodeExit": decode.returncode,
        "retimedTranscript": retimed_path.relative_to(project).as_posix(), "jobBeforeApply": backup.relative_to(project).as_posix(),
        "jobAfterApplySha256": api["sha256"](project / "job.json"),
    }
    api["write_json"](edl_path, document)
    _event(project, {
        "step": "apply-edl", "status": "passed", "edlId": document["edlId"],
        "sourceSha256": api["sha256"](source), "outputSha256": api["sha256"](output),
        "outputPath": output.relative_to(project).as_posix(), "outputDurationSeconds": output_duration,
        "keepSegments": len(timeline_map), "approvedCuts": document["review"]["approvedCutCount"],
        "narrationPreserved": has_audio, "decodeExit": decode.returncode,
        "retimedTranscript": retimed_path.relative_to(project).as_posix(),
    }, api)
    print(f"EDL aplicada: {output}")
    print(f"Duração: {float(clip['duration']):.3f}s para {output_duration:.3f}s · segmentos mantidos: {len(timeline_map)}")
    print(f"Transcrição remapeada: {retimed_path}")


def revert_edl(args: Any, api: dict[str, Any]) -> None:
    project = api["ensure_project_path"](args.project)
    job = api["load_job"](project)
    applied = job.get("edl", {}).get("applied")
    if not applied:
        raise ValueError("Este trabalho não tem uma EDL aplicada para reverter.")
    backup = _project_file(project, applied.get("jobBeforeApply"), "snapshot anterior à EDL")
    edl_path, document = _load_edl(project, job, args.edl, api)
    expected = document.get("applied", {}).get("jobAfterApplySha256")
    if not expected or api["sha256"](project / "job.json") != expected:
        raise ValueError("O job mudou após a EDL; reversão automática recusada para preservar ajustes posteriores.")
    restored = api["read_json"](backup)
    api["validate_job"](project, restored)
    api["write_json"](project / "job.json", restored)
    document["status"] = "reverted"
    document["applied"]["status"] = "reverted"
    document["applied"]["revertedAt"] = api["utc_now"]()
    api["write_json"](edl_path, document)
    _event(project, {"step": "revert-edl", "status": "passed", "edlId": document["edlId"], "restoredJobSha256": api["sha256"](project / "job.json")}, api)
    print(f"Job restaurado para antes de {document['edlId']}; origem e derivados foram preservados.")

