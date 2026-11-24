# Sistema Quantitativo de Swing Trade — V9

**Objetivo:** operar campanhas agendadas de paper trading via Alpaca, colher evidências operacionais e pesquisar uma estratégia quantitativa sem assumir rentabilidade. Runtime planejado na Oracle Cloud Always Free, custo recorrente de US$ 0. A V9 não possui caminho `live`.

> **Status:** pacote de especificações, configuração e runbooks. M0 (guardrails/config/ledger) e M1-A (PIT, Parquet, calendário, scheduler) implementados e aceitos em 24/10/2026; M1-B (host Oracle) bloqueado até aprovação. **Estado consultável:** `swingtrade status` (JSON determinístico) ou [`project_state.yaml`](project_state.yaml). Trabalhe um milestone por vez, com `docs/VIBECODING_GUIDE.md`.

## Comece aqui

1. Rode `swingtrade status` (ou `swingtrade next-milestone`) para saber onde o projeto está, o que bloqueia e quais testes executar.
2. Leia este README e `AGENTS.md`; use `AGENT_MAP.md` para achar o módulo certo.
3. Conduza o Cline passo a passo com `docs/VIBECODING_GUIDE.md`.
4. No `docs/IMPLEMENTATION_PLAN.md`, execute apenas o próximo milestone não concluído.
5. Antes de mudar parâmetros ou resolver bloqueios, registre e aprove em `docs/decisions.md`.

```bash
swingtrade status                 # estado único (--format human para leitura)
swingtrade doctor                 # configuração, hashes, schema, calendário, lock, credenciais
swingtrade verify-milestone       # falha se o estado estiver incompleto/ambíguo
swingtrade verification-plan      # markers e comando de teste por milestone
pytest -m "safety or meta"        # mínimo obrigatório em qualquer milestone
```

**Ordem geral:** M0–M1 → M2a/M2b → M2c → M3 → M4 → M5–M7 → I1–I3 (escopos e aceites em `docs/IMPLEMENTATION_PLAN.md`).

## Fontes de verdade (mapa único de autoridade)

| Arquivo | Responsabilidade |
|---|---|
| [`project_state.yaml`](project_state.yaml) | estado consultável: milestone atual, bloqueios, aprovações, escopo |
| [`AGENT_MAP.md`](AGENT_MAP.md) | mapa curto de diretórios/módulos e do que alterar por tarefa |
| [`config.yaml`](config.yaml) | valores numéricos únicos; campanha/ordens iniciam desabilitadas |
| [`docs/SPEC.md`](docs/SPEC.md) | hipótese, dados, matemática, risco e execução |
| [`docs/VALIDATION_SPEC.md`](docs/VALIDATION_SPEC.md) | métricas, inferência, placebo OU e gates |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | ordem de construção, milestones e aceites |
| [`AGENTS.md`](AGENTS.md) | contrato operacional único do agente (fluxo, segurança, relatório) |
| [`docs/INVARIANTS.md`](docs/INVARIANTS.md) | classes de valor (congelado/configurável/guardrail) e quem decide cada mudança (D-039) |
| [`docs/ERROR_CODES.md`](docs/ERROR_CODES.md) | catálogo compacto de erros (`swingtrade error-codes`) |
| [`docs/VIBECODING_GUIDE.md`](docs/VIBECODING_GUIDE.md) | passo a passo com o Cline e checkpoints de aprovação |
| [`docs/ORACLE_FREE_RUNBOOK.md`](docs/ORACLE_FREE_RUNBOOK.md) | deploy Oracle, preflight M1-B, credenciais, backup e recuperação |
| [`docs/GUI_SPEC.md`](docs/GUI_SPEC.md) | especificação futura da interface (sem código antes de I1) |
| [`docs/DATA_SOURCE_AUDIT.md`](docs/DATA_SOURCE_AUDIT.md) | provedores, dados PIT, licenças, quotas e cobertura |
| [`docs/decisions.md`](docs/decisions.md) | decisões aprovadas, bloqueios e pré-registros |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | histórico de versões e mudanças da V9 |
| [`docs/MANIFEST.md`](docs/MANIFEST.md) | tamanhos e SHA-256 dos arquivos entregues |
| [`reports/M1_SUMMARY.md`](reports/M1_SUMMARY.md) | resumo curto do aceite M1 (evidência detalhada em `M1_EVIDENCE.md`) |

Se dois documentos conflitarem, não escolha por conta própria: mostre os trechos e pare em `BLOCKED` até a fonte de verdade ser corrigida.

## Três avaliações distintas

1. `DATA_READINESS`: os dados atuais são adequados às decisões?
2. `SCIENTIFIC_GATE`: a evidência histórica sustenta a conclusão sobre a estratégia?
3. `PAPER_OPERATIONAL_GATE`: sistema, API, ordens, persistência e recuperação funcionam?

Um gate não substitui outro. `PASS_EXPLORATORY` é resultado do procedimento de validação, nunca meta garantida. Resultados negativos e inconclusivos são válidos.

## Limites inegociáveis

Contrato normativo completo em [`AGENTS.md`](AGENTS.md); abaixo, o resumo.

- Sem `live`, sem rotas de ordens reais.
- Custo recorrente US$ 0: sem upgrades, trials ou fallback pago; sem contornar quotas.
- SQLite é a fonte operacional canônica; Parquet guarda séries/snapshots; CSV é exportação.
- Campanha e ordens desligadas por padrão; nenhuma ativação automática.
- Lockbox `2025-07-01..2026-10-23` exige auditoria de contaminação e pode não ser independente.
- Oracle Free não é disponibilidade garantida; backup/restore e reconciliação são pré-requisitos.
