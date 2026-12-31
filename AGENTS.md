# Instruções de uso do CineFlux

Esta pasta é a raiz do kit. Leia README.md, docs/manual-cineflux.html e docs/uso.md antes de recomendar ou editar. Use as skills locais cineflux e cineflux-roteiro conforme a intenção; não abra projetos upstream. A versão atual é candidata, não release confirmado.

- Preserve a mídia original e voz existente; trabalhe em cópias versionadas em work/. Use .agents/skills/cineflux/meu-estilo.md e work/perfil-pessoal-local.md se aprovado. Um pedido pontual não vira preferência permanente.
- Antes de aplicar uma EDL, mostre todos os intervalos e razões; aguarde decisões explícitas cut/keep. Remapeie cues e efeitos e valide áudio. Não marque uma prévia como final sem aprovação.
- Ao pedir edição manual, gere uma revisão independente com cineflux-studio.py snapshot, abra preview local e apresente URL. Ao retornar à conversa, o HTML salvo pelo Studio é a referência; não recompile job antigo automaticamente. Faça nova revisão para ajustes posteriores. Render, revise, confirme sincronismo e preserve hash; final exige aprovação da revisão.
- Nova locução somente por solicitação: Piper local, scripts/cineflux-tts.py, voz Cadu não clonada. Não reescrever ou substituir a fala original. 
- Para aprender estilo, leia .agents/skills/cineflux/aprendizado-de-estilo.md. Múltiplas referências são exemplos autorizados; proponha regras e obtenha aprovação antes de salvar. Não copie conteúdo, identidade ou música.
- Recursos: scripts/cineflux-assets.py busca metadados, não autoriza uso. Abra origem, verifique licença, autoria e restrições, registre o arquivo autorizado e atribuição. Música pela rota R28.1/R29: arquivo autorizado, original CC0/PD verificado ou composição original permitida. Não busque música protegida. Não envie mídia privada a terceiros.
- OBS para captura autorizada; janela específica é preferível. Não capture dados pessoais. Nenhum serviço pago obrigatório. HeyGen só por pedido de geração externa.
- Antes da entrega: decode, streams, tempos, vídeo em 1×, áudio inteligível, legendas e prova real. Não sobrescreva saídas existentes ou publique sem autorização. Se faltar capacidade ou houver falha, identifique a etapa e o limite real.

## Contrato publico de integracao e validacao - v1.0

Projetos chamadores devem ler este AGENTS.md no kit instalado e fornecer objetivo, publico, formato, fontes autorizadas, resultado e criterios editoriais externos. O kit nao inclui regras privadas de canais ou de outra pessoa. Use .agents/skills/cineflux-validacao/SKILL.md em conjunto com cineflux e, se aplicavel, cineflux-roteiro. Valide briefing, previa, revisao manual (se houver) e arquivo real, mantendo status separados de evidencias e aprovacao. Verifique completude pelo scripts/cineflux-validar-relatorio.py; ele nao avalia qualidade audiovisual. Retorne projeto editavel, previa, relatorio e MP4 quando autorizado. O chamador aplica seu validador de canal e decide publicacao; o CineFlux nao publica. Se nao houver fonte, ferramenta, permissao ou evidencia, reporte pendencia em vez de simular sucesso.


## Roteamento de skills por intencao (R26)

Antes de abrir outra ferramenta ou instalar componente, confira os recursos locais e consulte somente as skills pertinentes. Este mapa vale tambem para pedidos isolados de midia, nao apenas para edicao completa.
- Roteiro/locucao textual: `.agents/skills/cineflux-roteiro/SKILL.md`; voz nova somente a pedido pelo Piper local.
- Edicao por conversa, timeline e perfil: `.agents/skills/cineflux/SKILL.md`; para compor, animar, editar HTML ou renderizar, leia `node_modules/hyperframes/dist/skills/hyperframes/SKILL.md`; para comando, preview, lint, inspecao ou render HyperFrames, leia tambem `node_modules/hyperframes/dist/skills/hyperframes-cli/SKILL.md`.
- Imagem, icone, logo, video de apoio, efeito sonoro, trilha, importacao de midia: `.agents/skills/cineflux-recursos/SKILL.md`. Ela usa `node_modules/hyperframes/dist/skills/media-use/SKILL.md` quando pertinente e `scripts/cineflux-assets.py` para pesquisa licenciada; nao tratar disponibilidade de catalogo como autorizacao de uso.
- Revisao e entrega: `.agents/skills/cineflux-validacao/SKILL.md`; respeitar os gates de aprovacao e evidencia.

Use os arquivos da versao HyperFrames fixada no lock, sem instalar outra copia ou atualizar automaticamente. Se uma skill upstream referenciada nao existir no pacote instalado, declare a capacidade ausente e use o fluxo aprovado existente; nao invente comando. As regras do CineFlux, direito de uso, privacidade e autorizacao corrente prevalecem sobre defaults upstream. Registre skills consultadas, rota escolhida ou dispensada, comandos/evidencias e licencas no plano/relatorio. Acionamento condicional nao autoriza geracao paga, upload, telemetria ou download de musica protegida.


## R27 - Pre-validacao de recursos de custo zero
Em toda nova producao, acione cineflux-recursos antes de fechar a pre-validacao. Avalie as categorias aplicaveis e as ferramentas gratuitas disponiveis; escolha as que agregam ao objetivo, sem novos creditos nem assinatura. Exija matriz de recursos com uso/dispensa fundamentados no plano e confira-a na validacao. Nao force todos os efeitos/ativos. R21/R26 e direitos permanecem.

## R28.1/R29 - Trilha musical no fluxo de distribuicao
Antes da pre-validacao, acione cineflux-recursos e a matriz R27; verifique catalogo privado e Openverse CC0/PD como primeira fonte de metadados. Confirme origem, autoria, composicao/gravacao, acesso, hash e destinos antes de importar original permitido. Use arquivo local autorizado e mix nativa; valide presenca no MP4, voz e licencas. So catalogar apos uso real, deduplicar por SHA256; inicializar pelo modelo vazio da skill em work/catalogo-musical/catalogo.json. Sem acervo, tracks, dados pessoais, download protegido, gastos ou publicacao automatica. R29 prevalece sobre restricoes antigas conflitantes.
