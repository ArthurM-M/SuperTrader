# Evidência M2c — auditoria e guardrails de quota

**Estado:** `NOT_STARTED` — implementação offline concluída e limites FRED gravados no ledger canônico do host; aceite humano externo pendente.
**Data:** 2026-11-30.

## Implementado na Fase A (offline)

- Schema SQLite canônico v3 com tabelas append-only `provider_usage` (uso observado) e `provider_limits` (limites confirmados por provedor/endpoint).
- Migração atômica v2 -> v3 criando ambas as tabelas, índices, sequências e triggers `*_no_update`/`*_no_delete`.
- Ledger persistente de uso por provedor, endpoint e mês, com hash SHA-256 por linha.
- Preflight offline que lê os limites confirmados da última linha de `provider_limits` (nunca do config congelado): sem linha verificada bloqueia com `PROVIDER_LIMITS_UNVERIFIED`; margem máxima de 10%, bloqueando acima de 90% do limite confirmado.
- Convenção `LIMIT_NOT_SPECIFIED = 0` para dimensão sem teto documentado (CHECK `>= 0`, `note` obrigatória); o preflight ignora essa dimensão e mantém o bloqueio acima de 90% das dimensões com teto positivo.
- Comandos `quota-verify` (grava os limites numéricos confirmados no ledger), `quota-preflight` (lê o ledger e decide) e `quota-usage` (lista uso e limites).
- Família de erros `provider`; `PROVIDER_USAGE_INVALID`, `PROVIDER_LIMITS_INVALID` e `PROVIDER_LIMIT_EXCEEDED` classificados como técnicos, não como bloqueio humano.
- Nenhum adaptador concreto, backfill, fallback pago ou ativação de campanha.

## Verificação executada (saídas reais, 2026-11-30)

- `uv run pytest -q` -> `411 passed in 4.49s`.
- `uv run ruff check .` -> `All checks passed!`.
- `uv run ruff format --check .` -> `109 files already formatted` (após `ruff format .` corrigir 4 arquivos, incluindo `tests/test_schema_migration.py`, que falhava na checagem de formatação).
- `uv run mypy src/swingtrade` -> `Success: no issues found in 47 source files`.
- `uv run swingtrade verify-milestone` -> `{"last_completed": "M2b", "milestones": 14, "next": "M2c", "status": "OK"}`.
- Fluxo CLI do sentinela em DB temporário fora do repositório (offline, sem rede, sem segredo): `init-db` -> `user_version: 3`; `quota-verify` FRED com `monthly=0`, `hour=7200`, `day=0`, `bandwidth=0` e `note` -> `limits_seq: 1`, `record_hash 2b5bac38…e5573103`; `quota-preflight` -> `allowed: true`, `constrained_dimensions: ["requests_hour"]`, `limits_not_specified: ["bandwidth_bytes_per_month", "monthly_symbols", "requests_day"]`, `used_fraction: 0.001389`, `margin_fraction: 0.998611`.
- `git diff --check` -> sem saída (nenhum erro de whitespace).

Fluxo coberto por teste: sem linha em `provider_limits`, `quota-preflight` retorna exit 2 com
`PROVIDER_LIMITS_UNVERIFIED`; após `quota-verify` gravar os limites numéricos, o mesmo
`quota-preflight` autoriza offline e reporta `plan`, `limits_verified_at` e
`limits_verified_url`; banco ausente retorna `DB_NOT_FOUND`.

## Estado externo não comprovado

O proprietário registrou a chave do FRED no arquivo protegido do host e autorizou
seu uso interno `EXPLORATORY` (D-045): plano gratuito pessoal, Termos de Uso do FRED
(sem redistribuição), 120 req/min na API v1 e 2 req/s na v2, sem teto diário, mensal
ou de banda documentado. O ambiente do agente não tem acesso ao host nem à chave, e
a API não foi testada: vintage/`available_at`, cobertura e fórmula da taxa seguem
`UNVERIFIED`. Também não existem evidências confirmadas de plano, cotas, licença ou
cobertura para Alpaca, Tiingo ou constituintes PIT. Os rótulos externos permanecem
`UNVERIFIED`; IEX não é SIP por inferência e o volume Tiingo não é formal por
inferência.

O ledger representa dimensão sem teto documentado com `LIMIT_NOT_SPECIFIED = 0`
(CHECK `>= 0`, `note` obrigatória) e o preflight ignora essas dimensões, mantendo o
bloqueio acima de 90% das dimensões com teto positivo.

## Auditoria documental pública — 2026-11-30

- Alpaca: a documentação pública atual confirma Basic gratuito, IEX em tempo real,
  30 símbolos por WebSocket, histórico desde 2016, histórico limitado aos últimos
  15 minutos e 200 chamadas/minuto. Conta efetiva, licença e limites do plano ainda
  dependem da inspeção do proprietário no host.
- FRED: `VIXCLS`, `DTB3` e `DGS3MO` estão identificados com unidade, fonte,
  frequência e documentação pública. FRED exige chave registrada para API;
  nenhuma credencial foi usada.
- ALFRED: `DTB3` e `VIXCLS` apresentam histórico de revisões. A fórmula de
  conversão DTB3, feriados, staleness e vintages continuam por validar.
- Tiingo: páginas oficiais EOD/pricing foram encontradas, mas não permitiram
  extrair com segurança nesta consulta termos, campos, volume Composite, licença
  ou cotas atuais. Os limites candidatos de D-020 permanecem não confirmados.
- Finnhub: Earnings Calendar foi identificado, mas plano, cota, licença e snapshots
  PIT continuam não confirmados.
- Constituintes/GICS: nenhum artefato PIT versionado, licenciado e com hash foi
  confirmado nesta fase.

Nenhuma dessas confirmações substitui evidência da conta, licença, cobertura,
timing, amostra ou aprovação humana.

## Registro FRED no ledger canônico (host, 2026-11-30)

O proprietário executou no host, offline e sem rede, o comando abaixo sobre o
`data/trade.db` já em v3:

```sh
uv run swingtrade quota-verify \
  --db data/trade.db --provider fred --endpoint series_observations --plan free \
  --monthly-symbol-limit 0 --requests-hour-limit 7200 \
  --requests-day-limit 0 --bandwidth-bytes-per-month-limit 0 \
  --verified-at 2026-11-30 --verified-url https://fredaccount.stlouisfed.org/ \
  --note "FRED sem teto mensal/diario/banda; 120 req/min v1 -> 7200 req/h"
```

`data/trade.db` é o caminho canônico declarado em `config.yaml` (`data.sqlite_db`),
resolvido contra `app.project_root` (`"."`), então o comando roda a partir da raiz do
projeto. O `quota-verify` exige que o arquivo já exista (`DB_NOT_FOUND`) e aplica a
migração v2→v3 automaticamente; se ainda não houver banco, rode antes
`uv run swingtrade init-db` (sem `--db`, ele usa o mesmo caminho da configuração).

Saídas reais do host:

- `quota-verify` -> `{"endpoint": "series_observations", "limits_seq": 1, "plan": "free", "provider_id": "fred", "record_hash": "2b5bac38f29182bd76c420847435fbe0964f145ffba0ea6013f363a8e5573103", "status": "OK"}`. `limits_seq = 1` confirma que `provider_limits` estava vazia antes da gravação; o hash é idêntico ao do teste offline acima, confirmando que o payload SHA-256 é determinístico e independente do ambiente.
- `quota-preflight` (2026-11, 3 símbolos, 1 req/h, 1 req/dia, 4096 B) -> `allowed: true`, `constrained_dimensions: ["requests_hour"]`, `limits_not_specified: ["bandwidth_bytes_per_month", "monthly_symbols", "requests_day"]`, `used_fraction: 0.000139`, `margin_fraction: 0.999861`.

O que a execução prova e o que não prova:

- Prova: os limites FRED estão persistidos no ledger canônico e o preflight decide a partir do ledger (não do config), tratando `LIMIT_NOT_SPECIFIED = 0` como "sem teto" em três dimensões e mantendo `requests_hour` como a única dimensão restritiva.
- Não prova: vintage/`available_at`, cobertura por série, fórmula da taxa DTB3/DGS3MO, licença `FORMAL` ou qualidade dos dados. Nada disso altera B-001, B-002, B-003, B-004 ou B-013.
- `B-014` (quota ledger/preflight) permanece **aberto**: apenas o FRED tem limites registrados; Alpaca, Tiingo, Finnhub e o backfill em lote continuam sem limites confirmados.

## Próximo checkpoint humano

O proprietário precisa aprovar fornecedores por dataset, termos/licença, limites
revalidados e persistência dos dados antes da Fase B. Nenhum milestone avança enquanto
B-001, B-002, B-003, B-004, B-013 ou B-014 seguirem abertos.

A coleta live (`VIXCLS`/`DTB3`) exige adaptador read-only e uma amostra autorizada no
host; nenhuma chamada de rede foi feita neste ambiente.
