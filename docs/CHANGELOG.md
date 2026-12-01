# Changelog documental

Histórico de versões e aceites. Evidências técnicas: [`../reports/M1_EVIDENCE.md`](../reports/M1_EVIDENCE.md) (resumo em [`../reports/M1_SUMMARY.md`](../reports/M1_SUMMARY.md)). Decisões: [`decisions.md`](decisions.md).

## M2c — Fase A implementada; Fase B bloqueada (30/11/2026)

- Implementados SQLite v3, ledger append-only de uso por provedor/mês e de limites
  confirmados (`provider_usage`/`provider_limits`), preflight offline que lê os
  limites verificados do ledger (nunca do config congelado) com margem de 10%,
  códigos `provider`, comandos `quota-verify`/`quota-preflight`/`quota-usage` e
  testes M2c.
- Auditoria pública registrada para Alpaca, Tiingo, FRED/ALFRED e Finnhub.
  Alpaca Basic confirma IEX e limites públicos, mas não SIP nem cobertura formal.
  Tiingo, constituentes/GICS PIT e quotes/trades continuam não confirmados.
- Nenhum adaptador real, backfill, fallback pago, campanha ou ordem de estratégia
  foi habilitado. M2c continua `NOT_STARTED`, aguardando aprovação e evidência humana.
- FRED/ALFRED autorizado pelo proprietário para uso interno `EXPLORATORY` (D-045):
  plano gratuito pessoal, Termos de Uso do FRED (sem redistribuição), 120 req/min (v1)
  e 2 req/s (v2), sem teto diário/mensal/banda documentado. Limites registrados no
  ledger como `requests_hour_limit=7200` e dimensões sem teto como
  `LIMIT_NOT_SPECIFIED = 0` (exige `note`); o preflight ignora dimensão sem teto e
  mantém o bloqueio acima de 90% das dimensões com teto positivo. A chave fica só no
  host; o agente não testou a API.
- Verificação: 411 testes passaram; `ruff check`, `ruff format --check`, `mypy` e
  `verify-milestone` passaram.
- No host (2026-11-30): `quota-verify` gravou o FRED em `data/trade.db`
  (`limits_seq: 1`, `record_hash 2b5bac38…e5573103`, idêntico ao teste offline) e o
  `quota-preflight` autorizou com `used_fraction 0.000139` e `margin_fraction
  0.999861`, tendo `requests_hour` como única dimensão com teto e três dimensões em
  `limits_not_specified`. `B-014` segue aberto: Alpaca, Tiingo, Finnhub e backfill em
  lote continuam sem limites confirmados no ledger.

## M2b — aceito: uma ordem Paper controlada e cancelamento (30/11/2026)

- M2b `PASS` (D-044). Ordem AAPL buy 0,3 `limit/day` a US$354 aceita (`pending_new`) e cancelada; dashboard confirmou `filled quantity=0.00`. Ledger registrou criação, preflight IEX, submissão, cancelamento solicitado e estado terminal `CANCELED`.
- Quote IEX tinha bid US$356,18, ask US$356,23 e idade 0,163910 s; limite abaixo do ask. Notional máximo US$106,20. IEX é feed parcial e snapshot, não NBBO nem garantia de execução.
- No host: `uv run pytest -m m2b` → 85 passed; plano e execução do `paper-order-test` retornaram `PLAN_ONLY` e `OK`. Nenhuma ordem adicional, campanha ou estratégia habilitada. B-005 resolvido para a compatibilidade observada.
- Evidência operacional e limitações em [`../reports/M2b_EVIDENCE.md`](../reports/M2b_EVIDENCE.md). Próximo milestone: M2c; bloqueios e aprovações remanescentes permanecem.

## M2a — aceito: Alpaca Paper read-only (29/11/2026)

- M2a `PASS` (D-043). Cliente `swingtrade.broker` estritamente read-only: `TradingClient(..., paper=True)` com endpoint fixo `https://paper-api.alpaca.markets`, defesa de base URL e comando `swingtrade paper-account` (falha antes da rede sem credenciais). Relatório sanitizado (sem `id`/`account_number`/segredos). Dependência `alpaca-py==0.45.0`.
- Smoke test real no host: conta paper `ACTIVE`, feed `IEX` (≠ SIP, D-015), relógio fresco (~0,4 s), 0 posições e 0 ordens abertas, `order_mutation=false`.
- Capital de referência `risk.initial_cash_usd` alterado de 900.0 para 100000.0 para alinhar ao saldo paper (D-042); `B-012` `RESOLVED`. `config.yaml` SHA-256 `a0fb1b2a…`.
- Suíte: 367 passed; `ruff`/`ruff format --check`/`mypy` limpos. Evidência em [`../reports/M2a_EVIDENCE.md`](../reports/M2a_EVIDENCE.md). Estado: `last_completed: M2a`, `next: M2b` (`B-005`). Nenhuma ordem/campanha/timer habilitado.

## M1-B — aceito: qualificação do host Debian Trixie (29/11/2026)

- M1-B `PASS` (D-041). Host doméstico real qualificado: Debian 13 (trixie); Python 3.12 isolado via `uv` sem substituir o Python do sistema; NTP e saída HTTPS; usuário de serviço sem privilégio; persistência após reboot real; nenhum serviço/timer, credencial ou porta pública; administração só LAN (teste externo negativo para 22/9090). UPnP ligado e `ufw` inativo ficam como hardening de M6.
- Destino de backup externo identificado: computador separado do host, já disponível, sem gasto recorrente, com smoke test de cópia/hash sem dados sensíveis. Backup operacional/restore/RPO/RTO permanecem em M6.
- Verificação no host: `doctor`, `calendar-check`, `status`, `next-milestone`, `verify-milestone` OK; `pytest -m "safety or meta or config"` → 242 passed; suíte completa → 346 passed. `config.yaml` inalterado (`5430f460…`).
- Estado: `last_completed: M1-B`, `next: M2a`; `B-017` `RESOLVED`. Evidência em [`../reports/M1_B_EVIDENCE.md`](../reports/M1_B_EVIDENCE.md). Nenhum timer/serviço/campanha habilitado; nenhuma credencial.

## Simplificação operacional e consultabilidade — 24/11/2026

Sem alteração de matemática, thresholds, gates, `config.yaml` ou comportamento aprovado.

- **Estado único:** `project_state.yaml` + `swingtrade status|doctor|next-milestone|verify-milestone|verification-plan|error-codes` (JSON determinístico, offline, `--format human` opcional). `verify-milestone` falha com código estável quando o estado está incompleto, ambíguo ou aponta para arquivo/decisão/bloqueio inexistente.
- **Contexto para agentes:** `AGENT_MAP.md` (diretórios, módulos, limites, o que não alterar) e `docs/INVARIANTS.md` (congelado × configurável × guardrail × decisão × bloqueio × hipótese × derivado × constante).
- **Catálogo de erros:** `src/swingtrade/error_catalog.py` (famílias, ação, tipo, rerun, decisão) + `docs/ERROR_CODES.md`; teste falha se um `raise` usar código fora do catálogo.
- **Testes por responsabilidade:** markers `config|security|pit|calendar|scheduler|storage|m0..m7|safety|meta`, aplicados por tabela única em `swingtrade.status`; `pytest -m "safety or meta"` é o mínimo obrigatório.
- **Menos duplicação:** `test_config_spec_consistency.py` deixou de repetir literais numéricos (o SHA-256 congelado de `config.yaml` já os garante); validadores booleanos de guardrail centralizados em `_require_flag`; YAML estrito compartilhado (`strict_yaml.py`) entre configuração e estado.
- **Schema por mutabilidade:** comentários de classe em `schema.sql` (contador, entidades, append-only, correções versionadas, artefatos); nenhuma tabela nova.
- **GUI/relatórios:** `GUI_SPEC.md` marcada como futura (sem código antes de I1); `reports/M1_SUMMARY.md` é a leitura curta do aceite M1.
- **Delegação de decisões:** D-039 `APPROVED` define a implementação técnica delegada ao agente (módulos, nomes, testes, refactor sem mudança de comportamento, simplificação de docs/estado/CLI) e as decisões reservadas ao proprietário; D-001..D-038 permanecem inalteradas.
- **Verificação:** 345 testes offline; `ruff`, `ruff format --check` e `mypy` limpos; `config.yaml` inalterado.

## Hospedagem doméstica Debian Trixie — 24/11/2026

- D-040 substitui o plano Oracle Always Free pelo computador doméstico Debian Trixie. Custos incrementais domésticos de energia/internet são considerados desprezíveis pelo proprietário e não quantificados; `cloud_spend_usd` continua zero como gasto de nuvem, não como declaração de custo físico total.
- M1-B agora qualifica o host real e permanece não iniciado até coleta de evidências; B-011 foi superseded por B-017. Nenhum host, credencial, serviço ou timer foi testado/configurado nesta mudança documental.
- M6 requer backup fora do host, em destino já disponível sem gasto recorrente aprovado, restore isolado e reconciliação. A indisponibilidade doméstica resulta em `MISSED_WINDOW`, sem catch-up.
- Relatórios de M1 anteriores permanecem intactos como evidência histórica do plano OCI; o caminho `ORACLE_FREE_RUNBOOK.md` foi mantido para preservar links, mas seu conteúdo normativo atual é o runbook Debian.

## M1-A — implementado e aceito (24/10/2026)

- M1-A aprovado; `M1A-01..M1A-26` `PASS` com testes permanentes (matriz em `reports/M1_EVIDENCE.md`).
- Correção funcional: `effective_as_of` aplica `cancels_version_key` à versão atingida, preservando histórico, versões independentes e falhando explícito em referência inválida (`CANCEL_TARGET_*`, D-038).
- Entregas: PIT (`available_at`/`known_as_of`/`effective_as_of`, cancelamentos, guarda de look-ahead); registry de identidade em SQLite; ações corporativas; Parquet write-once com manifestos; publicação transacional; calendário NYSE congelado; scheduler idempotente (`MISSED_WINDOW`, `ABANDONED`, sem catch-up); schema v1→v2; CLI read-only (`calendar-check`, `schedule-plan`, `datasets-verify`).
- Evidência: 310 testes offline; `ruff`, formatação e `mypy` limpos; `config.yaml` inalterado.
- Naquele aceite, `M1-B` permanecia `NOT_STARTED` (`B-011` `BLOCKING`); nenhum recurso, credencial ou custo. D-040 depois substituiu o bloqueio OCI.

## M0 — implementado e aceito (24/10/2026)

- `M0-01..M0-13` `PASS`; M0-14 `DEFERRED` (N do DSR no M4); D-025 `APPROVED`; D-026/B-016 `BLOCKING` para M4, sem bloquear o M0.
- Entregas: pacote `swingtrade` (Pydantic estrito), bloqueio estrutural de `live`, host paper fixo, orçamento zero, varredura de segredos, hashes; SQLite `user_version` v1 com `campaigns`/`events`/`experiments` append-only; classificação de trials; trava de períodos/lockbox; CSV determinístico; lock de instância; logging JSON redigido; invariantes AST de segurança; CLI mínima read-only.
- Evidência: 172 testes offline; `ruff`/`mypy` limpos; `config.yaml` inalterado. Fechamento documental, sem alterar código/config.

## V9 — 24/10/2026

Não altera a hipótese central (reversão à média), as features, os benchmarks nem os limiares científicos; converte riscos documentais em regras implementáveis e testes de aceite. Mantém orçamento US$ 0, Oracle Always Free, Alpaca Paper e ausência total de caminho live.

- **Quotas (D-020/D-024):** `data.quota_guard` com preflight, limites verificados, margem de 10%, ledger persistente (símbolos únicos/mês, requisições/hora/dia, bytes, erros, data da verificação), cache incremental e `PROVIDER_QUOTA_BLOCKED`. Backfill bloqueado com limites `UNVERIFIED`; proibido rotacionar contas/chaves, reduzir universo ou usar IEX como SIP.
- **Oracle/recovery (D-019):** backup externo privado Always Free com hashes/manifesto, restore isolado testado e reconciliação Alpaca antes de reativar timers; RPO/RTO medidos, sem promessa fixa. Falha de backup/restore bloqueia ordens.
- **Placebo OU (D-021):** taxa de falsas aceitações pela última janela válida de cada trajetória; cenários nulos gaussiano e t(5) padronizado, 1.000 trajetórias de 252 sessões, seed 21021; limite superior unilateral Clopper–Pearson 95% ≤5% (≤38/1.000); controles positivos de meia-vida 3/7/15. `registered=false` e `official_gate_enabled=false` até aprovação humana do poder.
- **Gap stress (D-023):** choques de -10%/-20%/-30% por posição, setor e carteira, impacto no NAV antes/depois de custos; preserva `max_weight_per_asset=0.25`; stop end-of-day não limita perda noturna.
- **Ordens fracionárias:** M2b testa `fractional + limit/day` com cancelamento/reconciliação, sem presumir aceitação e sem fallback silencioso para `market`.
- **Gates separados:** `DATA_READINESS`, `SCIENTIFIC_GATE` e `PAPER_OPERATIONAL_GATE` independentes; `PASS_EXPLORATORY` é resultado do motor, não meta configurável.
- **`VIBECODING_GUIDE.md`** reescrito para iniciantes: preparação de pasta/Git, glossário, prompts de planejar/implementar/auditar, checklists e instruções de quando/como inserir chaves no servidor (nunca no Cline).
- **Arquivos atualizados:** SPEC, VALIDATION_SPEC, `config.yaml`, IMPLEMENTATION_PLAN, VIBECODING_GUIDE, decisions, DATA_SOURCE_AUDIT, ORACLE_FREE_RUNBOOK, GUI_SPEC, AGENTS, README, CHANGELOG, MANIFEST.
- **Verificações:** YAML parseável com campos novos; campanha/ordens `false`; `live_enabled=false` e host paper fixo; gap stress não altera sizing; placebo OU não roda oficialmente sem aprovação; links e manifesto conferidos.
- **Limitações mantidas:** pacote documental/configuracional (não inclui o motor Python); cobertura gratuita não comprovada até M2c; placebo requer aprovação do poder mínimo; disponibilidade Oracle, aceitação de fractional paper e fidelidade dos dados dependem de testes no ambiente.

## V8 — 24/10/2026

- Mudou o objetivo operacional para paper trading agendado com coleta persistente de evidências, sem pressupor disponibilidade live futura.
- Reorganizou milestones para testar a conta Alpaca Paper (read-only e uma ordem controlada) antes da matemática; manteve auditoria de fontes gratuitas, validação e campanha como gates separados.
- Adicionou `config.yaml` real como fonte canônica e removeu a cópia extensa embutida em SPEC.
- Adicionou runbook Oracle Always Free, credenciais Alpaca paper, arquivo de segredo, scheduler NY/DST e checkpoints de implantação.
- Separou Gate 1 científico de Gate 2 operacional; paper pode coletar evidência com G1 negativo/inconclusivo se preflight e autorização passarem, sem reivindicar edge.
- Campanha/ordens começam desabilitadas; smoke test read-only e teste de ordem são aprovações separadas.
- Adotou monólito modular, SQLite canônico, Parquet para séries e CSV para exportação; retirou runtime IA, framework genérico multi-provedor e serviços distribuídos da base.
- Alinhou lockbox a 2025-07-01..2026-10-23 (SPEC/VALIDATION/config) e exigiu auditoria de contaminação.
- Separou feed IEX de Paper Only dos requisitos SIP/FORMAL; adicionou registro explícito de feed.
- Corrigiu atribuição de P&L com componente `D_log` de dividendos e reconciliação monetária independente.
- Unificou fórmula da taxa livre de risco e clarificou o caso de underperformance acumulada frente ao benchmark, além do intercepto de `epsilon_intra` e do cap de participação QUOTE_TRADE.
- Alinhou o ensaio de placebo OU ao milestone M3 e documentou que o limiar permanece bloqueado até pré-registro humano; não confundir com o placebo de seleção C11.
- Esclareceu que BAR_PROXY usa o volume do feed de barra declarado e rotula IEX como exploratório, sem chamá-lo SIP.
- Atualizou registro de experimentos para SQLite como fonte canônica; CSV passa a ser exportação auditável.
- Agrupou UI em três entregas e expandiu checkpoints humanos no guia de vibecoding.
- Explicitou risco de reclaim de VM OCI Always Free e adicionou backup externo privado gratuito, restauração testada e bloqueio de ordens quando o backup falha.
- Registrou que a cota Tiingo de 500 símbolos/mês pode não cobrir S&P 500 + ETFs; sem cobertura gratuita auditada a campanha permanece em shadow.
- Regenerou manifesto SHA-256 do pacote.

## V7 (histórico)

- Régua congelada com cauda de entrada; ADF MacKinnon; 17 features; BAR_PROXY exploratório; variantes S0–S8; DSR; lockbox; benchmarks/gates; live bloqueado.

## V6 e anteriores

Histórico resumido preservado nas versões anteriores. V8 não reescreve retrospectivamente resultados científicos.
