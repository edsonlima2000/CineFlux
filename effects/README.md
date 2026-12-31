# CineFlux Effects

Catálogo experimental de efeitos audiovisuais, independente da origem dos padrões. Efeito é uma operação parametrizada; estilo é uma combinação editorial de efeitos, ritmo, legenda, transição e regras de uso. O agente deve escolher pelo que a fala pede e pelo custo/compatibilidade, e não aplicar tudo de uma vez.

## Contrato

O arquivo [catalog.json](catalog.json) é a fonte de dados. Cada efeito declara finalidade, implementação real, dependências, parâmetros, disponibilidade, custo e restrições. Estados:

- `implemented-existing`: já usado em capacidade CineFlux verificada.
- `prototype`: em prova, ainda não promovido a capacidade estável.
- `optional`: só ativar quando necessário.
- `optional-not-installed`: depende de tecnologia/modelo ausente do ambiente base.
- `deferred`: não implementado; exige desenho separado.

Estilos devem referenciar IDs do catálogo. Cada uso em produção deve ser vinculado a uma fala/beat, ter duração/margem definidos e passar por verificação técnica e visual. Mantenha o teste reprodutível e sem aleatoriedade não controlada.

## Próxima etapa

O laboratório em [lab](lab/README.md) gera três composições comparativas e duas demonstrações curtas focadas: cartão 3D CSS e zoom tipográfico. Usa só os pins locais e trechos isolados da gravação CineFlux; não instala MediaPipe, Depth Anything, Three.js, Rapier ou SVGO.

A [prova de texto atrás da pessoa](lab/README.md#texto-atrás-da-pessoa) usa o recorte do Heditor instalado na etapa de unificação do Windows.

## Fluxo local parametrizado

O fluxo de edição usa `scripts/cineflux-flow.py`: `init` inspeciona/copia um MP4 e grava `job.json`; `preview` renderiza uma versão identificada; `revise` registra parâmetros novos e cria outra versão; `verify` mede mídia e áudio; `finalize` gera um arquivo sem rótulo de teste ou marca CineFlux/VineFlux do projeto. O job agora aceita múltiplos adaptadores não sobrepostos; duplicatas e conflitos são rejeitados. Uma composição sequencial de `animated-cards` e `svg-motion` passou preview/final/verify, mas as combinações requeridas pelos 49 presets ainda não foram validadas. Consulte [a especificação](../specs/cineflux-fluxo-edicao/requirements.md) e [a configuração reproduzível](../docs/configuracao.md#fluxo-local-parametrizado-do-cineflux).

Tracking de pontos, depth-look e cena Three.js/Rapier possuem provas E2 isoladas. O [catálogo](catalog.json) e a [spec de capacidades](../specs/heditor-capacidades/requirements.md) distinguem essas demonstrações da integração ao job e da validação de cada assinatura de estilo; não os trate como opções já disponíveis no fluxo normal.
