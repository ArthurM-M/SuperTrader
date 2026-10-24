# M1-A — evidências verificáveis

**Escopo:** software e testes locais de M1-A. Nenhum recurso Oracle foi criado, nenhuma
credencial foi lida, nenhuma rede foi usada em runtime e nenhum timer/serviço/ordem foi
habilitado. `M1-B` permanece `NOT_STARTED` até aprovação explícita do proprietário.

| Item | Valor |
|---|---|
| Commit base (M0 aceito) | `aef48dbeb1f4387ac6781d5f518771b1a897a20c` |
| Python | 3.12.14 |
| `polars` | 1.44.2 (runtime, pinado) |
| `pandas-market-calendars` | 5.5.0 (dev, pinado; só geração do calendário) |
| `config.yaml` SHA-256 | `f55a798656b1d327669f4345e987f7e341c518d0b65db6a6fd0c58ba09bc743a` (inalterado) |
| Schema SQLite | `PRAGMA user_version = 2` |

---

## 1. Calendário NYSE (M1A-06..08)

Gerado por `scripts/build_nyse_calendar.py` a partir do oráculo e congelado em
`src/swingtrade/data/reference/`.

| Artefato | Valor |
|---|---|
| Sessões 2015-01-01..2030-12-31 | 4021 |
| Early closes | 34 |
| Fatos de conhecimento | 36 (34 early closes + 2 fechamentos extraordinários) |
| SHA-256 `nyse_schedule.csv` | `0c92b4d938cd74a689105100aead4454f62f8f7e07107f01ed60750e45564d71` |
| SHA-256 `nyse_calendar_knowledge.csv` | `bfd784be7eec70260166938100c22746f2b8b495c73c77621674fc9abd7ed218` |
| Papel da paridade | `CONSISTENCY_NOT_INDEPENDENT` (mesma biblioteca gerou o artefato) |

### Feriados de 2026 (fechados, lidos do artefato)

`2026-01-01`, `2026-01-19`, `2026-02-16`, `2026-04-03`, `2026-05-25`, `2026-06-19`,
`2026-07-03`, `2026-09-07`, `2026-11-26`, `2026-12-25` — todos retornam
`is_session == False`.

Fechamentos extraordinários verificados no artefato: `2018-12-05` e `2025-01-09`
(`availability_evidence = LIBRARY_DATA`, `announced_at = null`; o runtime falha fechado
com `CALENDAR_VINTAGE_UNAVAILABLE` quando PIT é exigido antes do snapshot).

### Early closes de 2026

| Sessão | Fechamento oficial (UTC) |
|---|---|
| 2026-11-27 | 18:00 |
| 2026-12-24 | 18:00 |

### DST — sessões reais imediatamente antes e depois das transições

| Sessão | Abertura UTC | Fechamento UTC | Observação |
|---|---|---|---|
| 2026-03-06 (sex, EST) | 14:30 | 21:00 | antes da transição |
| 2026-03-09 (seg, EDT) | 13:30 | 20:00 | depois da transição |
| 2026-10-30 (sex, EDT) | 13:30 | 20:00 | antes da transição |
| 2026-11-02 (seg, EST) | 14:30 | 21:00 | depois da transição |

Domingos 2026-03-08 e 2026-11-01 não são sessões: `plan_session` retorna vazio e nenhum
claim ou `MISSED_WINDOW` é gerado.

### Plano em dia de early close (2026-11-27)

| Etapa | Âncora UTC | Deadline UTC |
|---|---|---|
| PREOPEN_INGEST | 11:00 | 11:10 |
| VIX_SNAPSHOT | 15:00 | 18:00 (limitado ao fechamento oficial) |
| ORDERS | 17:45 | 17:58 |

## 2. Scheduler (M1A-10..12)

Execução real com handler que falha sempre, relógio e `sleeper` injetados, sessão
2026-03-09, etapa `ORDERS` (âncora 19:45 UTC para fechamento 20:00 UTC):

```
StepOutcome(session_date='2026-03-09', step='ORDERS', decision='EXECUTE',
            executed=True, attempts=3, terminal='FAILED_FINAL',
            reason='ATTEMPTS_EXHAUSTED')
```

Transições persistidas (append-only):

| kind | attempt_no | occurred_at_utc |
|---|---|---|
| CLAIMED | - | 2026-03-09T19:45:00Z |
| ATTEMPT_STARTED | 1 | 2026-03-09T19:45:00Z |
| ATTEMPT_FAILED | 1 | 2026-03-09T19:45:00Z |
| ATTEMPT_STARTED | 2 | 2026-03-09T19:46:00Z |
| ATTEMPT_FAILED | 2 | 2026-03-09T19:46:00Z |
| ATTEMPT_STARTED | 3 | 2026-03-09T19:51:00Z |
| ATTEMPT_FAILED | 3 | 2026-03-09T19:51:00Z |
| FAILED_FINAL | - | 2026-03-09T19:51:00Z |

Intervalos sucessivos de 60s e 300s (`t0`, `t0+60s`, `t0+360s`), todos antes do deadline
(19:58 UTC). Janela perdida registra `MISSED_WINDOW` uma única vez e não há catch-up no
dia seguinte; claim órfão vira `ABANDONED` e nunca reexecuta.

## 3. Migração v1 → v2 (M1A-13)

| Cenário | Resultado |
|---|---|
| Banco novo (v0) | cria v2 com 11 tabelas e `sequences` inicializado |
| Banco v1 com dados | migra para v2 preservando `campaigns` e triggers |
| v2 reaberto | idempotente |
| Migração com conflito de tabela | `SCHEMA_MIGRATION_FAILED` e rollback para `user_version = 1` |
| v3 | `SCHEMA_NEWER_THAN_CODE` |

## 4. PIT, identidade e persistência (M1A-01..05, 16..21)

| Garantia | Teste |
|---|---|
| Nenhuma linha com `available_at > t` visível | `tests/test_pit_store.py` |
| Conflito na mesma disponibilidade falha por ambiguidade | `test_conflicting_versions_with_same_availability_are_ambiguous` |
| Revisão futura não mascara o valor vigente | `test_effective_as_of_keeps_value_in_force` |
| Cancelamento pré-efetivo remove; pós-efetivo não reescreve | `tests/test_pit_models.py`, `tests/test_pit_store.py` |
| `source_version_id` autoritativo com payload divergente | `test_authoritative_identity_with_divergent_payload_conflicts` |
| Backdate de `available_at` | `test_backdated_availability_is_rejected` |
| Cadeia única por dataset, sem segunda raiz/bifurcação | `tests/test_publication.py` |
| Reserva durável com lacunas e commit atômico | `test_reservation_is_durable_and_leaves_gaps` |
| Parquet sem sobrescrita e equivalência lógica | `tests/test_parquet_store.py` |
| Identidade: sem merge entre fontes; `SUCCESSOR_OF` não funde | `tests/test_instruments.py` |

## 5. Verificação de código

```
uv run pytest -q                    -> 288 passed
uv run ruff check src tests scripts -> All checks passed!
uv run ruff format --check ...      -> 69 files already formatted
uv run mypy src                     -> Success: no issues found in 36 source files
```

`config.yaml` inalterado (teste `test_frozen_config_hash_is_unchanged`). Nenhum arquivo
`.service`/`.timer` no repositório. Nenhum `os.replace` no pacote. Nenhum import de
`requests`/`httpx`/`alpaca`/`http.client`/`urllib.request` em `src/`.

## 6. Limitações registradas

- Paridade do calendário é **consistência**, não validação independente; o cross-check
  com a publicação oficial da NYSE está marcado `NOT_FETCHED` em `CALENDAR_META.json`.
- Fechamentos extraordinários e early closes têm evidência `LIBRARY_DATA`, sem URL primária.
- Nenhum dado de mercado foi baixado; os datasets usados nos testes são sintéticos.
- `M1-B` (Oracle) não foi iniciado: depende da aprovação do proprietário sobre região,
  rede, elegibilidade Always Free e custo exibido na Console.
