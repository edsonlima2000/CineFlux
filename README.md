# CineFlux

Edite vídeos conversando com o ChatGPT no seu computador. O CineFlux organiza os arquivos, automatiza cortes, gera legendas e efeitos, permite revisar o projeto e exportar o resultado.

## Comece aqui

Você vai precisar de Windows 10 ou 11 (64 bits), uma conta no ChatGPT com acesso ao trabalho local e internet para a configuração inicial.

1. Baixe o ZIP completo na [página de releases](https://github.com/edsonlima2000/CineFlux/releases).
2. No Explorador de Arquivos, clique com o botão direito no ZIP e escolha **Extrair tudo**. Abra a pasta que contém `AGENTS.md`, `README.md`, `scripts/` e `assets/`.
3. Instale o [ChatGPT para Windows](https://chatgpt.com/pt-BR/download/) e entre na sua conta.
4. No aplicativo ChatGPT, abra **Projetos** e crie um projeto local (ou abra diretamente uma pasta). Selecione a pasta extraída do CineFlux.
5. Abra uma nova conversa nesse projeto e escolha trabalhar em **Este computador (This computer)** ou **Local**, quando o seletor estiver disponível. Se sua versão mostrar os modos Chat e Work, use Work.
6. Copie o pedido abaixo na conversa:

> Quero instalar o CineFlux nesta pasta. Leia AGENTS.md e docs/instalacao-windows.md, verifique o que falta, prepare o ambiente e execute a checagem final. Informe se já posso editar meu primeiro vídeo.

O agente verifica Python, FFmpeg e FFprobe e prepara as dependências. Acompanhe e autorize as etapas que forem necessárias. Quando a checagem final confirmar o ambiente pronto, siga para o primeiro vídeo.

Se preferir a interface técnica, escolha **Codex** no seletor de produto do mesmo aplicativo, abra a pasta CineFlux e selecione **Local**. O pedido de instalação é o mesmo. O [manual em PDF](docs/manual-cineflux.pdf) detalha os dois caminhos, a extensão Codex no VS Code, o Codex no terminal e a solução de problemas. Também há a [instalação pelo PowerShell](docs/instalacao-windows.md).

## Primeiro vídeo

1. Envie o material da forma que preferir: copie para `inbox/`, informe um caminho local, indique um link acessível do Google Drive ou de outra fonte autorizada, ou anexe o arquivo ao chat. Para experimentar, use o arquivo `assets/test-fixture/cineflux-speech-fixture-en-v1.mp4`, um vídeo de teste com fala em inglês.
2. Na mesma conversa, peça: "Edite este vídeo em formato vertical 9:16. Preserve a voz e o sentido, sugira cortes, acrescente legendas legíveis e mostre uma prévia."
3. Abra a prévia pelo link ou arquivo entregue na conversa. Confira os cortes, as legendas e o áudio e peça os ajustes desejados.
4. Quando estiver satisfeito, peça para exportar o MP4. O CineFlux salva o resultado em `outbox/` e o agente informa o caminho ou entrega um link/arquivo acessível na conversa.

## O que compõe o CineFlux

| Componente | Função | Como é disponibilizado |
|---|---|---|
| AGENTS.md e skills | Orientações, fluxo de edição e validação | Incluídos no kit |
| Scripts, modelos de composição e efeitos | Executar e personalizar a edição | Incluídos no kit |
| Node.js | Ambiente de execução JavaScript | Runtime incluído; preparado pelo setup |
| Faster Whisper | Transcrição e marcação de tempo | Instalado pelo setup; modelo incluído |
| HyperFrames + GSAP | Composição, animação, revisão e renderização | Instalados pelo setup |
| Piper | Locução em português | Instalado pelo setup; voz Cadu incluída |
| ChatGPT para Windows / Codex | Agente que interpreta os pedidos e usa o CineFlux | Instale o aplicativo; há alternativas VS Code e terminal |
| Python 3.12, FFmpeg e FFprobe | Ambiente Python, edição e inspeção de mídia | Instale no Windows quando necessário |
| OBS Studio | Gravar tela, câmera e microfone | Instalação separada, apenas para gravação |
| Openverse / Wikimedia Commons | Pesquisa de imagens, efeitos sonoros e trilhas | Serviços online consultados pelo CineFlux |

### Integração opcional: HeyGen

Para gerar vídeos com avatares e utilizar o resultado no CineFlux:

1. Abra a área de plugins do ChatGPT, procure **HeyGen** e instale o plugin.
2. Conecte sua conta HeyGen. A geração de vídeos usa os recursos e créditos da sua conta.
3. Gere o vídeo pelo HeyGen, salve-o no computador e indique o arquivo ao CineFlux para editar.

## Organização

- `inbox/`: vídeos e arquivos de entrada.
- `referencias/`: referências de estilo.
- `work/`: projetos editáveis, transcrições, prévias e relatórios.
- `outbox/`: MP4 final.
- `.agents/skills/`: habilidades e instruções de edição.
- `docs/`: manual e documentação operacional.

## Edição e revisão visual

O Studio permite revisar e ajustar o projeto visualmente. Na conversa, peça "abra uma revisão editável no Studio". Depois de fazer alterações, peça "continue a partir da minha revisão salva" para preservar suas mudanças.

## Roteiro, locução e recursos

- **Roteiro:** descreva o objetivo e o público do vídeo; peça que o CineFlux prepare a fala.
- **Locução:** peça uma nova narração ou preserve a voz original.
- **Referências:** coloque exemplos em `referencias/` e solicite uma proposta de estilo.
- **Imagens, trilhas e efeitos sonoros:** informe o tipo de recurso que procura. O CineFlux pesquisa, verifica direitos de uso e integra o material à edição.

O [procedimento de uso](docs/uso.md) mostra como controlar a edição também pelo terminal.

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
