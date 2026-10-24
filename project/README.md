# Sistema Quantitativo de Swing Trade — V9

**Objetivo:** operar campanhas agendadas de paper trading via Alpaca, colher evidências operacionais e pesquisar uma estratégia quantitativa sem assumir rentabilidade. Runtime planejado na Oracle Cloud Always Free e custo recorrente inicial de US$ 0. A V9 não possui caminho `live`.

> Este pacote contém especificações, configuração e runbooks. M0 (guardrails, config,
> ledger) e M1-A (PIT, Parquet, calendário, scheduler idempotente) estão implementados;
> M1-A foi aceito em 24/10/2026 e M1-B (host Oracle) permanece bloqueado até aprovação do
> proprietário. Implementar um milestone por vez, seguindo `VIBECODING_GUIDE.md`.

## Comece aqui

1. Leia este README e `AGENTS.md`.
2. Use `VIBECODING_GUIDE.md` para conduzir o Cline passo a passo.
3. Em `IMPLEMENTATION_PLAN.md`, trabalhe apenas no primeiro milestone não concluído.
4. Antes de mudar parâmetros ou resolver bloqueios, registre e aprove a decisão em `docs/decisions.md`.

## Fontes de verdade

| Arquivo | Responsabilidade |
|---|---|
| [`config.yaml`](config.yaml) | parâmetros e flags únicas; campanha/ordens iniciam desabilitadas |
| [`SPEC.md`](SPEC.md) | hipótese, dados, matemática, risco e execução |
| [`VALIDATION_SPEC.md`](VALIDATION_SPEC.md) | métricas, inferência, placebo OU e gates |
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | ordem de construção, milestones e aceites |
| [`AGENTS.md`](AGENTS.md) / [`.clinerules/01-project-safety.md`](.clinerules/01-project-safety.md) | contrato e guardrails do agente |
| [`VIBECODING_GUIDE.md`](VIBECODING_GUIDE.md) | passo a passo para trabalhar com o Cline e aprovar checkpoints |
| [`ORACLE_FREE_RUNBOOK.md`](ORACLE_FREE_RUNBOOK.md) | deploy, credenciais seguras, backup e recuperação |
| [`GUI_SPEC.md`](GUI_SPEC.md) | interface de supervisão |
| [`docs/DATA_SOURCE_AUDIT.md`](docs/DATA_SOURCE_AUDIT.md) | provedores, dados PIT, licenças, quotas e cobertura |
| [`docs/decisions.md`](docs/decisions.md) | decisões aprovadas, bloqueios e pré-registros |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | histórico de versões |
| [`docs/MANIFEST.md`](docs/MANIFEST.md) | tamanhos e SHA-256 dos arquivos entregues |
| [`ALTERACOES_V9.md`](ALTERACOES_V9.md) | resumo da revisão V9 |

## Ordem de trabalho

- M0–M1: guardrails, armazenamento, contratos PIT, calendário e host OCI mínimo; timers desligados. M1-A está implementado e aceito em 24/10/2026; M1-B depende de aprovação em `docs/M1B_ORACLE_PREFLIGHT.md`.
- M2a: Alpaca Paper somente leitura; M2b: uma ordem limitada controlada e cancelamento, com autorização independente.
- M2c: auditoria de dados gratuitos e preflight de quotas. IEX não é SIP; sem fonte de liquidez auditada, estratégia permanece em `shadow`.
- M3: matemática de referência e harness placebo OU; teste oficial bloqueado até aprovação D-021.
- M4: backtest, risco, stress tests de gaps, benchmarks, gates e lockbox.
- M5–M7: telemetria, backup/restore e campanhas; `shadow` primeiro, `paper_execution` com aprovação separada.
- I1–I3: UI após estabilização do motor, ledger e recuperação.

## Três avaliações distintas

1. `DATA_READINESS`: os dados atuais são adequados às decisões que seriam tomadas?
2. `SCIENTIFIC_GATE`: a evidência histórica sustenta a conclusão sobre a estratégia?
3. `PAPER_OPERATIONAL_GATE`: sistema, API, ordens, persistência e recuperação funcionam corretamente?

Um gate não substitui outro. `PASS_EXPLORATORY` é um resultado do procedimento de validação, nunca uma meta garantida. Resultados negativos e inconclusivos são válidos.

## Limites inegociáveis

- Sem live, sem rotas de ordens reais.
- US$ 0 de custo recorrente; sem upgrades, trials ou fallback pago.
- Sem contornar quotas, reduzir o universo ou mudar limites para obter uma aprovação.
- SQLite é a fonte operacional canônica; Parquet guarda séries/snapshots; CSV é exportação.
- Campanha e ordens desligadas por padrão; nenhuma ativação automática.
- Lockbox `2025-07-01..2026-10-23` requer auditoria de contaminação e pode não ser independente.
- Oracle Free não é disponibilidade garantida; backup/restore e reconciliação são pré-requisitos.

Leia `ALTERACOES_V9.md` para o inventário de mudanças. Consulte as fontes oficiais atuais antes de usar cada plano/provedor: as evidências iniciais estão registradas em `docs/DATA_SOURCE_AUDIT.md`.
