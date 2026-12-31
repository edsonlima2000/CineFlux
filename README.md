# CineFlux

**Edição audiovisual local por linguagem natural, com projeto editável.** Um kit para organizar e automatizar a edição, revisar visualmente e exportar sem exigir assinatura de uma ferramenta de vídeo.

> Estado atual: candidato de validação. O teste em um segundo Windows sem dependências pré-existentes é um gate independente. Não confunda funcionar no host do mantenedor com instalação universal.

## Comece aqui

Abra o **[Manual de referência ilustrado v4 (aprovado)](docs/manual-cineflux.html)** no navegador. Ele apresenta conceitos e operações, não um currículo ou sequência de aulas.

1. Instale o [app ChatGPT desktop para Windows](https://chatgpt.com/pt-BR/download/) e entre em sua conta. Escolha Codex no modo Local. Se não aparecer no app, consulte a rota VS Code e as condições de acesso no manual; a extensão não contorna restrições de conta ou organização.
2. Extraia o kit em uma pasta nova no Windows x64, abra a raiz como projeto local, e copie o pedido de instalação guiada do manual. O Codex verifica pré-requisitos (Python 3.12 x64 e FFmpeg/FFprobe; OBS só para gravar) e pede autorização quando necessário.
3. Deixe o Codex executar setup, env e doctor. Se preferir a alternativa técnica, no PowerShell da raiz, execute:

~~~powershell
.\scripts\setup-cineflux.ps1
. .\scripts\cineflux-env.ps1
.\scripts\cineflux-doctor.ps1
~~~

O setup extrai Node 22.23.5 local, instala os locks Python/Node e prepara o navegador; inicialmente precisa de rede para dependências. Não altere Node/Python global sem necessidade. Confira as mensagens do doctor antes de continuar. Veja [instalação](docs/instalacao-windows.md).

4. Copie um vídeo para `inbox/` ou indique um caminho local. Para teste sem dados pessoais, use o fixture licenciado em `assets/test-fixture/`.
5. Peça na conversa: “Edite este vídeo em 9:16 para Reel; preserve voz e sentido; proponha cortes, use legendas legíveis, mostre a prévia antes da final”.
6. Revise a proposta de cortes e a prévia. Solicite alterações ou abra o Studio para mexer na timeline. Aprove o resultado antes de exportar.

## Componentes e papéis

| Componente | O que resolve | Operação |
|---|---|---|
| Codex + skills | Tradução da intenção em edição e controle de qualidade | Abra a raiz, converse |
| OBS Studio | Captura de janela/tela/câmera/microfone | Aplicativo externo gratuito; não é editor de timeline |
| FFmpeg + FFprobe | Cortes, áudio, conversão, concatenação e inspeção | Sistema; o setup verifica |
| Faster Whisper | Fala para texto com tempos | CPU local, modelo small empacotado |
| HyperFrames 0.9.13 / GSAP 3.14.2 | Composição HTML, efeitos, preview e render | Uma instalação Node local |
| Piper 1.9.2 | Nova locução em português | Cadu PT-BR, WAV e sidecar; modelo local |
| Perfil de edição e roteiro | Reaproveitar preferências explicitamente aprovadas | Arquivos editáveis e separados |
| Pesquisa de recursos | Candidatos de imagem/efeitos sonoros e trilhas CC0/PD com direitos verificáveis | Openverse/Wikimedia; pesquisa de metadados |

Nenhum outro motor de composição, licença paga ou avatar é obrigatório. HeyGen permanece um recurso externo escolhido quando você pede geração de avatar ou vídeo, não para editar mídia local. O plano/limite do próprio agente é independente do CineFlux.

## Organização

- `inbox/`: entrada de mídia, original sempre preservado.
- `referencias/`: vídeos autorizados para estudar estilo; não usar como fonte automaticamente.
- `work/`: job, transcrição, EDL, cópias editáveis, prèvias, relatórios. Privado.
- `outbox/`: MP4 final aprovado do fluxo.
- `.agents/skills/`: skill de edição e roteiro, perfil inicial neutro.
- `scripts/`, `assets/`, `effects/`, `runtime/`, `vendor/`: ferramentas, modelos, runtime e ativos necessários.
- `docs/`: manual e referência operacional.

## Edição visual e retorno à conversa

Peça “abra uma revisão editável no Studio” e, depois da alteração, “preserve meus cortes manuais”. O editor local pode abrir no navegador lateral do ChatGPT Desktop quando suportado; também funciona em navegador local. A revisão HTML salva é a fonte para continuar, não um job antigo. Utilize snapshot para preservar a versão.

~~~powershell
python scripts/cineflux-studio.py snapshot --source work/cineflux-flow/MEU-JOB/versions/v01/composition --revision work/studio-v02
python scripts/cineflux-studio.py preview --project work/studio-v02 --port 3917
python scripts/cineflux-studio.py render --project work/studio-v02 --output work/studio-preview.mp4 --start 0 --end 5
~~~

O comando render gera draft; entrega em qualidade delivery exige a aprovação explícita da revisão e o hash correspondente. Pare o servidor local quando não for mais necessário (`stop --project ...`). Nunca exponha a porta publicamente.

## Roteiro, locução e estilo

- Roteiro texto: skill `cineflux-roteiro`. Se a voz original deve ser preservada, não gere outra.
- Nova locução: `python scripts/cineflux-tts.py --input work/roteiro.txt --output work/locucao.wav`. UTF-8, arquivo WAV novo, metadados de síntese. Confira pronúncia com áudio; marca própria pode precisar de grafia fonética.
- Referências: coloque vídeos na pasta `referencias/`; peça proposta de estilo. O agente compara padrões, mostra proposta, só grava preferências após aprovação e não copia pessoas/marcas/músicas. Pedido atual prevalece.
- Recursos: `python scripts/cineflux-assets.py search image "bicycle" --limit 6`; pesquisa apenas metadados. Para imagens e efeitos sonoros, abra a fonte, confira os direitos e registre atribuição. Música: Openverse como primeira consulta CC0/dominio publico, confirmacao da obra e gravacao na origem, importacao autorizada, mix verificada e catalogo incremental privado. Tambem arquivo autorizado ou composicao original permitida. Nao baixar musica protegida.

## Verificação e limitações

Consulte [procedimento de uso](docs/uso.md) para EDL, corte, seções e exportação. A fonte, a prova visual, a revisão, a sincronização e o áudio precisam ser verificados no MP4 exato. Evite exportar o vídeo todo a cada ajuste; use seções e reaproveite aprovadas. 

O kit não contém os vídeos de demonstração ou catálogo de evidências privados. As capacidades de rastreamento, matte e profundidade permanecem com os modelos locais já integrados; não são usadas obrigatoriamente e não precisam determinar esteticamente uma edição. Não instale outros pacotes upstream em duplicidade. O candidato pode exigir ajustes de instalação em Windows independente.

## Licenças

CineFlux: MIT conforme [LICENSE](LICENSE). Bibliotecas e modelos mantêm seus termos próprios; preserve avisos. Piper GPL-3.0-or-later é instalado como ferramenta externa invocada por subprocesso, o modelo é separado. [Proveniência da voz](assets/tts/pt_BR-cadu-medium/PROVENIENCIA.md). Revise direitos de distribuição antes de publicar o kit. Não redistribua mídia pessoal ou recursos sem licença confirmada.

## Integracao com outros projetos

O contrato publico em AGENTS.md explica como um agente de outro projeto usa o CineFlux: envie briefing, criterios e arquivos autorizados; valide o projeto e o MP4 com a skill cineflux-validacao. O relatorio pode ser conferido pelo script cineflux-validar-relatorio.py (completude, nao qualidade). Preferencias editoriais e publicacao seguem o projeto chamador; esse kit nao carrega dados privados nem publica.


### Acionamento por intencao (R26)
O AGENTS.md e a skill principal encaminham pedidos de midia a `.agents/skills/cineflux-recursos/SKILL.md`, que reutiliza `cineflux-assets.py` e a skill `media-use` da versao instalada do HyperFrames. Composicao/render e CLI consultam as skills HyperFrames pinadas, sem adicionar motores ou pagar por um pedido local. Consulte a skill para rotas e licencas; validacao de origem e creditos continuam obrigatorias.

## Trilha e recursos (R27/R29)
O agente avalia recursos aplicaveis antes da previa e guarda a matriz no job. Siga [cineflux-recursos](.agents/skills/cineflux-recursos/SKILL.md): original CC0/PD confirmado na fonte, arquivo autorizado ou composicao original. Catalogo privado por instalacao, iniciado vazio a partir do [modelo](.agents/skills/cineflux-recursos/references/catalogo-musical-modelo.json), cresce somente apos uso real. O kit nao traz faixas, acervo, perfil ou provas pessoais.
