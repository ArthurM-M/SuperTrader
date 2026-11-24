# M1 — resumo de aceite (ler antes do relatório completo)

Resumo curto para obter **PASS/FAIL/BLOCKED** sem carregar o relatório inteiro.
Evidência detalhada, matriz de rastreabilidade e limitações continuam em
[`M1_EVIDENCE.md`](M1_EVIDENCE.md); este arquivo não a substitui.

| Item | Valor |
|---|---|
| Veredito M1-A | **PASS** (24/10/2026, D-038) |
| Veredito M1-B | **BLOCKED / NOT_STARTED** (B-011: capacidade OCI Always Free não confirmada) |
| Commit auditado | `05ad81b` (M1-A), base `aef48db` (M0) |
| `config.yaml` SHA-256 | `f55a798656b1d327669f4345e987f7e341c518d0b65db6a6fd0c58ba09bc743a` |
| Schema SQLite | `PRAGMA user_version = 2` |
| Testes | 310 offline na entrega do M1; **345** após a simplificação documental/tooling de 24/11/2026 |
| Credenciais | ausentes (nenhuma chave, nenhum recurso externo) |
| Rede/ordens/timers | não executados; nenhum `.service`/`.timer` no repositório |

## Status por critério

| Milestone | Critérios | Status | Evidência |
|---|---|---|---|
| M0 | M0-01..M0-13 | PASS | `M1_EVIDENCE.md` |
| M0 | M0-14 (N do DSR) | DEFERRED → M4 | `docs/decisions.md` (D-026/B-016) |
| M1-A | M1A-01..M1A-26 | PASS (26/26) | `M1_EVIDENCE.md` §1 |
| M1-B | preflight Oracle | BLOCKED | `docs/ORACLE_FREE_RUNBOOK.md` §8 |

## Lacunas mantidas

- Sem conferência independente da NYSE (`CONSISTENCY_NOT_INDEPENDENT`, cross-check `NOT_FETCHED`).
- Fechamentos extraordinários com evidência `LIBRARY_DATA`, sem URL primária.
- Nenhum dado de mercado real; datasets dos testes são sintéticos.
- `M1-B` não iniciado: nenhum recurso, credencial ou custo.

## Comandos executados (reproduzíveis)

```bash
uv run pytest -q                    # 310 passed na entrega M1
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run mypy src
```

## Arquivos alterados na entrega

Ver `M1_EVIDENCE.md` §6.1 (correção funcional) e `docs/CHANGELOG.md`.

## Decisões pendentes e itens não executados

- D-017 (participation cap), D-021 (poder do placebo OU), D-026 (N do DSR).
- Não executados: M1-B, M2a/M2b, qualquer chamada de rede, qualquer ordem.
- Consulta atual do estado: `swingtrade status` / `swingtrade doctor`.
