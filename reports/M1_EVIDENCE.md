# M1-A — evidências verificáveis e matriz de rastreabilidade (auditoria)

> **Leia primeiro o resumo:** [`M1_SUMMARY.md`](M1_SUMMARY.md) traz commit, hashes,
> schema, totais e veredito em poucas linhas. Este documento é a evidência detalhada
> e não é substituído pelo resumo.

**Escopo da auditoria:** confrontar o aceite de M1-A com a versão final aprovada do plano e
com os critérios M1A-01..M1A-26. Nenhum código, dependência, configuração, dado, commit ou
recurso externo foi modificado nesta auditoria; apenas este relatório foi atualizado.
`M1-B` não foi iniciado.

| Item | Valor |
|---|---|
| Commit auditado | `05ad81b` (M1-A), base `aef48db` (M0 aceito) |
| Python | 3.12.14 |
| `polars` | 1.44.2 (runtime, pinado) |
| `pandas-market-calendars` | 5.5.0 (dev, pinado; só geração do calendário) |
| `config.yaml` SHA-256 | `f55a798656b1d327669f4345e987f7e341c518d0b65db6a6fd0c58ba09bc743a` (inalterado) |
| Schema SQLite | `PRAGMA user_version = 2` |
| Suíte | 310 testes offline (288 da entrega + 22 da correção final) |

## 0. Correção de uma alegação anterior (árvore limpa × ZIP)

A afirmação anterior de "árvore limpa" era **imprecisa**. Saída real de `git status --short`
na raiz do repositório:

```
?? Projeto_Swing_Trade_V9.zip
```

`git check-ignore -v Projeto_Swing_Trade_V9.zip` → **não ignorado** pelo Git. Portanto:

- **Dentro de `project/`:** árvore limpa (nenhuma modificação rastreada, nenhum arquivo não
  rastreado) — `git status --short -- project` retorna vazio com o relatório anterior.
- **No repositório como um todo:** existe **um arquivo não rastreado** na raiz, fora de
  `project/`. O estado correto é "sem modificações; um arquivo não rastreado na raiz", não
  "árvore limpa".

A correção final, o aceite e este relatório foram commitados juntos; `docs/MANIFEST.md` foi
regenerado antes do commit. O ZIP permanece fora do controle de versão.

---

## 1. Matriz de rastreabilidade M1A-01..M1A-26

Status possíveis: **PASS** (teste dedicado + resultado observado), **PARCIAL** (parte do
critério comprovada; lacuna explicitada), **PENDENTE** (sem teste ou evidência suficiente —
não foi declarado PASS por inferência).

| ID | Critério final | Teste(s) específico(s) | Resultado observado | Evidência | Status |
|---|---|---|---|---|---|
| M1A-01 | Nenhum acessor devolve linha com `available_at > t` | `test_pit_models.py::test_known_as_of_never_returns_future_and_fails_on_conflict`; `test_pit_models.py::test_lookahead_guard_rejects_future_rows`; `test_pit_store.py::test_known_as_of_never_sees_the_future`; `test_pit_store.py::test_visible_versions_filter_by_availability` | `NOT_KNOWN` antes da disponibilidade; `LOOKAHEAD_VIOLATION` ao injetar linha futura; 1 versão visível em `T0`, 2 em `T1` | §3.1 | **PASS** |
| M1A-02 | Ordenação por conhecimento; `revision_id`/`version_key` opacos não ordenam | `test_pit_models.py::test_opaque_version_keys_do_not_determine_order`; `test_pit_store.py::test_opaque_revision_ids_do_not_drive_ordering`; `test_pit_models.py::test_known_as_of_ignores_effective_at` | `rev-b` disponível em `T0` e `rev-a` em `T1`: a ordem segue `available_at` (não o identificador); empate na mesma disponibilidade → `AMBIGUOUS_VERSION` | §3.1 | **PASS** |
| M1A-03 | Revisão conhecida e não efetiva não substitui o valor vigente | `test_pit_models.py::test_effective_as_of_preserves_value_in_force_for_future_revision`; `test_pit_store.py::test_effective_as_of_keeps_value_in_force`; `test_pit_models.py::test_known_not_effective_exposes_future_and_cancelled` | `vk-v1` retornado enquanto `vk-v2` não é efetivo; `vk-v2` pendente | §3.2 | **PASS** |
| M1A-04 | Identidade: reimportação idempotente, sem merge por ticker, `SUCCESSOR_OF` não funde | `test_instruments.py` (9 testes: reimport, chave forte, duas fontes, `SAME_ENTITY`, `SUCCESSOR_OF`, evidência, troca de ticker, reuso, append-only) | Mesmo ID em reimportação; dois IDs e `SYMBOL_AMBIGUOUS` entre fontes; `SUCCESSOR_OF` mantém 2 instrumentos | §3.4 | **PASS** |
| M1A-05 | Parquet sem sobrescrita concorrente; conteúdo divergente rejeitado; manifestos sem colisão | `test_parquet_store.py::test_no_overwrite_and_single_file_under_concurrency`; `...::test_concurrent_publishers_in_separate_processes`; `...::test_conflicting_content_at_same_address_is_rejected`; `test_manifest.py::test_manifest_ids_and_paths_never_collide_across_datasets` | 4 threads → 1 arquivo; 4 **processos** → 1 `CREATED` + 3 `EXISTING`, 1 arquivo, nenhum temporário; `PARTITION_CONFLICT` no endereço divergente | §4.1 | **PASS** |
| M1A-06 | Calendário operacional: feriados, early close e DST conferem com o artefato | `test_calendar.py::test_closed_sessions_from_artifact`; `...::test_early_close_ends_at_18_utc`; `...::test_dst_transition_uses_real_adjacent_sessions`; `...::test_offset_uses_official_close` | 10 feriados de 2026 fechados; 2 early closes às 18:00 UTC; DST 14:30/21:00 → 13:30/20:00 | §3.6 | **PASS** |
| M1A-07 | Domingos de transição não são sessão; sem claim/`MISSED_WINDOW` | `test_calendar.py::test_dst_transition_sundays_are_not_sessions`; `test_scheduler_plan.py::test_no_plan_without_session`; `test_scheduler_idempotency.py::test_non_session_sunday_records_nothing` | `is_session == False`; plano vazio; `schedule_transitions` vazio antes e depois de `recover_abandoned` | §3.6 | **PASS** |
| M1A-08 | Conhecimento não inventa vintage; evidência `NONE` falha fechado | `test_calendar.py::test_knowledge_never_invents_vintage`; `...::test_evidence_none_fails_closed_without_inventing_vintage`; `...::test_naive_knowledge_query_is_rejected` | `announced_at = null`; `LIBRARY_DATA` falha antes do snapshot; `NONE` falha mesmo depois do snapshot, sem inventar anúncio | §3.6 | **PASS** |
| M1A-09 | `effective_session` governa; `effective_at` derivado; fórmula §2.5 idêntica | `test_corporate_actions.py::test_split_and_dividend_formula_matches_spec`; `...::test_effective_at_is_derived_from_official_open`; `...::test_incompatible_simultaneous_actions_are_rejected`; `...::test_cancelled_actions_do_not_apply` | `r0 = ln(52.25/50)` conferido; abertura oficial derivada; 3 combinações rejeitadas | §3.5 | **PASS** |
| M1A-10 | At-most-once por `(sessão, etapa)`; tentativas ≤ limite e dentro da janela | `test_scheduler_idempotency.py::test_claim_is_unique_per_session_and_step`; `...::test_two_processes_only_one_claims`; `...::test_three_attempts_follow_successive_backoff`; `...::test_deadline_stops_attempts_inside_window` | 1 `CLAIMED` em 4 processos; 3 tentativas; 2 tentativas quando o deadline corta | §4.4 | **PASS** |
| M1A-11 | `MISSED_WINDOW` uma vez, sem catch-up, nada no dia seguinte | `test_scheduler_idempotency.py::test_missed_window_is_recorded_once_without_catch_up` | 1 registro; handler nunca chamado; dia seguinte vazio | §4.4 | **PASS** |
| M1A-12 | Reinício não duplica; `CLAIMED` órfão vira `ABANDONED` | `test_scheduler_idempotency.py::test_restart_marks_abandoned_and_never_reexecutes` | `ABANDONED`; execução seguinte `ALREADY_DONE`; handler não chamado | §4.4 | **PASS** (reinício simulado pelo estado do banco) |
| M1A-13 | Migração v1→v2 preserva dados/triggers; versões desconhecidas falham fechado | `test_schema_migration.py` (6 testes) | v1→v2 preserva campanha; rollback em conflito; v3 recusado | §4.3 | **PASS** |
| M1A-14 | Sem rede, timer, serviço, ordem ou escrita não atômica no pacote | `test_security_invariants.py::test_m1_code_does_not_open_network_or_manage_services`; `...::test_no_timer_or_service_units_are_shipped`; `...::test_real_source_has_no_security_violations`; `...::test_order_capable_modules_empty_in_m0`; `test_network_guard.py`; bloqueio de socket em `conftest.py` | Nenhum import proibido; nenhum `os.replace`; nenhuma unit `.service`/`.timer`; `ORDER_CAPABLE_MODULES == frozenset()` | §5 | **PASS** |
| M1A-15 | `config.yaml` inalterado e hashes registrados | `test_security_invariants.py::test_frozen_config_hash_is_unchanged`; `test_config_spec_consistency.py` | `f55a7986…` idêntico ao M0 | §5 | **PASS** |
| M1A-16 | Conflito na mesma disponibilidade falha por ambiguidade | `test_pit_models.py::test_known_as_of_never_returns_future_and_fails_on_conflict`; `...::test_effective_as_of_conflict_is_ambiguous_not_arbitrary`; `test_pit_store.py::test_conflicting_versions_with_same_availability_are_ambiguous` | `AMBIGUOUS_VERSION`, sem vencedor por ingestão/hash | §3.3 | **PASS** |
| M1A-17 | `available_at` monotônico por chave lógica | `test_publication.py::test_backdated_availability_is_rejected` | `AVAILABILITY_NONMONOTONIC` | §4.2 | **PASS** |
| M1A-18 | Manifesto-pai = head antes da publicação | `test_publication.py::test_stale_plan_fails_head_check_without_partial_rows` | `MANIFEST_HEAD_CONFLICT`; nenhuma linha parcial | §4.2 | **PASS** |
| M1A-19 | `EEXIST` por integridade + equivalência lógica, sem exigir `file_sha256` idêntico | `test_parquet_store.py::test_same_logical_content_is_idempotent_regardless_of_row_order`; `...::test_corrupted_file_fails_integrity_check`; `...::test_conflicting_content_at_same_address_is_rejected` | `created=False` com mesmo `content_hash`; `PARTITION_CORRUPT`; `PARTITION_CONFLICT` | §4.1 | **PASS** |
| M1A-20 | Alias fraco: sem merge entre fontes; resolução por fonte; reimportação idempotente | `test_instruments.py::test_same_ticker_across_sources_is_not_merged`; `...::test_reimport_is_idempotent_for_same_source_symbol`; `...::test_strong_key_reuses_identity_across_symbols` | Dois IDs + `SYMBOL_AMBIGUOUS` sem fonte; mesmo ID na reimportação | §3.4 | **PASS** |
| M1A-21 | Tentativas: exclusão mútua, máximo 3, backoff `t0/t0+60/t0+360` dentro da janela | `test_scheduler_idempotency.py::test_attempt_outcome_is_mutually_exclusive`; `...::test_three_attempts_follow_successive_backoff`; `...::test_deadline_stops_attempts_inside_window` | `ATTEMPT_OUTCOME_CONFLICT`; offsets 0/60/360 s; 2 tentativas com deadline curto | §4.4 | **PASS** |
| M1A-22 | Paridade rotulada não independente; limitações registradas | `test_calendar.py::test_artifact_hashes_match_manifest`; `test_cli_m1.py::test_calendar_check_reports_artifact` | `independence = NOT_INDEPENDENT`; `parity_role = CONSISTENCY_NOT_INDEPENDENT` | §3.6 e §6 | **PASS** |
| M1A-23 | `effective_as_of` filtra conhecimento → efetividade → cancelamentos antes de selecionar; cancelamento atinge a versão específica | `test_pit_cancellation.py` (9 testes: antes/depois do conhecimento, histórico, versões independentes, alvo inexistente/ambíguo/inconsistente); `test_pit_store.py::test_cancellation_directed_in_ledger_respects_history`; `test_publication.py::test_cancellation_reference_validation_fails_closed`; `...::test_valid_cancellation_is_published` | Antes do conhecimento retorna `vk-v1`; depois → `NOT_EFFECTIVE`; versão independente preservada; histórico anterior inalterado; `CANCEL_TARGET_UNKNOWN/SELF/MISMATCH` e `CANCEL_STATUS_INCONSISTENT` falham | §3.2 | **PASS** |
| M1A-24 | `source_version_id` autoritativo com payload divergente → conflito | `test_publication.py::test_authoritative_identity_with_divergent_payload_conflicts`; `test_pit_models.py::test_authoritative_version_key_ignores_payload_but_requires_source_id` | `SOURCE_VERSION_PAYLOAD_CONFLICT`; reimportação idêntica idempotente | §4.2 | **PASS** |
| M1A-25 | Cadeia única por dataset: uma raiz, um filho por pai | `test_publication.py::test_chain_starts_at_root_and_links_parents`; `...::test_second_root_and_fork_are_rejected` | Raiz única; filho encadeado; segunda raiz e bifurcação recusadas | §4.2 | **PASS** |
| M1A-26 | Publicação transacional: reserva com lacunas, commit atômico, FK, sweep, reexecução | `test_publication.py::test_prepare_rejects_empty_publication`; `...::test_multi_row_publication_shares_manifest_and_sequences`; `...::test_referential_integrity_blocks_unknown_manifest`; `...::test_ledger_failure_rolls_back_publication`; `...::test_reservation_is_durable_and_leaves_gaps`; `...::test_sweep_removes_only_unreferenced_files`; `...::test_identical_reimport_is_deduplicated` | `ingest_seqs=(1,2)` no mesmo manifesto; publicação vazia → `EMPTY_PUBLICATION` sem consumir sequência; FK bloqueia manifesto inexistente; falha no ledger reverte publicação e head; reimportação deduplicada | §4.2 | **PASS** |

## 2. Critérios renumerados ou absorvidos

| Versão anterior | Destino final | Observação |
|---|---|---|
| v1 M1A-01..15 | M1A-01..15 | mantidos sem renumeração |
| v2 M1A-16 (ambiguidade) | M1A-16 | mantido |
| v2 M1A-17 (monotonicidade) | M1A-17 | mantido |
| v2 M1A-18 (head) | M1A-18 e M1A-25 | 18 verifica o conflito em `commit`; 25 verifica raiz/filho no schema |
| v2 M1A-19 (`EEXIST`) | M1A-19 | mantido |
| v2 M1A-20 (alias fraco) | M1A-20 | mantido |
| v2 M1A-21 (tentativas) | M1A-21 | absorveu o antigo M1A-27 (backoff sucessivo 60/300) |
| v2 M1A-22 (paridade) | M1A-22 | mantido |
| v3 M1A-23 (filtros de efetividade) | M1A-23 | mantido; cancelamento direcionado implementado nesta rodada |
| v3 M1A-24 (identidade autoritativa) | M1A-24 | mantido |
| v3 M1A-25 (cadeia por dataset) | M1A-25 | mantido |
| v3 M1A-26 (publicação transacional) | M1A-26 | mantido |
| v3 M1A-27 (backoff `t0/t0+60/t0+360`) | M1A-21 | absorvido |



## 3. Demonstrações point-in-time

### 3.1 Look-ahead e consultas históricas

| Consulta | Instante | Resultado observado | Teste |
|---|---|---|---|
| `known_as_of` antes de qualquer disponibilidade | `T0 − 1 dia` | `NOT_KNOWN` | `test_pit_store.py::test_known_as_of_never_sees_the_future` |
| `known_as_of` em `T0` (só `vk-v1` disponível) | `T0` | `vk-v1` | idem |
| `known_as_of` em `T1` | `T1` | `vk-v2` | idem |
| `visible_versions` | `T0` / `T1` | 1 / 2 versões | `test_visible_versions_filter_by_availability` |
| Injeção de linha com `available_at > t` | `t` | `LOOKAHEAD_VIOLATION` | `test_lookahead_guard_rejects_future_rows` |
| Leitura da partição escolhida | — | `ins_old` em `T0`, `ins_new` após a virada | `test_version_frame_reads_the_selected_partition` |

A consulta histórica é imune a revisões posteriores porque o filtro é `available_at <= t` no
ledger, e a leitura do Parquet usa apenas o `manifest_id` da versão vencedora.

### 3.2 Revisões futuras, vigência e cancelamentos

| Cenário | Observado | Teste |
|---|---|---|
| `vk-v1` vigente; `vk-v2` conhecida com sessão efetiva em fevereiro | `effective_as_of` em janeiro retorna `vk-v1` | `test_effective_as_of_keeps_value_in_force`, `test_effective_as_of_preserves_value_in_force_for_future_revision` |
| Sessão de fevereiro | retorna `vk-v2` | idem |
| Revisão pendente | `known_not_effective_as_of` lista `vk-v2` | `test_known_not_effective_exposes_future_and_cancelled` |
| Versão marcada `CANCELLED` | `effective_as_of` → `NOT_EFFECTIVE`; a cancelada fica em `known_not_effective` | `test_cancelled_version_is_not_effective`, `test_effective_as_of_filters_cancellations_and_empty_state` |
| **Cancelamento direcionado** (`cancels_version_key = 'vk-v1'`) | campo aplicado na seleção: antes do conhecimento retorna `vk-v1`; depois → `NOT_EFFECTIVE`, com `vk-v1` listado em `known_not_effective` | `test_pit_cancellation.py`, `test_pit_store.py::test_cancellation_directed_in_ledger_respects_history` |

Comportamento corrigido e comprovado por testes permanentes (9 casos em
`tests/test_pit_cancellation.py`):

- **antes** do conhecimento do cancelamento, `effective_as_of` devolve a versão atingida
  (`vk-v1`) e `known_as_of` devolve o que era conhecido naquele instante;
- **depois**, a versão atingida sai de `effective_as_of` (`NOT_EFFECTIVE`) e aparece em
  `known_not_effective`, junto com o registro de cancelamento;
- versões **independentes** (outra chave lógica) e outras versões da mesma chave não são
  afetadas (`test_cancelling_one_version_preserves_the_other`);
- referência **inexistente**, **auto-cancelamento**, **chave lógica diferente** e versão
  `ACTIVE` declarando cancelamento falham com `CANCEL_TARGET_UNKNOWN`,
  `CANCEL_TARGET_SELF`, `CANCEL_TARGET_MISMATCH` e `CANCEL_STATUS_INCONSISTENT`, sem escolha
  arbitrária. A mesma validação existe no caminho de escrita
  (`test_publication.py::test_cancellation_reference_validation_fails_closed`).

Nenhum registro histórico é reescrito: o cancelamento é uma nova versão append-only.

### 3.3 Conflito de identidade de versão e ambiguidade

| Cenário | Observado | Teste |
|---|---|---|
| Fonte autoritativa, mesmo `source_version_id`, payload divergente | `SOURCE_VERSION_PAYLOAD_CONFLICT` | `test_authoritative_identity_with_divergent_payload_conflicts` |
| `source_version_id` autoritativo ausente | `VERSION_IDENTITY_INSUFFICIENT` | `test_authoritative_version_key_ignores_payload_but_requires_source_id` |
| Sem identidade da fonte e sem evidência temporal/snapshot | `VERSION_IDENTITY_INSUFFICIENT` | `test_opaque_version_key_requires_snapshot_or_temporal_evidence` |
| Reimportação idêntica | deduplicada (`classify_versions` vazio) | `test_identical_reimport_is_deduplicated` |
| Duas versões conflitantes com a mesma `available_at` | `AMBIGUOUS_VERSION` | `test_conflicting_versions_with_same_availability_are_ambiguous`, `test_effective_as_of_conflict_is_ambiguous_not_arbitrary` |

### 3.4 Identidade de instrumento

`instrument_id` é surrogate opaco persistido; apenas `SAME_ENTITY` com `evidence_ref` unifica
identidade. Resultados observados: reimportação na mesma fonte → mesmo ID; duas fontes com o
mesmo ticker e sem chave forte → dois IDs e `SYMBOL_AMBIGUOUS`; `SUCCESSOR_OF` mantém dois IDs;
reuso de ticker exige evidência e cria novo ID; tabelas mestras rejeitam `UPDATE`/`DELETE`.
Testes: `tests/test_instruments.py` (9).

### 3.5 Ações corporativas

`effective_session` governa aplicação; `effective_at` é derivado da abertura oficial e validado
contra a sessão. Fórmula normativa verificada com valores literais:
`C_prev_same_basis = 100/2 = 50` e `r0 = ln(52.25/50)`. Um split e um dividendo coexistem;
duas ações do mesmo tipo, split + `SYMBOL_CHANGE` e demais combinações → `CORPORATE_ACTION_CONFLICT`.
Testes: `tests/test_corporate_actions.py` (7 nomes, 9 casos com parametrização).

### 3.6 Calendário NYSE (evidências)


| Artefato | Valor |
|---|---|
| Sessões 2015-01-01..2030-12-31 | 4021 |
| Early closes | 34 |
| Fatos de conhecimento | 36 (34 early closes + 2 fechamentos extraordinários) |
| SHA-256 `nyse_schedule.csv` | `0c92b4d938cd74a689105100aead4454f62f8f7e07107f01ed60750e45564d71` |
| SHA-256 `nyse_calendar_knowledge.csv` | `bfd784be7eec70260166938100c22746f2b8b495c73c77621674fc9abd7ed218` |
| Papel da paridade | `CONSISTENCY_NOT_INDEPENDENT` (mesma biblioteca gerou o artefato) |

#### Feriados de 2026 (fechados, lidos do artefato)

`2026-01-01`, `2026-01-19`, `2026-02-16`, `2026-04-03`, `2026-05-25`, `2026-06-19`,
`2026-07-03`, `2026-09-07`, `2026-11-26`, `2026-12-25` — todos retornam
`is_session == False`.

Fechamentos extraordinários verificados no artefato: `2018-12-05` e `2025-01-09`
(`availability_evidence = LIBRARY_DATA`, `announced_at = null`; o runtime falha fechado
com `CALENDAR_VINTAGE_UNAVAILABLE` quando PIT é exigido antes do snapshot).

#### Early closes de 2026

| Sessão | Fechamento oficial (UTC) |
|---|---|
| 2026-11-27 | 18:00 |
| 2026-12-24 | 18:00 |

#### DST — sessões reais imediatamente antes e depois das transições

| Sessão | Abertura UTC | Fechamento UTC | Observação |
|---|---|---|---|
| 2026-03-06 (sex, EST) | 14:30 | 21:00 | antes da transição |
| 2026-03-09 (seg, EDT) | 13:30 | 20:00 | depois da transição |
| 2026-10-30 (sex, EDT) | 13:30 | 20:00 | antes da transição |
| 2026-11-02 (seg, EST) | 14:30 | 21:00 | depois da transição |

Domingos 2026-03-08 e 2026-11-01 não são sessões: `plan_session` retorna vazio e nenhum
claim ou `MISSED_WINDOW` é gerado.

#### Plano em dia de early close (2026-11-27)

| Etapa | Âncora UTC | Deadline UTC |
|---|---|---|
| PREOPEN_INGEST | 11:00 | 11:10 |
| VIX_SNAPSHOT | 15:00 | 18:00 (limitado ao fechamento oficial) |
| ORDERS | 17:45 | 17:58 |

## 4. Manifestos, ledger, migração e scheduler

### 4.1 Parquet write-once (M1A-05, M1A-19)

- Publicação por `os.link` (falha com `EEXIST`), `fsync` de arquivo e diretório; `os.replace`
  é proibido e o teste AST varre o pacote.
- Round-trip preserva `Date`, `Datetime(us, UTC)` e `Decimal` (`test_roundtrip_preserves_types`).
- Mesmo conteúdo lógico em ordem de linhas diferente → mesmo `content_hash`, `created=False`
  (`test_same_logical_content_is_idempotent_regardless_of_row_order`).
- Conteúdo divergente no mesmo endereço → `PARTITION_CONFLICT`; arquivo adulterado com hash
  registrado → `PARTITION_CORRUPT`.
- 4 escritores concorrentes (threads) → **1 arquivo** e apenas 1 `created=True`
  (`test_no_overwrite_and_single_file_under_concurrency`).
- 4 **processos** independentes gravando a mesma partição → **1 `CREATED` e 3 `EXISTING`**,
  um único arquivo e nenhum temporário remanescente
  (`test_concurrent_publishers_in_separate_processes`).

### 4.2 Publicação e ledger (M1A-17, M1A-18, M1A-24, M1A-25, M1A-26)

| Verificação | Observação real | Teste/Origem |
|---|---|---|
| Raiz única por dataset | segunda raiz rejeitada por `IntegrityError` (`ux_dataset_publications_root`) | `test_second_root_and_fork_are_rejected` |
| Um filho por pai | dois filhos do mesmo pai rejeitados (`ux_dataset_publications_child`) | idem |
| Cadeia linear | 1ª publicação com `parent=NULL`; 2ª com `parent=manifest_id` da 1ª | `test_chain_starts_at_root_and_links_parents` |
| Conflito de `head` | plano obsoleto → `MANIFEST_HEAD_CONFLICT`; **0 linhas** para o manifesto falho | `test_stale_plan_fails_head_check_without_partial_rows` |
| Reserva durável com lacuna | `ingest_seq` reservado e não usado permanece como lacuna; ledger e publicações em 0 | `test_reservation_is_durable_and_leaves_gaps` |
| Sequência monotônica | `available_at` retrocedido → `AVAILABILITY_NONMONOTONIC` | `test_backdated_availability_is_rejected` |
| Identidade autoritativa | mesmo `version_key` com payload diferente → `SOURCE_VERSION_PAYLOAD_CONFLICT` | `test_authoritative_identity_with_divergent_payload_conflicts` |
| Varredura de órfãos | `orphan.parquet`/`orphan.json` removidos; manifesto referenciado preservado | `test_sweep_removes_only_unreferenced_files` |
| `data_manifest_hash` | muda quando o head muda | `test_dataset_manifest_hash_tracks_head` |

Cobertura permanente adicionada nesta rodada (substitui as verificações ad-hoc da auditoria):

| Verificação | Teste permanente |
|---|---|
| Publicação com múltiplas linhas no ledger | `test_multi_row_publication_shares_manifest_and_sequences` — `ingest_seqs == (1, 2)`, duas linhas apontando para o mesmo `manifest_id`, uma publicação com `row_count = 2` |
| Integridade referencial | `test_referential_integrity_blocks_unknown_manifest` — FK rejeita `manifest_id` inexistente e o ledger permanece vazio |
| Rollback atômico | `test_ledger_failure_rolls_back_publication` — conflito na 2ª linha reverte publicação, ledger e head |
| Publicação vazia | `test_prepare_rejects_empty_publication` — `EMPTY_PUBLICATION` sem consumir `ingest_seq` |
| Reserva com lacuna | `test_reservation_is_durable_and_leaves_gaps` |
| Varredura de órfãos | `test_sweep_removes_only_unreferenced_files` |
| Reimportação idempotente | `test_identical_reimport_is_deduplicated` |

Observações mantidas como nota de comportamento (não como critério de aceite):

- Reexecutar a publicação de uma versão já existente **falha fechada**
  (`PUBLICATION_INTEGRITY_ERROR`) sem duplicar head nem ledger; a idempotência exigida é a da
  reimportação, coberta por `classify_versions` e pelo teste acima.

- **Lacuna de guarda:** `prepare_publication` aceita lista vazia de versões; nesse caso o commit
  publicaria um manifesto com `row_count > 0` e **nenhuma** linha de ledger. Não há teste nem
  guarda explícita — item PENDENTE.

### 4.3 Migração v1 → v2 (M1A-13)

| Cenário | Resultado | Teste |
|---|---|---|
| Banco novo (v0) | cria v2 com 11 tabelas e `sequences` inicializado | `test_fresh_database_is_v2_with_all_tables` |
| Banco v1 com dados | migra para v2 preservando `campaigns` e triggers | `test_v1_migrates_and_preserves_m0_data` |
| v2 reaberto | idempotente | `test_v2_is_idempotent` |
| Migração com conflito de tabela | `SCHEMA_MIGRATION_FAILED` e rollback para `user_version = 1` | `test_failed_migration_rolls_back` |
| v3 | `SCHEMA_NEWER_THAN_CODE` | `test_future_version_is_rejected` |
| v0 com tabelas (sem versão) | `SCHEMA_PARTIAL_OR_FOREIGN` | `test_unknown_intermediate_version_has_no_migration` |

### 4.4 Scheduler (M1A-10, M1A-11, M1A-12, M1A-21)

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

### 4.5 Semântica em fechamento antecipado (M1A-06, D-032)

Sessão real usada: **2026-11-27**, fechamento oficial **18:00 UTC (13:00 ET)**.

| Etapa | Âncora | Deadline | Regra aplicada |
|---|---|---|---|
| PREOPEN_INGEST | 11:00 UTC (06:00 ET) | 11:10 UTC | âncora fixa + `data_ingest_deadline_seconds = 600` |
| VIX_SNAPSHOT | 15:00 UTC (10:00 ET) | **18:00 UTC** | deadline fixo de 15:00 ET **limitado pelo fechamento oficial** (seria 20:00 UTC em dia normal) |
| SIGNAL_BAR | 17:20 UTC | 17:38 UTC | `close − 40` / `close − 22` |
| PIPELINE | 17:38 UTC | 17:45 UTC | `close − 22` / `close − 15` |
| ORDERS | **17:45 UTC** | **17:58 UTC** | `close − 15` / `close − 2` (janela de 13 min) |
| EMERGENCY_EXIT | 17:58 UTC | 18:00 UTC | `close − 2` / `close` |
| CLOSE_RECONCILE | 18:05 UTC | 18:10 UTC | `close + 5` / `close + 10` |
| POSTCLOSE_RECONCILE | 18:10 UTC | 18:15 UTC | `close + 10` / `close + 15` |
| DAILY_REPORT | **18:15 UTC** | **18:45 UTC** | elegível em `close + 15`; prazo **absoluto** `close + 45` |

Leitura correta da relação entre os três pontos do relatório:

- `close + 15` é o **início da elegibilidade** do relatório, não um prazo.
- `close + 45` é o **prazo absoluto**; a tolerância de 30 min entre eles é operacional e não
  altera nenhuma janela de negociação.
- `ORDERS` fecha em `close − 2` (17:58), ou seja, **antes** do fechamento e muito antes de o
  relatório ficar elegível; o relatório não reabre ordens nem autoriza execução retroativa.
- `VIX` é o único passo com deadline fixo em ET; ele é truncado pelo fechamento oficial, de modo
  que as tentativas (limite de 3, backoff 60/300 s) nunca ultrapassam a sessão antecipada.

Testes que sustentam esta leitura: `test_early_close_shifts_close_relative_anchors`,
`test_report_window_is_close_plus_15_to_close_plus_45`,
`test_plan_has_all_steps_in_normative_order`, `test_ingest_deadline_uses_configured_seconds`.
Nenhuma regra normativa foi alterada; todos os horários derivam do fechamento oficial da sessão.

## 5. Verificação de código

```
uv run pytest -q                    -> 310 passed
uv run ruff check src tests scripts -> All checks passed!
uv run ruff format --check ...      -> 71 files already formatted
uv run mypy src                     -> Success: no issues found in 36 source files
```

`config.yaml` inalterado (teste `test_frozen_config_hash_is_unchanged`). Nenhum arquivo
`.service`/`.timer` no repositório. Nenhum `os.replace` no pacote. Nenhum import de
`requests`/`httpx`/`alpaca`/`http.client`/`urllib.request` em `src/`.

## 6. Correção aplicada e pendências encerradas

### 6.1 Correção funcional (D-035 / M1A-23)

`effective_as_of` passou a aplicar `cancels_version_key` sobre a versão especificamente
atingida. A validação é dupla — no seletor (`swingtrade.data.pit`) e no caminho de escrita
(`swingtrade.storage.publication`) — e falha fechado com códigos explícitos.

| Arquivo | Mudança |
|---|---|
| `src/swingtrade/data/pit.py` | `PitVersion.cancels_version_key`; `validate_cancellations`; `select_effective` exclui apenas as chaves atingidas por cancelamento conhecido; `select_known_not_effective` inclui as atingidas |
| `src/swingtrade/storage/pit_store.py` | `StoredVersion.cancels_version_key` lido do ledger e propagado para `PitVersion` |
| `src/swingtrade/storage/publication.py` | `validate_cancellation_targets` em `classify_versions` e `commit_publication`; `prepare_publication([])` → `EMPTY_PUBLICATION` |
| `tests/test_pit_cancellation.py` (novo) | 9 testes de cancelamento antes/depois do conhecimento, histórico, independência e falhas explícitas |
| `tests/test_pit_store.py` | cancelamento no ledger com consulta histórica e versão independente; ordenação com `revision_id` opaco |
| `tests/test_publication.py` | validação de referência no caminho de escrita; multi-linha; FK; rollback; publicação vazia |
| `tests/test_parquet_store.py` | publicação concorrente com **processos** |
| `tests/test_scheduler_idempotency.py` | domingos sem sessão não registram nada |
| `tests/test_calendar.py` | evidência `NONE` falha fechado |

Nenhuma fórmula, threshold, universo, hipótese, decisão aprovada ou `config.yaml` foi alterado;
`M1-B`, `M2a`, Alpaca, credenciais, rede e timers permanecem intocados.

### 6.2 Pendências encerradas

| # | Critério | Resolução | Status |
|---|---|---|---|
| 1 | M1A-02 | `test_opaque_version_keys_do_not_determine_order` + `test_opaque_revision_ids_do_not_drive_ordering` | **PASS** |
| 2 | M1A-05 | `test_concurrent_publishers_in_separate_processes` (4 processos) | **PASS** |
| 3 | M1A-07 | `test_non_session_sunday_records_nothing` (2 domingos) | **PASS** |
| 4 | M1A-08 | `test_evidence_none_fails_closed_without_inventing_vintage` | **PASS** |
| 5 | M1A-23 | `cancels_version_key` aplicado; 9 testes + testes de escrita | **PASS** |
| 6 | M1A-26 | multi-linha, FK, rollback e `EMPTY_PUBLICATION` | **PASS** |

**Observação sobre o ZIP:** `Projeto_Swing_Trade_V9.zip` na raiz **não é ignorado** pelo Git e
permanece não rastreado; não foi incluído em nenhum commit e não é usado por teste.

## 7. Limitações e veredito

Limitações já declaradas e mantidas:

- **Sem conferência independente da NYSE.** A paridade é `CONSISTENCY_NOT_INDEPENDENT`; o
  cross-check com a publicação oficial está `NOT_FETCHED` em `CALENDAR_META.json`. Isso não foi
  alterado nem “resolvido” nesta correção.
- Fechamentos extraordinários e early closes têm evidência `LIBRARY_DATA`, sem URL primária.
- Nenhum dado de mercado foi baixado; os datasets dos testes são sintéticos.
- `M1-B` não foi iniciado; nenhum recurso, credencial ou custo.

Veredito da correção:

- **26 de 26 critérios: PASS**, cada um com teste permanente e resultado observado na matriz (§1).
- As seis pendências da auditoria estão encerradas (§6.2) e o cancelamento direcionado agora é
  aplicado com semântica temporal preservada.
- **Aceite:** o proprietário aprovou o projeto e encerrou as pendências de M1-A em 24/10/2026
  (registro em `docs/decisions.md`, D-038). `M1-B` continua `NOT_STARTED` e `B-011` permanece
  `BLOCKING` para deploy.
