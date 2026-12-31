---
name: cineflux-validacao
description: Validar briefing, previa editavel e arquivo final de qualquer projeto CineFlux local. Complementa a edicao e o roteiro, sem importar regras privadas de canal, sem publicar e sem substituir revisao humana.
---

# Validacao CineFlux - contrato 1.0

Use esta skill junto a cineflux (edicao) e cineflux-roteiro (quando houver roteiro/voz). Receba do projeto chamador: objetivo, publico, midia autorizada, resultado solicitado, formato/dimensoes, criterios especificos de canal e limites. Se o solicitante nao tiver um perfil de estilo aprovado, nao invente preferencias; use somente o briefing atual. Nao importe IDs pessoais, regras de postagem, experimentos ou dados de um mantenedor.

## Antes de editar
- Registre promessa/resultado, fontes reais, perfil aplicavel e a evidência esperada. Separe fatos, hipotese criativa e preferencia. Se for tutorial, preserve passo indispensavel e o retorno visivel; se for outra proposta, adapte a prova ao objetivo.
- Preserve original e voz; planeje cortes, texto, zoom, transicoes, imagem e som com uma razao concreta. Obtenha cut/keep da EDL quando aplicavel, e registre licenca/autorizacao de recursos. Nao gere voz nova, envie midia a terceiros, ou use servico pago sem solicitacao.
- Identifique riscos e faltas de material; nao confunda um plano com a prova de execucao.

## Previa e revisao
- Em 1x, confira enquadramento, legibilidade, ritmo, foco, sincronia, voz inteligivel, continuidade de som, clareza e fidelidade ao objetivo. A abertura e entrega devem ser coerentes; evidencias devem ser reais e demonstrar o que foi prometido. O que for apenas sugestao estetica nao e bloqueio.
- Ao retornar do editor manual, a revisao salva e a fonte. Confirme hash/revisao, preserve edicao manual anterior e revalide cues/metadados. Se nao houver revisao manual, registre nao aplicavel com justificativa.
- Registre elemento/tempo, observacao concreta, consequencia e menor ajuste. Classifique bloqueio, sugestao ou nao verificado. Se faltar capacidade (por exemplo, nao puder ouvir), a dimensao fica pendente, nao aprovada por inferencia.

## Final
- Verifique arquivo real (decode, streams, proporcao/duracao, audio sincronizado, legibilidade e prova). Registre hash da revisao e da saida, midia original preservada e fonte/licenca.
- O parecer editorial e tecnico sao distintos. Aprovacao da previa nao substitui a verificacao do MP4; aprovação do MP4 nao implica autorização para publicar.
- Entregue caminho da previa/projeto/arquivo e relatorio com status: REVISAR se algum bloqueio; PENDENTE se falta evidencia relevante; APROVADO apenas se todos os criterios aplicaveis foram conferidos e a revisao foi explicitamente aprovada pelo usuario. Nao sobrescreva original nem publique.
- O projeto chamador aplica seu proprio validador de canal quando apropriado; CineFlux nao define estrategia de rede social.

Use scripts/cineflux-validar-relatorio.py para verificar a completude do registro; a ferramenta nao julga a qualidade audiovisual e nao substitui sua observacao real. Os campos e exemplos estao no --help.


## R27 - Gate de recursos
Antes de renderizar nova producao, confirme a matriz cineflux-recursos: categorias pertinentes avaliadas, escolhas/dispensas justificadas, custo zero, fonte/licenca e plano por cena. Na previa/final confira uso real, inteligibilidade da voz/mixagem, pertinencia de efeitos/figuras, legibilidade e provas de origem; nao aprovar automaticamente pelo numero de ferramentas. Falta de matriz = pendencia de pre-validacao; nao confundir teste documental com execucao real.


## R28 - Direitos da trilha por destino
Se houver trilha, verifique no manifesto do job origem, licenca/evidencia, atribuicao e destinos cobertos; caso direito extraplataforma seja indeterminado, permitir somente a versao YouTube com direito confirmado. Registre no catalogo local apenas faixa realmente utilizada, via cineflux-recursos. Nao tratar cadastro ou importacao como prova de busca online.

## R29 - Prova musical
Obrigatorio quando trilha usada: origem/autor e licenca verificada da obra/gravacao, acesso permitido, SHA original, ledger ou comando de importacao local, intervalo/ganho/ducking, verificacao de mix no MP4 e licenca por destino. Registro do catalogo so apos uso real. Sem fonte comprovada ou sem presenca demonstrada, marcar pendente/revisar. Escuta perceptual e aprovacao independem da prova tecnica.
