# CineFlux

**Edição audiovisual local por linguagem natural, com projeto editável.** Organize, edite, revise e exporte vídeos com ajuda do Codex.

## Instalação

Abra o [Manual de referência ilustrado](docs/manual-cineflux.pdf) em PDF.

1. Baixe o ZIP completo do CineFlux na [página de releases](https://github.com/edsonlima2000/CineFlux/releases) e extraia em uma pasta nova no Windows x64.
2. Instale o [ChatGPT para Windows](https://chatgpt.com/pt-BR/download/) e entre na sua conta. No menu de produto, onde aparece ChatGPT, escolha **Codex**: é a área do app que trabalha com arquivos e executa comandos no computador. Na barra lateral, abra **Projetos** ou pressione **Ctrl+O** para adicionar a pasta extraída. Inicie uma conversa nesse projeto e escolha **Este computador (This computer)** ou **Local** no seletor de execução. O [manual ilustrado](docs/manual-cineflux.pdf) detalha esses passos e a alternativa VS Code.
3. Na conversa do projeto, copie o pedido de instalação guiada do manual. O agente verifica Python 3.12 x64, FFmpeg e FFprobe e prepara o ambiente.
4. Se preferir instalar pelo PowerShell, execute na raiz:

~~~powershell
.\scripts\setup-cineflux.ps1
. .\scripts\cineflux-env.ps1
.\scripts\cineflux-doctor.ps1
~~~

O setup utiliza Node 22.23.5 local e precisa de internet para instalar as dependências. Confira o resultado do doctor. Consulte [instalação no Windows](docs/instalacao-windows.md).

## Primeiro vídeo

1. Copie um vídeo para `inbox/` ou indique seu caminho local. Para experimentar, utilize o vídeo em `assets/test-fixture/`.
2. Peça ao Codex: "Edite este vídeo em 9:16 para Reel; preserve a voz e o sentido, proponha cortes, use legendas legíveis e mostre a prévia."
3. Revise os cortes e a prévia. Solicite ajustes ou abra o Studio para editar a timeline.
4. Aprove o resultado e exporte o MP4.

## Componentes

| Componente | Função |
|---|---|
| Codex + skills | Interpretar pedidos, coordenar a edição e validar resultados |
| OBS Studio | Gravar tela, janela, câmera e microfone |
| FFmpeg + FFprobe | Cortar, converter, combinar e inspecionar mídia |
| Faster Whisper | Transcrever fala com marcações de tempo |
| HyperFrames 0.9.13 + GSAP 3.14.2 | Compor, animar, revisar e renderizar vídeo |
| Piper 1.9.2 | Gerar locução local em português com a voz Cadu |
| Openverse / Wikimedia Commons | Pesquisar imagens, efeitos sonoros e trilhas |
| HeyGen (opcional) | Gerar avatares e vídeos |

## Organização

- `inbox/`: vídeos e arquivos de entrada.
- `referencias/`: referências de estilo.
- `work/`: projetos editáveis, transcrições, prévias e relatórios.
- `outbox/`: MP4 final.
- `.agents/skills/`: habilidades e instruções de edição.
- `docs/`: manual e documentação operacional.

## Edição e revisão visual

Peça "abra uma revisão editável no Studio" para trabalhar na timeline. Depois, peça "preserve meus cortes manuais" para continuar a edição a partir da revisão salva.

Para operar pelo terminal:

~~~powershell
python scripts/cineflux-studio.py snapshot --source work/cineflux-flow/MEU-JOB/versions/v01/composition --revision work/studio-v02
python scripts/cineflux-studio.py preview --project work/studio-v02 --port 3917
python scripts/cineflux-studio.py render --project work/studio-v02 --output work/studio-preview.mp4 --start 0 --end 5
~~~

O render produz uma prévia. Aprove a revisão antes da exportação final. Quando terminar, encerre o servidor Studio com `stop --project ...`.

## Roteiro, locução e recursos

- **Roteiro:** use a skill `cineflux-roteiro`.
- **Locução:** `python scripts/cineflux-tts.py --input work/roteiro.txt --output work/locucao.wav`. Confira a pronúncia e o ritmo do áudio.
- **Referências:** coloque os vídeos em `referencias/` e peça uma proposta de estilo.
- **Imagens e efeitos:** `python scripts/cineflux-assets.py search image "bicycle" --limit 6`.
- **Trilhas:** pesquise pelo Openverse e confira os direitos da composição e da gravação na origem antes de importar. O [catálogo musical](.agents/skills/cineflux-recursos/references/catalogo-musical-modelo.json) registra as faixas utilizadas e suas licenças.

## Documentação

- [Manual ilustrado](docs/manual-cineflux.pdf)
- [Instalação no Windows](docs/instalacao-windows.md)
- [Procedimento de uso](docs/uso.md)
- [Integração com outros projetos](AGENTS.md)
- [Pesquisa e uso de recursos](.agents/skills/cineflux-recursos/SKILL.md)
- [Validação](.agents/skills/cineflux-validacao/SKILL.md)

**Estado da versão:** candidata; teste de instalação em outro Windows pendente.

## Licenças

CineFlux: [MIT](LICENSE). Bibliotecas e modelos mantêm suas próprias licenças. Piper (GPL-3.0-or-later) é instalado como ferramenta externa. Consulte a [proveniência da voz Cadu](assets/tts/pt_BR-cadu-medium/PROVENIENCIA.md). Confira os direitos de uso dos recursos audiovisuais antes da publicação.
