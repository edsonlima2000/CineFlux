# Avisos de terceiros

Este arquivo identifica conteúdo de terceiros incluído no runtime CineFlux. Os links apontam para as fontes dos termos originais; não substituem esses termos. O software original CineFlux está sob MIT, conforme o `LICENSE` da raiz do pacote; preserve o aviso de copyright de Edson Antonio de Lima e o texto MIT junto às cópias do código. A licença MIT do CineFlux não cobre componentes de terceiros, modelos ou vídeos de evidência. O inventário de versões e declarações de licença das dependências instaladas durante o setup está em `../../docs/dependency-license-inventory.md`.

- **Heditor** — `depthkit.py`, `layers.py` e referências de estilos © 2026 PycodeBR (Felipe Azambuja), MIT. Texto: `../heditor/LICENSE`. `reelkit.py` é um shim CineFlux.
- **Three.js r181** — MIT; licença em `../threejs-r181/three-LICENSE.txt` e junto à cena que a usa.
- **Rapier 3D 0.21.0** — Apache-2.0 foi usado somente pela ferramenta externa que gerou o bake de física. O runtime distribuído reproduz transforms pré-calculados e não contém Rapier nem o bake tool. Atribuição de proveniência: `LICENSE-APACHE-2.0.txt` e <https://github.com/dimforge/rapier>.
- **Modelos MediaPipe** — Selfie Segmentation, Depth Anything V2 Small ONNX e Hand Landmarker Full FP16, Apache-2.0. Origens, hashes e aviso: `../../assets/heditor-data/MODELS.md`.
- **Modelo faster-whisper Small** — licença MIT; origem, revisão e hashes: `../../assets/asr/faster-whisper-small/MODEL.md`.
- **HyperFrames 0.9.13** — Apache-2.0; versão fixada pelo lock e licença upstream em <https://github.com/heygen-com/hyperframes/blob/v0.9.13/LICENSE>.
- **GSAP 3.14.2** — licença Standard “No Charge”, sob a decisão de distribuição registrada em `../../docs/licencas-distribuicao.md`; termos em <https://gsap.com/community/standard-license/>. A página não confirma expressamente renderização local de MP4.
- **Dependências Node e Python** — não são copiadas como `node_modules` ou `.venv` neste pacote-fonte; o setup as instala a partir dos locks. Versões, declarações e fontes upstream estão no inventário. Isso inclui `sharp`/`@img/sharp-win32-x64`, cujos metadados declaram Apache-2.0 e LGPL-3.0-or-later. Os termos dos pacotes instalados continuam aplicáveis.
- **FFmpeg/FFprobe e Chrome Headless Shell** — obtidos/preparados no ambiente do usuário ou pelo HyperFrames; não são incorporados por este aviso e conservam seus próprios termos.

Os vídeos e frames do catálogo são evidências selecionadas autorizadas para acompanhar a distribuição do CineFlux; essa autorização não concede uma licença geral para reutilizá-los fora da avaliação do projeto. A gravação original e os artefatos privados de teste não fazem parte do pacote.
