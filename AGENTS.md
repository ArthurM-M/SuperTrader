# AGENTS.md — contrato normativo V9

## Autoridade documental

**Mapa de fontes de verdade:** [`README.md`](README.md) §Fontes de verdade. Em conflito normativo, pare, mostre os trechos e peça decisão — não escolha silenciosamente.

**Estado atual e próximo milestone:** `swingtrade status` / `swingtrade next-milestone` (fonte declarativa: [`project_state.yaml`](project_state.yaml)). Não deduza milestone por leitura cruzada de documentos.

**Onde alterar o quê:** [`AGENT_MAP.md`](AGENT_MAP.md).

## Objetivo

Paper trading agendado com pesquisa quantitativa e persistência de evidências. Paper pode ser autorizado antes de G1 `PASS` para observar a operação, mas nunca prova rentabilidade nem autoriza capital real. `PASS_EXPLORATORY` é resultado do motor, nunca meta configurável.

## Fluxo de trabalho

- Um milestone por tarefa. Inspecione código/Git/dependências, planeje e liste testes; espere aprovação. Teste primeiro, implemente só o escopo autorizado, revise o diff, reporte `PASS/FAIL/BLOCKED` e pare.
- Não declare comando/teste executado sem executá-lo. Sem dado, licença, credencial ou acesso comprovado: `BLOCKED`/`INCONCLUSIVE`.
- Unit tests nunca usam rede/credenciais. Nunca apague/reescreva experimentos ou resultados negativos.
- SQLite é canônico para estado, campanhas, eventos e experimentos; Parquet guarda séries/snapshots; CSV é exportação.
- Ordem e detalhe dos milestones: [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md). Nenhum milestone avança automaticamente.

## Delegação de decisões (D-039)

Dentro de um milestone autorizado, o agente decide como implementar e não precisa de
aprovação para detalhes técnicos equivalentes: estrutura de módulos, nomes, testes,
ferramentas locais, refatorações sem mudança de comportamento e simplificação de
documentação, estado, CLI e automação. Exige aprovação para qualquer mudança
funcional ou científica; **pare** ao encontrar conflito documental; e mostra o impacto
antes de alterar uma decisão existente. Classificação e lista reservada:
[`docs/decisions.md`](docs/decisions.md) (D-039) e [`docs/INVARIANTS.md`](docs/INVARIANTS.md).

## Ordem de integração (resumo normativo)

- M2a: Alpaca Paper read-only, após plano aprovado e credenciais inseridas pelo proprietário no host.
- M2b: uma ordem Paper controlada + cancelamento, com autorização independente.
- M2c: fontes gratuitas auditadas; ledger/preflight de quotas bloqueia backfill sem limites verificados e preserva margem de 10%. Não confundir com os testes da conta.
- M3/M4: matemática, backtest e avaliação; M5/M6/M7: integração operacional, recuperação e campanha.

## Segurança obrigatória

- Somente `backtest`/`paper`. `live` é rejeitado; não há adaptador/caminho de ordem real. Cliente Alpaca paper usa `paper=True` e host fixo.
- Campanha e ordens paper começam desabilitadas; read-only, teste de ordem e campanha contínua exigem aprovações humanas distintas.
- Hospedagem no servidor doméstico Debian Trixie aprovado pelo proprietário. Não contratar nuvem, dados ou serviços pagos nem iniciar trials; energia e internet domésticas incrementais são consideradas desprezíveis pelo proprietário e não são quantificadas. Sem recurso local ou armazenamento externo apropriado, pare e registre o bloqueio.
- Segredos (Alpaca paper, tokens de dados aprovados) só no host, em arquivo protegido, fora do repositório; nunca em chat/Cline, config, logs, exportações ou Git. Chave do provedor do Cline é separada e pode custar.
- Sem runtime de IA; não instalar cliente nem fazer chamadas IA. Sem fila distribuída ou framework multiprovedor na V9.
- Disponibilidade do servidor e da conexão doméstica não é garantida; medir RPO/RTO em drills, sem prazo prometido. Campanha depende de backup fora do host, restore e reconciliação aprovados. Não expor administração à Internet.
- Não contornar `HALT`, `KILL`, reconciliação, estados de ordem desconhecidos, limites de risco ou política de caixa. Timeout não é rejeição.
- Quotas: nenhum backfill em lote sem limites confirmados e preflight; parar na margem e nunca rotacionar contas/chaves.

## Regras quantitativas e científicas

- Não alterar fórmula, threshold, fill, custo, universo, benchmark ou gate para melhorar resultados. Toda hipótese/trial é registrada antes de ler OOS/lockbox.
- Nunca usar dado futuro; testar invariância ao truncamento. Não chamar IEX de SIP. Não classificar `FORMAL` sem evidência de cobertura, PIT e licença.
- Régua congelada passa equivalência. ADF equivale ao `statsmodels.adfuller` pinado em T=50/60/70; caso contrário, aceite bloqueado.
- `BAR_PROXY` é exploratório: eventos pós-submissão, trade-through estrito, participação limitada, fills parciais e cancelamento do restante. Nunca aprova `PASS` pleno.
- Lockbox no `config.yaml` (2025-07-01..2026-10-23) exige freeze e auditoria de contaminação; se consultado antes do freeze, marque contaminado.
- Placebo OU oficial bloqueado até D-021 aprovado: 1.000 séries/cenário, limite superior unilateral ≤5%, controles positivos com poder pré-registrado.
- `risk.max_weight_per_asset=0.25` congelado; gap stress informa perda potencial, não é stop nem limite garantido.
- Preservar os cinco status G1: `PASS`, `PASS_EXPLORATORY`, `NOT_PROVEN`, `FAIL`, `INCONCLUSIVE`. UI só exibe.
- Scheduler respeita `America/New_York`, DST/early closes, é idempotente e não executa ordens perdidas retroativamente; registrar ciclos sem sinal/ordem.

## Arquitetura (não muda a matemática)

Functional Core, Imperative Shell em monólito modular; backtest e paper compartilham a lógica decisória; sem serviços/plugins sem segundo consumidor.

## Relatório de milestone

Arquivos alterados; comandos/saídas reais; aceites; fonte/cobertura/lacunas; Git status/commit; hashes código/config/dados; credenciais apenas presente/ausente; decisões; limitações e itens não executados. Pare e aguarde autorização.
