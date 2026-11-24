# INVARIANTS — quem decide, o que é congelado e o que bloqueia

Documento curto de classificação em dois eixos: **(a)** classe do valor e
**(b)** quem decide ([D-039](decisions.md)). **Não define** valores: números vivem em
`config.yaml`; matemática em `docs/SPEC.md`; métricas e gates em
`docs/VALIDATION_SPEC.md`; decisões e bloqueios em `docs/decisions.md`.

A lista legível por máquina fica em `project_state.yaml` (`invariants` e
`delegation`) e é exposta por `swingtrade status` / `swingtrade doctor`.

## 1. Parâmetros congelados

Valor aprovado e congelado. Alterar **exige** nova hipótese registrada, novo
trial e aprovação humana; nunca ajuste para melhorar resultado.

Exemplos (caminho no `config.yaml`): `signal.entry_s`, `signal.entry_s_floor`,
`signal.exit_s`, `signal.stop_delta_s`, `signal.window_short`,
`signal.half_life_min|max`, `signal.adf_pvalue_max`, `signal.r2_min`,
`filters.min_dollar_volume_20d`, `risk.max_weight_per_asset`,
`risk.vol_target_annual`, custos `backtest.cost_*_bps_per_side`,
`backtest.bootstrap_seed|block_lens`, `backtest.periods.lockbox_*`,
`validation.ou_placebo.seed|max_false_acceptances_per_scenario`,
`gates.g1.min_dsr`, `benchmark.risk_free.bill_days`.

A lista completa está em `project_state.yaml` → `invariants.frozen_parameters`.

## 2. Parâmetros configuráveis

Ajustáveis dentro do schema, sem novo trial, quando não alteram a hipótese
científica: caminhos (`app.*_file`, `data.parquet_dir`, `data.sqlite_db`),
nível de log, rótulo de campanha, retenção/margem operacional
(`backup.retention_days`, `backup.max_storage_gb`) e limites de candidatos
operacionais. Continuam validados por Pydantic e pelo perfil de segurança.

## 3. Guardrails permanentes

Nunca válidos, independentemente de milestone ou aprovação: modo `live`
rejeitado; host paper fixo (`paper-api.alpaca.markets`, `paper=True`); orçamento
recorrente zero e sem fallback pago; `campaign_enabled`/`strategy_orders_enabled`
desligados por padrão; IEX ≠ SIP; backup sem segredos; `BAR_PROXY` nunca aprova
`PASS` pleno; G3 inativo; G2 nunca promove capital real; `no_catch_up_orders`;
lockbox exige freeze; credenciais só no host.

Implementação: `config/models.py`, `config/policy.py`, `config/secrets.py`,
`core/execution.py`, `data/periods.py`. Testes: `tests/test_config_*.py`,
`tests/test_period_guard.py`, `tests/test_security_invariants.py`.

## 4. Decisões aprovadas

`docs/decisions.md`, itens com `APPROVED`. Só mudam por nova decisão aprovada
pelo proprietário; o agente não decide sozinho.

## 5. Bloqueios temporários

`docs/decisions.md` (`B-0xx`) e `project_state.yaml` → `blockers`. Resolvidos por
evidência (licença, quota, cobertura, capacidade, backup), não por configuração.

## 6. Hipóteses e trials

Toda hipótese/parâmetro/feature/custo/fill novo gera registro em
`experiments` antes de qualquer leitura de OOS/lockbox. `D-017` (participation
cap) e `D-021` (placebo OU) são hipóteses pré-registradas, não valores livres.

## 7. Valores derivados

Calculados a partir dos congelados, nunca digitados de novo:
`window_long = window_long_mult * window_short`;
`s_stop = entry_s - stop_delta_s`; `y = 365*d/(360-91*d)`;
`r_f = (1+y_obs)^(Δ/365)-1`. Fórmulas normativas em `docs/SPEC.md` e
`docs/VALIDATION_SPEC.md`; não são duplicadas em código configurável.

## 8. Constantes de implementação

Detalhes técnicos sem efeito científico: `SCHEMA_VERSION`, nomes de tabelas,
limites de tentativa do scheduler (`t0/t0+60/t0+360`, D-036), formatos de hash,
`busy_timeout` do SQLite, marcadores de teste.

## Delegação de decisões (D-039)

Dentro de um milestone autorizado, o agente decide **como** implementar: estrutura de
módulos, nomes, testes, ferramentas locais, refatorações que não alteram comportamento
e simplificação de documentação/estado/CLI/automação. Não precisa de aprovação para
detalhes técnicos equivalentes; deve explicar decisões relevantes, registrar os
arquivos alterados e manter os testes passando. **Para** ao encontrar conflito
documental e mostra o impacto antes de mudar uma decisão existente.

| Categoria | Quem decide | Exemplos |
|---|---|---|
| Implementação delegada | agente, dentro do milestone | módulos, nomes, testes, refactor sem mudança de comportamento |
| Aprovação humana | proprietário, caso a caso | contas, hardware/hospedagem, credenciais, provedor de dados, ordem paper, campanha, capital real |
| Nova decisão registrada | proprietário, via `docs/decisions.md` | arquitetura, provedores, hospedagem, política de risco |
| Nova hipótese registrada | proprietário, com trial pré-registrado | matemática, parâmetros, dados, benchmark, gates |

Lista reservada completa: [`decisions.md`](decisions.md) (D-039). Em dúvida sobre a
classe de um valor, consulte `project_state.yaml`; se ele não aparecer em
`frozen_parameters` nem em `guardrails`, trate como decisão/hypótese e pergunte antes
de alterar. Nunca reclassifique um congelado como configurável para obter um resultado.

