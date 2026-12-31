# CineFlux - repositorio de distribuicao

Este repositorio privado e um snapshot da versao distribuivel, sem o historico ou ambiente de desenvolvimento local. O manifesto da release e a allowlist; novos arquivos devem ser aprovados para o kit antes de entrar aqui.

## Versao v19 (candidata)

Instale usando o ZIP completo na release v19-candidate, nao o clone deste repositorio. O clone contem codigo, skills, scripts, docs, licencas e os demais arquivos pequenos do manifesto. Os arquivos abaixo ficam exclusivamente no ZIP, para evitar Git LFS, limites de arquivo e duplicacao de binarios:

- `assets/asr/faster-whisper-small/model.bin` (483546902 bytes)
- `assets/heditor-data/assets/models/depth_anything_v2_small.onnx` (99060839 bytes)
- `assets/heditor-data/assets/models/hand_landmarker.task` (7819105 bytes)
- `assets/heditor-data/assets/models/selfie_multiclass_256x256.tflite` (16371837 bytes)
- `assets/tts/pt_BR-cadu-medium/pt_BR-cadu-medium.onnx` (63221984 bytes)
- `runtime/node-v22.23.5-win-x64.zip` (35630346 bytes)

ZIP: `CineFlux-essential-candidate-v19.zip` (656612997 bytes).
SHA256: `7ca901d72338eeffa978f644c169284ceb466a18e602081fdff25415396d8289`.
O `manifest.json` descreve o ZIP integral; por isso os 6 caminhos acima nao estao no clone.

## Atualizacoes

Para nova versao, construa o candidato no ambiente de desenvolvimento, valide manifesto/CRC/SHA e privacidade; copie somente arquivos autorizados do novo ZIP para este snapshot, revise diff, crie commit/tag e anexe ZIP e SHA256 na release privada. Nunca copie o diretorio de desenvolvimento nem seu .git. Nao inclua midia de clientes, catalogo musical preenchido, vozes privadas, checkpoints, MuseTalk, evidencias ou credenciais.

Status: candidato, releaseReady=false. Validacao independente em outro Windows e revisao final de direitos continuam abertas; nao tornar publico sem nova autorizacao.
