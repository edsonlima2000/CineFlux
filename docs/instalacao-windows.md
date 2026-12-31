# Instalação do CineFlux no Windows

## Pré-requisitos

- Windows 10/11 x64.
- App ChatGPT desktop no Windows com acesso ao Codex local (ou extensão oficial Codex em VS Code); conta e plano compatíveis. OBS só para quem precisar gravar.
- Nenhum Node global é necessário: o ZIP traz o arquivo oficial Node.js 22.23.5 com npm e os avisos incluídos. O setup verifica hashes e extrai o runtime dentro de `runtime/`; não altera Node do sistema.
- Python 3.12 x64.
- FFmpeg e FFprobe disponíveis no `PATH`.
- Acesso à internet durante a instalação para npm, PyPI e navegador headless do HyperFrames.
- Espaço livre suficiente para dependências, modelos e vídeos. O candidato essencial não contém acervo privado; consulte o manual v4 aprovado para o pré-setup e a margem inicial sugerida.

O arquivo `scripts/locks/windows-runtime-python.txt` fixa o runtime integrado, incluindo faster-whisper/PyAV para transcrição local. A pasta `assets/asr/faster-whisper-small/` contém o modelo small (~486 MB), então a transcrição não precisa baixar pesos na primeira execução. O lock também inclui CTranslate2 e módulos usados por matte, depth-map e tracking; não inclui ferramentas de laboratório; o candidato essencial inclui Piper 1.9.2 e modelo Cadu PT-BR.

## Preparar o ambiente

Caminho recomendado: instale o [app ChatGPT para Windows](https://chatgpt.com/pt-BR/download/), no menu do aplicativo escolha Codex, adicione a pasta extraída como projeto (Ctrl+O) e inicie uma conversa em Este computador / Local. Copie o pedido guiado do [manual ilustrado](manual-cineflux.pdf); deixe o agente verificar os pré-requisitos, executar setup/env/doctor e mostrar o resultado real. O manual mostra também a rota VS Code (mesma elegibilidade de conta), a raiz correta, o cartão de doctor e como agir diante de aprovações do Codex, UAC ou bloqueios corporativos. Os comandos abaixo são alternativa técnica, não uma segunda instalação.

Siga o [manual ilustrado](manual-cineflux.pdf) para instalar pré-requisitos, garantir a pasta raiz e verificar o doctor. Se o Windows bloquear o script, procure orientação compatível com a política da máquina; não enfraqueça proteções.

Extraia o ZIP em uma pasta local. Abra PowerShell nessa pasta e execute:

```powershell
.\scripts\setup-cineflux.ps1
```

O script verifica o arquivo Node do pacote e seus hashes, extrai-o dentro da pasta do projeto, valida Python e FFmpeg/FFprobe, executa `npm ci` usando o Node/npm locais, cria ou reutiliza `.venv`, instala o lock Python e prepara o Chrome headless do HyperFrames. A instalação de pacotes e navegador precisa de internet. Para instalar os pacotes sem baixar o navegador nessa etapa, use `-SkipBrowserDownload`; a renderização exigirá que o navegador esteja disponível depois. Nenhuma versão global de Node é instalada nem modificada.

Em uma nova sessão PowerShell:

```powershell
. .\scripts\cineflux-env.ps1
.\scripts\cineflux-doctor.ps1
& $env:CINEFLUX_PYTHON .\scripts\cineflux-flow.py --help
```

## Verificação interna histórica (versões anteriores; não descreve o candidato essencial) · 4 de dezembro de 2026

O setup foi executado em uma extração nova do snapshot, no mesmo computador Windows usado no desenvolvimento; isso valida a pasta isolada, mas não equivale a uma máquina Windows limpa. `npm ci` instalou 78 pacotes, o lock Python completo tem 40 pacotes, `hyperframes browser ensure` preparou o Chrome headless e os imports do runtime passaram. Transcrição e mixagem de música fornecida passaram em uma prova local; veja V45 em `specs/cineflux-fluxo-edicao/verification.md`.

No host da verificação v6, o Node do sistema era 22.17.1, abaixo do requisito. O teste apontou `CINEFLUX_NODE` para um Node portátil preexistente 22.23.5; o ZIP candidato v8 não incluía o runtime. O novo candidato inclui Node 22.23.5 verificado por hash e o setup usa o runtime extraído dentro do projeto. A validação desse fluxo está registrada no adendo v9 abaixo.

Naquela instalação, `npm audit` retornou 0 alertas críticos, 4 altos e 3 moderados, incluindo o HyperFrames 0.9.13 por dependência transitiva. Esse resultado descreve o lock de 4 de dezembro. Em 6 de dezembro, o lock Node do workspace foi corrigido e a auditoria do lock atual retornou 0 alertas em 127 dependências (`work/distribution-close-2026-12-06/npm-audit-root-final.json`). O ZIP candidato para teste externo contém esse lock atualizado, sem `node_modules`; a validação em outro Windows ainda precisa confirmar a instalação a partir dele. `hyperframes doctor` confirmou Node, FFmpeg, FFprobe e Chrome; informou Docker parado e whisper-cpp, TTS e MusicGen opcionais ausentes. Docker, TTS, MusicGen e música stock não são requisitos; ASR local e mixagem de arquivo fornecido são recursos incluídos.

## Usar o fluxo (candidato essencial)

O CineFlux é um fluxo local operado por conversa no Codex, com comandos em segundo plano e editor visual HyperFrames; o setup é script, não instalador gráfico. O usuário escolhe um arquivo de mídia e inicia um job em uma pasta de trabalho própria. Consulte a ajuda do subcomando `init` e os exemplos presentes em `docs/fluxo-integrado.md` antes de preparar um projeto.

Cada job mantém entrada e versões em `work/`. A origem é preservada; previews e exportações são gravadas como novos arquivos. O candidato essencial exclui o catálogo privado de provas. Exemplos do manual usam o fixture redistribuível CC0.

## Capacidades e limites do kit (usar conforme o pedido)

- Recorte de pessoa usa MediaPipe e o modelo selfie multiclass incluído.
- O look de profundidade usa ONNX Runtime e Depth Anything V2 Small incluído; a inferência CPU da prova levou cerca de dois minutos para 4,5 s de vídeo.
- Tracking usa OpenCV. Os recursos experimentais Three.js/Rapier incluem uma única cena de nove corpos, com duração fixa de 4,5 s.
- `cineflux-flow.py transcribe --project <work>` extrai o áudio do trecho selecionado, usa localmente o modelo Systran/faster-whisper-small empacotado (CPU int8) e salva JSON de palavras temporizadas, texto e hashes do modelo/fonte em `analysis/transcriptions/`. Revise nomes próprios e pontuação antes de aplicar `--captions-file`; ASR é um rascunho.
- `init` aceita `--music-track <arquivo>`; `revise` pode adicionar, substituir, ajustar ou remover a faixa. FFmpeg mistura a música local com a narração original, aplica ganho/fades/loop e limitador de pico. A prova de mixagem usou tom sintético; escutar e equilibrar uma faixa real escolhida pelo usuário ainda está pendente.
- Piper local para nova locução PT-BR está incluído. MusicGen e fontes de música stock não estão incluídos. HeyGen é separado e não faz parte do setup local.
- O acervo de evidências dos perfis fica fora do pacote; isso não comprova paridade visual total.
- A prova integrada é sequencial e cobre duas capacidades; não valida todas as combinações dos presets.

Para reproduzir ou alterar a preparação do ambiente, registre versões, comandos, falhas e correções em `docs/configuracao.md`. Não registre credenciais nem caminhos privados do usuário.
