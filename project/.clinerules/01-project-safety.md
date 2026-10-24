# Regras de segurança — V9

- Um milestone por tarefa; planejar antes de editar; testar, revisar diff, reportar e parar.
- Modos permitidos: `backtest`/`paper`. Não implementar endpoint, função, rota, config ou fallback live.
- Campanha/ordens paper `false` por padrão. Integração read-only, teste de ordem e campanha longa exigem aprovações distintas.
- Unit tests sem rede/credenciais. Não solicitar, colar ou expor segredo em prompt, log, screenshot, exportação ou Git.
- Chaves Alpaca paper e tokens de provedores de dados aprovados só no servidor/arquivo protegido. Cline não precisa dos valores. Chave de API do Cline é separada e pode ter custo.
- Orçamento recorrente USD 0: OCI Always Free, fontes de dados gratuitas, sem trial/upgrade/recurso faturável; respeitar licenças/cotas.
- Não implementar runtime IA, fila distribuída ou framework multiprovedor na V9.
- Não mudar fórmula/parâmetro/fill/custo/benchmark/gate após OOS/lockbox; não apagar experimentos/resultados negativos. SQLite canônico, CSV é exportação.
- IEX não é SIP. Sem cobertura/licença/PIT provados: `EXPLORATORY`/`INCONCLUSIVE`, nunca `FORMAL`.
- Estado desconhecido prende vaga/caixa; timeout não significa rejeição. Não contornar `HALT`/`KILL`.
- Scheduler respeita NY time/DST/early close; janela perdida é registrada e nunca recuperada com envio retroativo.
- Lockbox `2025-07-01..2026-10-23` exige freeze e auditoria de contaminação.

- Oracle Always Free pode reclamar VM ociosa; não gerar carga artificial. Campanha exige backup/restauração externa dentro da cota gratuita, e qualquer perda de VM exige recovery + reconciliação antes de habilitar timers.

- Quotas de provedores: não executar backfill em lote sem limites confirmados e preflight; parar na margem de segurança, nunca rotacionar contas/chaves para contornar limites.
- Oracle recovery: backup/restore testado e reconciliado antes de reativar timers; RPO/RTO devem ser medidos, não prometidos.
- Placebo OU: execução oficial proibida até aprovação humana do D-021 e dos controles positivos.
- Exibir stress de gap como cenário, nunca como limite de perda; não alterar sizing de 25% sem nova decisão.
