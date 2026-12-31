# Usar o CineFlux

Abra o projeto local CineFlux no ChatGPT ou no Codex e peça a edição em linguagem natural. Você pode colocar uma cópia em `inbox/`, informar um caminho local completo, enviar a URL de um arquivo autorizado no Google Drive ou em outra fonte acessível, ou anexar ao chat quando o aplicativo aceitar o formato. O agente localiza ou importa o material com o acesso disponível e prepara uma cópia local para edição, preservando a origem. Se o link ou anexo não estiver acessível, peça o arquivo ou acesso necessário.

Exemplo de pedido:

> Edite este vídeo para um Reels profissional em 9:16. Preserve a narração original, destaque as palavras-chave com movimento e entregue uma prévia antes da final.

O fluxo CineFlux mantém o trabalho em `work/cineflux-flow/<trabalho>/`:

1. Inspeciona a mídia e transcreve localmente com faster-whisper. A mídia não é enviada a serviços externos.
2. Quando o pedido envolver cortes de pausas, cria uma EDL proposta e mostra os intervalos e motivos. A proposta não altera nem renderiza a fonte.
3. Você revisa os cortes. O agente registra cada candidato como `cut` ou `keep`; só então o CineFlux aplica a EDL a uma cópia derivada. A narração preservada segue junto com o vídeo; legendas e janelas de efeitos usam o novo relógio. É possível reverter a configuração sem apagar a origem ou as evidências.
4. O agente monta a composição com os adaptadores disponíveis, gera uma prévia versionada e incorpora os ajustes pedidos.
5. `finalize` exporta um novo MP4 e copia uma segunda via para `outbox/`. A fonte, os projetos e os relatórios permanecem em `work/`. Entregue a prévia e o vídeo final na conversa por link clicável para o arquivo ou anexo, conforme os recursos do aplicativo; informe também o caminho local. Para acesso em outro dispositivo, use a entrega de arquivo pelo chat quando disponível ou o destino de nuvem autorizado pelo usuário. Confirme que a entrega é acessível.

Musica e adicionada apenas quando adequada ao briefing e autorizada: original CC0/PD verificado na origem, arquivo fornecido ou composicao original permitida. O CineFlux gera nova locução local com Piper quando solicitada e pesquisa metadados de imagens e efeitos sonoros não musicais; verifique a licença na fonte e registre o manifesto antes do uso. Docker e WSL2 não fazem parte do ambiente-base.

## Prévia leve e mídia em seções

Em vídeos longos, comece por uma janela de cerca de 10 segundos para o gancho e depois uma seção representativa de 30–45 segundos. Use um projeto novo por trecho com `init --source-start` e `--duration`. Cada trecho tem seu próprio `work/<caso>/`, versão e `preview.report.md`; mantenha uma seção concluída e, se outra falhar, refaça somente a seção com problema usando uma nova versão. O CineFlux não tem retomada parcial dentro de um único MP4.

Transcreva o mesmo arquivo local que será usado para o áudio renderizado. Se a montagem de áudio mudar, crie a transcrição novamente a partir do arquivo montado; `transcribe` guarda um `.meta.json` com o hash da origem e o runner compara essa proveniência ao adicionar legendas. Revise o texto, deixe cues apenas durante a fala e mantenha espaços sem legenda em capturas de interface/controles. Use `--caption-bottom` e `--caption-max-width` para respeitar a área segura. Efeitos são opcionais; `init --no-effect` inicia um trecho sem efeitos.

O relatório legível fica ao lado de cada MP4 e separa pedido pontual de perfil persistente, lista intervalos dos efeitos e distingue o que foi planejado, renderizado e tecnicamente verificado. A verificação técnica não aprova a composição editorial. Rótulos de diagnóstico ficam desligados por padrão; só os ative com `--diagnostic-labels` quando precisar identificar um componente numa prévia.

Defina outro prazo de render por trecho com `--render-timeout-seconds` (padrão 600 segundos; intervalo aceito 30–86400). O log incremental e o arquivo `.run.json` registram etapa, prazo, duração e código de saída. Após aprovar as seções, monte uma lista UTF-8 `sections.txt` na ordem desejada, com um caminho por linha:

```text
file 'work/cineflux-flow/meu-caso/secao-01/versions/v01/previews/preview.mp4'
file 'work/cineflux-flow/meu-caso/secao-02/versions/v01/previews/preview.mp4'
```

Em PowerShell, una-as num arquivo novo. `-n` protege qualquer saída que já exista; vídeo é copiado e o áudio é normalizado/recodificado para AAC, preservando a sincronização:

```powershell
ffmpeg -n -f concat -safe 0 -i .\sections.txt -c:v copy -af "aresample=async=1:first_pts=0" -c:a aac -ar 48000 -b:a 192k -movflags +faststart .\work\meu-caso\reel-unido.mp4
ffprobe -v error -show_streams -show_format -of json .\work\meu-caso\reel-unido.mp4
```

Confirme a duração, presença dos dois streams e sincronismo do arquivo unido antes de entregá-lo. Não inclua a lista, a mídia de trabalho ou relatórios privados no ZIP.

## Comandos do fluxo

Depois de preparar o ambiente com `scripts/setup-cineflux.ps1` e carregar `scripts/cineflux-env.ps1`, a edição de pausas usa estes comandos:

```powershell
$project = 'work/cineflux-flow/<trabalho>'
$source = 'inbox/<nome-do-video-local>'
& $env:CINEFLUX_PYTHON scripts/cineflux-flow.py init --source $source --project $project --duration 45
& $env:CINEFLUX_PYTHON scripts/cineflux-flow.py transcribe --project $project --language pt
& $env:CINEFLUX_PYTHON scripts/cineflux-flow.py propose-edl --project $project
```

Revise `analysis/edl/proposals/edl-vNN-review.md` e o JSON adjacente. Para registrar decisões individuais, informe cada ID:

```powershell
& $env:CINEFLUX_PYTHON scripts/cineflux-flow.py review-edl --project $project --cut-decision cut-01=cut --cut-decision cut-02=keep
& $env:CINEFLUX_PYTHON scripts/cineflux-flow.py apply-edl --project $project
```

Para recusar todos os cortes, execute `review-edl --reject-suggested`. Para aprovar todos, o agente só pode usar `--approve-suggested` depois de você ter revisado e autorizado a lista. Uma tentativa de aplicar enquanto houver corte `pending` é recusada.

O comando `revert-edl` restaura o job anterior somente se ele ainda não tiver sido alterado depois da aplicação; mídia, jobs e evidências derivados nunca são apagados pela reversão.

## Entrada única do agente

As instruções persistentes estão em [AGENTS.md](../AGENTS.md). Não é necessário abrir a interface Free247Editor, uma pasta do Herk ou uma pasta do Heditor.

## Pedir uma edição pelo estilo pessoal

A skill `.agents/skills/cineflux/SKILL.md` é carregada pelo Codex no projeto CineFlux. Se você disser “edite no meu estilo”, ela lê `.agents/skills/cineflux/meu-estilo.md`, escolhe o gancho e as ênfases a partir da fala e usa o fluxo local já existente. Não precisa informar timecodes. No ZIP do aluno, o perfil começa neutro e editável; altere-o diretamente ou peça explicitamente ao Codex para guardar uma preferência duradoura. Um pedido pontual não é salvo no perfil.

A proposta de pausas continua sendo revisada: o agente mostra a EDL e espera sua decisão por corte antes de aplicar. A prévia também é entregue para revisão; a final só é exportada depois da sua aprovação. O plugin HeyGen é separado e só entra quando você pedir para gerar um avatar.

## Criar ou revisar um roteiro falado

Para escrever ou revisar roteiro de vídeo, fala para câmera ou locução, use a skill `.agents/skills/cineflux-roteiro/SKILL.md`. Ela carrega `.agents/skills/cineflux-roteiro/tom-de-voz-natural.md`, um perfil independente e editável baseado nas preferências de voz fornecidas pelo usuário. O perfil se aplica ao texto que será falado; não altera transcrições nem reescreve a narração já gravada. Um pedido direto na conversa prevalece.

A skill organiza a fala para soar natural quando lida em voz alta e preserva a precisão dos fatos. Indicações visuais podem ser separadas do texto falado quando ajudarem a gravação. O CineFlux entrega o roteiro como texto e, se você solicitar locução nova, usa Piper local com o comando `python scripts/cineflux-tts.py --input work/roteiro.txt --output work/locucao.wav`. Para editar um vídeo existente, siga a skill de edição CineFlux e preserve a narração original.


## Recursos audiovisuais por conversa (R26)
Um pedido como "encontre uma foto de um computador", "adicione um clique na tela" ou "use esta trilha autorizada" aciona a skill `cineflux-recursos` mesmo sem edicao completa. O agente le o AGENTS.md e a skill especifica e, quando usa HyperFrames, as instrucoes `media-use`/CLI pinadas. Busca de imagem/efeito via `scripts/cineflux-assets.py` e apenas metadados; a licenca e confirmada na origem. Efeitos locais podem ser usados via HyperFrames sem conta/creditos. Musica: consultar catalogo privado, pesquisar Openverse CC0/PD e conferir a fonte; importar original permitido, arquivo autorizado ou composicao original, nunca baixar musica protegida. Registrar rota, fontes, autoria, direitos e arquivos utilizados. Nenhum servico pago obrigatorio.

## Fluxo musical repetivel (R29)
Briefing e matriz R27 -> catalogo local -> metadados Openverse CC0/dominio publico -> prova de origem e autoria da obra e gravacao -> arquivo permitido -> importacao/mix -> verificacao no MP4 -> catalogar por SHA256 apos uso. Nunca usar preview como atalho ou pagar/login sem autorizacao. O catalogo de cada instalacao comeca vazio pelo modelo da skill. Ausencia de prova impede aprovar a faixa.
