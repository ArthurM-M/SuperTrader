# AGENT_MAP — onde olhar antes de abrir a especificação

Mapa curto para localizar o módulo certo. **Não** substitui `docs/SPEC.md`,
`docs/VALIDATION_SPEC.md`, `docs/IMPLEMENTATION_PLAN.md` nem `docs/decisions.md`:
apenas diz qual arquivo abrir e qual é o limite de responsabilidade.

Estado atual, bloqueios e próximo milestone: `project_state.yaml` ou
`swingtrade status` (ver [`README.md`](README.md)).

## Entradas da aplicação

| Caminho | Papel |
|---|---|
| [`config.yaml`](config.yaml) | única fonte dos valores numéricos; validado antes de qualquer I/O |
| [`src/swingtrade/cli.py`](src/swingtrade/cli.py) | CLI read-only (`__main__` → `main`); `COMMAND_NAMES` é a lista canônica |
| [`src/swingtrade/__main__.py`](src/swingtrade/__main__.py) | `python -m swingtrade` |
| [`src/swingtrade/storage/schema.sql`](src/swingtrade/storage/schema.sql) | schema SQLite canônico (v2) |
| [`src/swingtrade/data/reference/`](src/swingtrade/data/reference) | artefato congelado do calendário NYSE + `CALENDAR_META.json` |
| [`project_state.yaml`](project_state.yaml) | estado consultável do projeto (IDs, status, caminhos) |

## Diretórios

| Diretório | Conteúdo |
|---|---|
| `src/swingtrade/config/` | schema Pydantic, carregador, segredos, política de runtime, hashes |
| `src/swingtrade/core/` | guard de execução paper, lock, gates G1, logging, tempo, redação |
| `src/swingtrade/data/` | PIT, instrumentos, ações corporativas, períodos, calendário |
| `src/swingtrade/storage/` | SQLite, ledger, Parquet, manifestos, publicação, CSV |
| `src/swingtrade/schedule/` | planejamento da sessão, ledger de transições, executor único |
| `src/swingtrade/` (raiz) | `cli.py`, `status.py`, `error_catalog.py`, `strict_yaml.py` |
| `tests/` | suíte offline; markers em `swingtrade.status` |
| `docs/` | especificações normativas e registros |
| `reports/` | evidências e resumos de auditoria |
| `scripts/` | geração do calendário e do manifesto (execução manual) |

## Módulos por responsabilidade

| Área | Módulos | Limite |
|---|---|---|
| Configuração | `config/models.py`, `config/loader.py`, `config/secrets.py`, `config/policy.py`, `config/hashing.py`, `config/errors.py`, `strict_yaml.py` | só valida/normaliza `config.yaml`; não contém matemática |
| Dados/PIT | `data/pit.py`, `data/instruments.py`, `data/corporate_actions.py`, `data/periods.py` | disponibilidade temporal e identidade; sem regra de trade |
| Calendário | `data/calendar.py`, `data/reference/*` | sessões, DST, early close, vintage |
| Storage | `storage/sqlite.py`, `storage/schema.sql`, `storage/ledger.py`, `storage/pit_store.py`, `storage/publication.py`, `storage/parquet.py`, `storage/manifest.py`, `storage/csv_io.py` | persistência append-only; não decide nada |
| Scheduler | `schedule/engine.py`, `schedule/ledger.py`, `schedule/steps.py` | at-most-once por `(sessão, etapa)`; sem timers implementados |
| Execução | `core/execution.py` | guardrail paper; `ORDER_CAPABLE_MODULES` vazio até M2b |
| Diagnóstico | `status.py`, `error_catalog.py` | estado, catálogo e plano de testes; nunca escreve |

## Arquivos normalmente alterados por tipo de tarefa

| Tarefa | Abrir/alterar |
|---|---|
| configurar valor numérico | `config.yaml` (e atualizar o hash congelado no teste correspondente, com decisão registrada) |
| novo guardrail de configuração | `config/models.py` + `tests/test_config_validation.py` |
| versão de schema/tabela | `storage/schema.sql` + `storage/migrations/` + `storage/sqlite.py` + `tests/test_schema_migration.py` |
| leitura PIT | `data/pit.py` + `storage/pit_store.py` + `tests/test_pit_*.py` |
| sessão/etapa do dia | `schedule/steps.py`, `schedule/engine.py` + `tests/test_scheduler_*.py` |
| comando novo de CLI | `cli.py` (`COMMAND_NAMES` e handler) + `tests/test_cli*.py` + `status.py` se for diagnóstico |
| milestone/estado | `project_state.yaml` + `docs/IMPLEMENTATION_PLAN.md` + `docs/decisions.md` |
| código de erro novo | `error_catalog.py` (o teste falha se faltar) + `docs/ERROR_CODES.md` |

## Não alterar fora do milestone correspondente

| Arquivo | Motivo |
|---|---|
| `config.yaml` | SHA-256 congelado; mudança exige decisão registrada (`docs/decisions.md`) |
| `src/swingtrade/data/periods.py` | períodos/lockbox normativos |
| `src/swingtrade/data/reference/*` | artefato de calendário com hashes em `CALENDAR_META.json` |
| `src/swingtrade/storage/migrations/*` | migração histórica v1→v2 |
| `src/swingtrade/core/execution.py` | guardrails de execução; `ORDER_CAPABLE_MODULES` só muda em M2b |
| `docs/SPEC.md`, `docs/VALIDATION_SPEC.md` | hipótese/matemática/gates; mudança = nova hipótese |
| `docs/decisions.md` | decisões aprovadas; novas entradas exigem aprovação humana |
| `docs/GUI_SPEC.md` | especificação futura; não gera código antes de I1 |
| `reports/*` | evidência histórica; nunca reescrever |

## Comandos

```bash
swingtrade status                 # estado único (JSON; --format human)
swingtrade doctor                 # diagnóstico agregado, offline
swingtrade next-milestone         # próximo milestone + bloqueios + testes
swingtrade verify-milestone       # falha se o estado estiver incompleto/ambíguo
swingtrade verification-plan      # markers e comandos por milestone
swingtrade error-codes            # catálogo de erros
pytest -m "safety or meta"        # mínimo obrigatório em qualquer milestone
```
