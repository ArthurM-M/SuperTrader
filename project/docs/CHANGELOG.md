# Changelog documental

## Aceite formal do M1-A (24/10/2026)

- Proprietário aprovou o projeto e encerrou as pendências de M1-A; `M1A-01..M1A-26` `PASS`
  com teste permanente (matriz em `reports/M1_EVIDENCE.md`).
- Correção funcional: `effective_as_of` aplica `cancels_version_key` à versão atingida,
  preservando histórico, versões independentes e falhando de forma explícita em referência
  inválida (D-038).
- Seis pendências encerradas: ordenação por metadados temporais com IDs opacos, concorrência
  de publicação com processos, domingos sem registros, evidência `NONE` falhando fechado,
  cancelamento direcionado e cobertura transacional multi-linha/FK/rollback/publicação vazia.
- `prepare_publication([])` → `EMPTY_PUBLICATION` sem consumir sequência.
- Evidência: 310 testes offline; `ruff`, formatação e `mypy` limpos; `config.yaml` inalterado.
- `M1-B` permanece `NOT_STARTED`; `B-011` continua `BLOCKING`; nenhum custo ou recurso.

## M1-A — implementação (24/10/2026)

- Criou modelos point-in-time (`swingtrade.data.pit`) com `available_at` por versão,
  `known_as_of`, `effective_as_of` (filtros antes da seleção), cancelamentos explícitos,
  ambiguidade sem vencedor arbitrário e guarda de look-ahead.
- Criou registry mestre de identidade em SQLite (`instruments`, `instrument_aliases`,
  `symbol_history`, `instrument_links`); identidade só unifica com `SAME_ENTITY` +
  evidência; `SUCCESSOR_OF` nunca funde IDs; sem merge entre fontes por ticker.
- Criou estrutura de ações corporativas com `effective_session`/`effective_at`, política
  conservadora de simultaneidade e aritmética da SPEC §2.5 preservada.
- Criou persistência Parquet write-once (`os.link` no-clobber), manifestos com identidade
  por dataset, verificação de integridade e de equivalência lógica, e hash de conjunto.
- Criou publicação transacional: reserva durável de sequências com lacunas, verificação de
  manifesto-pai = head, anti-bifurcação e varredura de arquivos órfãos.
- Criou calendário NYSE congelado (4021 sessões, 34 early closes) via oráculo pinado, com
  separação entre visão operacional e histórico de conhecimento, horizonte fechado e
  testes de DST em sessões reais.
- Criou scheduler idempotente: plano puro, claim único, estado terminal único, tentativas
  `t0/t0+60s/t0+360s`, `MISSED_WINDOW` sem catch-up e `ABANDONED` após reinício. Nenhum
  timer, serviço ou unidade `systemd` foi criado ou habilitado.
- Migração de schema v1→v2 atômica, preservando dados e triggers do M0.
- CLI passou a expor apenas comandos read-only adicionais: `calendar-check`,
  `schedule-plan`, `datasets-verify`; entry point `swingtrade` e `python -m swingtrade`
  adicionados (o M0 não tinha console script instalável).
- Evidência local: 288 testes offline passando; `ruff check`, `ruff format --check` e
  `mypy` sem erros; `config.yaml` inalterado (`f55a7986…`).
- `M1-B` (Oracle) permanece `NOT_STARTED`; nenhum recurso, credencial ou custo.

## M0 — implementação (24/10/2026)

- Criou o pacote `swingtrade` com schema Pydantic estrito, política de runtime `M0_GUARDRAILS`, bloqueio estrutural de live, host paper fixo, orçamento zero, varredura de segredos antes de hash/log e hashes semântico/arquivo.
- Criou SQLite canônico com WAL, `PRAGMA user_version` como única versão, tabelas `campaigns`, `events` e `experiments` append-only por triggers, sem `schema_meta`, sem view de N do DSR e sem `decision_ref`.
- Implementou classificação de trials (`HYPOTHESIS`, `BUGFIX`, `RERUN`), convenção `D-###: motivo` em `notes`, consistência de `RERUN` e rejeição de manifesto ausente em runs `official`/`lockbox`.
- Implementou trava de períodos com limites inferiores e superiores de leitura/avaliação para `dev`, `official` e `lockbox`, incluindo freeze obrigatório do lockbox.
- Implementou CSV determinístico com escape de `\N`, exportação byte-idêntica e round-trip tipado; lock de instância via `flock`; logging JSON com redação.
- Implementou invariantes AST contra hosts live, chamadas mutantes do SDK fora de módulos autorizados ou sem `require_paper_execution`, e `TradingClient` sem `paper=True`/com URL customizada.
- CLI mínima: `validate-config`, `init-db`, `check-lock`, `export-csv`; nenhum comando de ordem.
- Evidência local: 172 testes offline passando; `ruff format --check`, `ruff check` e `mypy` sem erros; `config.yaml` inalterado.
- Contagem normativa de N do DSR permanece fora do M0 e bloqueada para o M4 (D-026/B-016).

## Aceite formal do M0 (24/10/2026)

- Proprietário aceitou M0-01..M0-13 como `PASS` e M0-14 como `DEFERRED`, com a definição de N do DSR bloqueada para o M4.
- D-025 promovida a `APPROVED`; D-026/B-016 mantidas `BLOCKING` para o M4, sem bloquear o M0.
- Fechamento exclusivamente documental: nenhum código funcional ou configuração alterado. Testes e verificações reexecutados após a atualização; 172 testes offline passando, `ruff` e `mypy` sem erros.

## V9 — 24/10/2026

- Criou proteção executável prevista para quota: preflight de demanda, ledger persistente, margem de 10%, interrupção em `PROVIDER_QUOTA_BLOCKED` e proibição explícita de rotacionar contas para contornar limites. Cache incremental não altera o limite de símbolos únicos.
- Endureceu D-019: backup externo privado, prova de restore, hashes, reconciliação pós-recuperação e medição de RPO/RTO observado, sem promessa de prazo fixo.
- Formalizou protocolo candidato de D-021: 1.000 trajetórias independentes por cenário nulo, score único no último timestamp válido, passeios aleatórios Gaussianos e t(5), limite superior Clopper–Pearson unilateral de 95% ≤5% (máximo 38/1.000) e controles positivos OU. O teste oficial segue bloqueado até aprovação humana do poder mínimo.
- Adicionou stress tests de gaps por posição, setor e carteira para choques de 10%, 20% e 30%; preservou o peso de 25% como hipótese atual e corrigiu a interpretação da perda potencial.
- Manteve M2b como prova empírica das ordens fracionárias `limit/day`, com cancelamento/reconciliação e sem fallback silencioso.
- Separou explicitamente prontidão de dados, gate científico e gate operacional. `PASS_EXPLORATORY` não é alvo configurável.
- Reescreveu `VIBECODING_GUIDE.md` para iniciantes, com sequência, prompts, checkpoints, glossário e instruções para inserir/validar segredos fora do Cline.
- Atualizou SPEC, VALIDATION_SPEC, plano, decisões, configuração, auditoria de dados, runbook Oracle, UI e contrato do agente. Regenerou manifesto.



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
