# Decisões e bloqueios — V9

**Estado:** `APPROVED` é normativo. `PENDING/BLOCKING` continua bloqueado até evidência e aprovação humana; o agente não pode preencher lacunas por suposição.

## Decisões vigentes

### D-001 — Orçamento recorrente zero — APPROVED
Dados, runtime, APIs, notificações e hospedagem: USD 0. OCI somente com recursos Always Free elegíveis. API de desenvolvimento do Cline é separada e pode cobrar tokens.

### D-002 — Veto LLM fora do runtime V9 — APPROVED
Sem cliente, prompts ou chamadas de IA na stack executável. Reintrodução exige nova versão e aprovação.

### D-003 — Somente backtest/paper — APPROVED
Schema permite `backtest`/`paper`. Não existe caminho live; G3 inativo. Adaptador Alpaca usa `paper=True` e host fixo paper.

### D-004 — Régua congelada — PRESERVADA
A saída após D usa `s_entry`, `sigma_eq0` e cauda `(epsilon_fech,D - epsilon_intra,D)` com coeficientes estimados até D−1. Equivalência com estado cumulativo explícito é obrigatória.

### D-005 — ADF MacKinnon — PRESERVADA; teste pendente
`adfuller(maxlag=0, regression='c', autolag=None)`, `p<=0.10`. Vetorização somente após equivalência T=50/60/70; caso contrário manter referência ou bloquear aceite.

### D-006 — BAR_PROXY — PRESERVADA para exploração
Somente dados pós-submissão, trade-through estrito, fill ao limite, participação limitada, fills parciais e cancelamento do restante. Nunca aprova `PASS` pleno.

### D-007 — Atribuição de P&L — CORRIGIDA
Separar `epsilon_prequential` de `e_attr`. Preço-only: `M+S+A_price=R_log_price`; dividendos: `D_log=R_log_bruto-R_log_price`, logo `M+S+A_price+D_log=R_log_bruto`. Reconciliação monetária é testada separadamente com cashflows efetivos.

### D-008 — Sensibilidade/DSR — PRESERVADA
S0–S8, `window_long=2*window_short`, hipóteses deduplicadas por parâmetros/regras/código semântico/dados/custo/fill. SQLite é o ledger canônico; CSV é exportação. `BUGFIX` só não conta se a decisão provar que não mudou semântica.

### D-009 — Lockbox — SPEC/VALIDATION prevalecem
Janela: **2025-07-01 a 2026-10-23**, conforme SPEC/VALIDATION/config; decisão antiga com 2025-11-01 foi substituída. A janela já terminou, mas independência é **UNVERIFIED**. Auditar commits/relatórios/decisões sem consultar resultados. Se influenciou decisões antes do freeze, marcar `LOCKBOX_CONTAMINATED` e não alegar holdout independente. Nova janela forward exige versão/hypótese e aprovação.

### D-010 — Bootstrap — PRESERVADA
Moving-block bootstrap 10.000 repetições, seed 42, blocos 10/20/40; regras em `VALIDATION_SPEC.md`.

### D-011 — Taxa livre de risco — PRESERVADA; auditoria pendente
`DTB3`: `d=DTB3/100`; `y=365*d/(360-91*d)`; accrual normativo `r_f=(1+y_obs)^(Δ/365)-1`, conforme VALIDATION_SPEC §4. `config.yaml` declara `effective_annual_compounding_actual_365`. Verificar unidade, publicação, feriados/fins de semana, staleness e cross-check DGS3MO sem substituição silenciosa; o teste deve falhar se qualquer arquivo usar outra fórmula.

### D-012 — Oracle Always Free — APPROVED com restrições
Hospedagem somente em recursos explicitamente Always Free na região home. Conferir cota e disponibilidade. Não habilitar upgrade Pay As You Go nem solucionar falta de capacidade com recurso pago.

### D-013 — Paper contínuo — APPROVED
Objetivo de operação: campanhas agendadas e coleta persistente de métricas. Scheduler dorme fora das janelas. Paper pode ser autorizado sem G1 `PASS` para evidência operacional; não prova rentabilidade.

### D-014 — Credenciais Alpaca paper — APPROVED com checkpoint
Usuário seleciona Paper, alinha o saldo a US$900 ou aprova alteração, e coloca chaves diretamente no servidor em arquivo protegido. Não compartilhar com chat/Cline/Git. Primeiro read-only; ordem/cancelamento é autorização separada.

### D-015 — IEX vs SIP — APPROVED
Feed IEX de conta Paper Only é válido para observação operacional se preflight passar, mas não é SIP nem satisfaz automaticamente `FORMAL`/`QUOTE_TRADE`. Se fonte grátis não cumprir requisitos, `EXPLORATORY`/`INCONCLUSIVE`.

### D-016 — Arquitetura/ledger — APPROVED
Monólito modular; SQLite para estado operacional, eventos, campanhas e trials; Parquet para séries/snapshots; CSV para exportação. Sem IA runtime, fila distribuída ou framework multiprovedor na V9.

### D-017 — Participation cap de QUOTE_TRADE — HIPÓTESE EXPLÍCITA
`config.yaml` define `backtest.quote_trade.participation_cap=0.05`. Como a SPEC previa participation cap sem valor completo para QUOTE_TRADE, esse valor é uma hipótese V8 versionada, não inferência. Deve ser pré-registrado/aprovado antes de qualquer run `official`/FORMAL e não ajustado após olhar OOS.

## Bloqueios de evidência

- **B-001 Quotes/trades históricos e fill — BLOCKING para PASS:** cobertura grátis incluindo deslistados não comprovada.
- **B-002 Constituintes/GICS PIT — BLOCKING para FORMAL:** fonte/hash/licença/anúncios aguardam auditoria.
- **B-003 Earnings PIT — BLOCKING para FORMAL:** histórico retrospectivo só EXPLORATORY.
- **B-004 API/feed/cotas/licenças — BLOCKING para integração:** conferir conta/plano/endpoints atuais e limites IEX.
- **B-005 Fractional `limit/day` — BLOCKING para M2b:** testar em paper; sem fallback market silencioso.
- **B-006 Hipótese OU — BLOCKING para conclusão científica:** placebos contra random walks/resíduos independentes e processos OU conhecidos.
- **B-007 ADF — BLOCKING para aceite M3:** equivalência Statsmodels ainda não executada no software.
- **B-008 DTB3/vintage — BLOCKING para gate:** testar conversão, publicação, feriados e accrual.
- **B-009 Lockbox — BLOCKING para independência:** auditoria de contaminação antes de consulta; se usado previamente, não é holdout independente.
- **B-010 Schema UI — BLOCKING para tela sem fonte persistida:** mapear campo→origem→timestamp antes da implementação.
- **B-011 OCI Free capacity — BLOCKING para deploy:** confirmar forma Always Free na região home.
- **B-012 Saldo paper — BLOCKING para M2b:** confirmar saldo e alinhar ao `risk.initial_cash_usd`.
- **B-014 Quota ledger/preflight — BLOCKING para backfill em lote:** implementar contabilidade persistente e testar bloqueios por limite/margem antes de autorizar uso de Tiingo.
- **B-015 Backup/restore verificável — BLOCKING para M7:** provar backup externo, hash, restauração isolada e reconciliação após recuperação.
- **B-013 Volume de liquidez gratuito — BLOCKING até M2c:** Tiingo EOD Composite é candidato de US$0 para uso `EXPLORATORY`, sujeito à comprovação do campo/cobertura/limites/licença; não é automaticamente SIP. Se falhar, manter `shadow`; nunca usar IEX como substituto.

### D-018 — Volume IEX, volume composto e liquidez — APPROVED com gate humano

O limiar de dólar-volume permanece US$50M. Em `FORMAL`, exige `volume_sip` auditado. Em campanha paper `EXPLORATORY`, o campo `volume` do Tiingo EOD Composite pode ser usado apenas após M2c confirmar acesso gratuito, licenciamento para uso pessoal interno, quota, cobertura, timestamp/disponibilidade e semântica do campo, e o proprietário aprovar. O log/manifesto deve identificar `source=tiingo_eod_composite`, `quality=EXPLORATORY`; nunca rotular como SIP. A ativação exige `paper.allow_exploratory_composite_volume=true`, mudança versionada e hash de hipótese/dados. `volume_iex` nunca substitui automaticamente o campo.

Toda hipótese/parâmetro/feature/custo/fill novo gera trial antes de leitura OOS. Não transformar limitações em presunção de dados válidos.


### D-019 — Oracle Free: reclaim e backup — APPROVED com checkpoint M6

A disponibilidade da VM não é garantida. Não gerar carga artificial para evitar reclaim. Antes de M7, configurar backup privado externo somente dentro de limites Always Free verificados; usar backup consistente do SQLite, hashes, versões, retenção limitada e IAM de menor privilégio. Não incluir segredos nem dados cuja licença não permita backup. O teste de restauração mede duração real (RTO observado) e idade do último backup (RPO observado); não prometer restauração em 15 minutos ou disponibilidade imediata da região. Falha de upload, integridade ou restauração bloqueia ordens da estratégia. Depois de recuperar a VM, reconciliar ordens/posições/fills com Alpaca antes de reativar timers. Sessão perdida vira `MISSED_WINDOW`, sem catch-up.

### D-020 — Cotas de Tiingo vs universo — BLOCKING até M2c

A página pública de preços consultada em 24/10/2026 indica para Starter individual: 500 símbolos únicos/mês, 50 req/h, 1.000/dia e 1 GB/mês, com licença `Internal Use Only`; M2c deve revalidar conta, termos e quotas antes do uso. Preflight conta demanda por mês e exige margem inicial de 10% abaixo do limite verificado. Cache incremental reduz chamadas/bytes, mas não resolve excesso de símbolos únicos. Nunca reduzir universo, alterar o limite de US$50M, usar volume IEX como substituto ou rotacionar contas para evadir quotas. Se não houver cobertura gratuita suficiente, ordens da estratégia permanecem `shadow`/bloqueadas; M2a/M2b continuam possíveis como testes isolados.


### D-021 — Placebo sintético da hipótese OU — PROTOCOLO V9 PROPOSTO; BLOCKING até aprovação humana

A métrica primária é a proporção de trajetórias nulas independentes cuja última janela válida é classificada como estado OU elegível pelo detector univariado AR(1)/ADF/meia-vida/R²/verificações numéricas; não exige o threshold de entrada de trade. Cenários nulos: (N1) passeio aleatório com inovações Gaussianas e (N2) passeio aleatório com inovações t(5) padronizadas. Cada cenário usa 1.000 trajetórias independentes de 252 sessões, seed base 21021 e uma única decisão pontuada na última janela válida. Critério proposto por cenário: limite superior unilateral Clopper–Pearson de 95% para taxa de falso aceite ≤5%; com n=1000, x≤38 atende, x≥39 falha. Estabilidade de betas e filtros que precisam de painel ativo/setor terão testes separados com fixtures sintéticas, sem entrar no denominador binomial primário. Controles positivos: processos OU de meia-vida 3, 7 e 15 sessões, com poder e frequência de entradas reportados. O proprietário ainda deve aprovar o limiar mínimo de poder dos controles positivos e congelar artefatos/versões/seed antes do run oficial. `config.yaml` mantém `registered=false` e `official_gate_enabled=false` até essa aprovação. Não confundir com placebo de seleção C11 nem alterar regras depois de observar OOS.


### D-022 — Intercepto de `epsilon_intra` — PRESERVADO pela definição SPEC

A fórmula normativa usa os mesmos coeficientes diários em `epsilon_fech` e `epsilon_intra`; `r0` cobre o intervalo desde o fechamento anterior até `P_ref` e contém o gap noturno. Portanto, a V9 aplica integralmente `alpha_asset,u` em `epsilon_intra`, sem escala por fração de sessão. Isso mantém a convenção consistente e cancela o intercepto em `tail_D`. Não afirmar que é um alpha intradiário uniforme; reportar `std(epsilon_intra)/std(epsilon_fech)` e diagnósticos de placebo. A regra fica congelada para não gerar escolha pós-OOS.

### D-023 — Stress test de gaps — APPROVED como diagnóstico; sizing preservado

V9 adiciona cenários de gap de -10%, -20% e -30% por posição, por setor e simultaneamente na carteira. Com peso individual de 25%, gap de -20% implica aproximadamente -5% do NAV para a posição isolada, antes de custos. `risk.max_weight_per_asset=0.25` é preservado na V9 para não mudar a hipótese sem decisão específica; o relatório não chama stop diário de proteção garantida. Se o proprietário desejar limite de impacto isolado de ~4% sob gap de 20%, o peso máximo seria 20%; essa mudança deve ser uma nova hipótese e requer backtests/regressões.

### D-024 — Preflight e ledger de quotas — APPROVED

Cada provedor tem contabilidade persistente de símbolos únicos/mês, requisições/hora e dia, bytes/mês, erros e data da verificação de plano. Nenhum job em lote inicia com limites não verificados ou se exceder a margem configurada de 10%. É proibido rotacionar contas/chaves para contornar limites. O ledger de quotas registra uso, não transforma cota pública em garantia de acesso.

### D-025 — Escolhas de implementação do M0 — APPROVED (24/10/2026)

O M0 foi implementado conforme o plano v3 aprovado e aceito formalmente pelo proprietário em 24/10/2026. Registro técnico:

- pacote `swingtrade` em `src/`, Python 3.12.14, `pyproject.toml`, `uv.lock` e testes offline; nenhum serviço externo ou credencial foi usado.
- schema Pydantic estrito (`extra="forbid"`) sobre `config.yaml`; live, host não-paper, orçamento não zero, fallback pago e IEX como SIP são invariantes permanentes. `campaign_enabled`/`strategy_orders_enabled` são booleanos válidos no schema; o perfil `M0_GUARDRAILS` os recusa, sem invalidar o schema para o M7.
- SQLite com `PRAGMA user_version` como única fonte da versão do schema (sem `schema_meta`); tabelas `campaigns`, `events` e `experiments` append-only por triggers; colunas canônicas da `VALIDATION_SPEC.md` §10, sem `decision_ref`.
- `BUGFIX` usa `notes` no formato `D-###: motivo` (uma linha), validado em Python e por `CHECK` SQLite.
- trava de períodos: leitura de `2015-01-01` até o fim do run; avaliação de `2016-01-01`, `2019-01-01` e `2025-07-01` até os respectivos fins; lockbox exige `freeze_ref`.
- CSV determinístico: `NULL` como `\N` não citado, strings sempre citadas com `\` duplicado, floats finitos via `repr`, ordem por chave primária.
- lock de instância via `flock`; logging JSON com redação; segredos rejeitados antes de hash/log; nenhuma leitura de `.env` ou ambiente.
- invariantes de segurança: `ORDER_CAPABLE_MODULES` vazio no M0; AST exige `require_paper_execution` antes de métodos mutantes do SDK em módulos autorizados; hosts live e `TradingClient` sem `paper=True` bloqueados; teste com socket local comprova ausência de egresso.
- CLI apenas `validate-config`, `init-db`, `check-lock` e `export-csv`, sem comandos de ordem.
- evidência local: 172 testes passando, `ruff` e `mypy` sem erros; `config.yaml` não foi alterado (SHA-256 `f55a7986...`).

**Aceite formal:** M0-01..M0-13 `PASS`; M0-14 `DEFERRED` (N do DSR no M4); D-026/B-016 permanecem `BLOCKING` para o M4 e não bloqueiam o M0. Este fechamento é exclusivamente documental; nenhum código funcional ou configuração foi alterado.

### D-026 — Política de N do DSR — BLOCKING para M4; fora do M0

A contagem definitiva de `N` não foi implementada no M0. Permanecem as ambiguidades: tratamento de `BUGFIX` quando o `hypothesis_hash` muda, entrada de resultados de lockbox antes da abertura autorizada, momento de inclusão do lockbox e comparação de `RERUN`. A `VALIDATION_SPEC.md` §10 é explícita quanto a runs `dev` (“Runs `dev` não contam”); qualquer mudança nisso seria nova hipótese/norma. O M0 persiste e classifica trials, mas não cria view/função de N. Decidir antes do cálculo de DSR no M4.

- **B-016 N do DSR — BLOCKING para M4:** não implementar contagem normativa sem resolver D-026; não é bloqueio do M0.

## M1 — decisões aprovadas e estado de implementação (24/10/2026)

As decisões abaixo foram aprovadas pelo proprietário antes da implementação de M1-A.
`M1-B` permanece `NOT_STARTED` e depende de aprovação item a item em
[`M1B_ORACLE_PREFLIGHT.md`](M1B_ORACLE_PREFLIGHT.md).

### D-027 — Dependências do M1 — APPROVED

`polars==1.44.2` (runtime, Parquet) e `pandas-market-calendars==5.5.0` (dev, pinada,
usada apenas por `scripts/build_nyse_calendar.py`). `uv sync` com rede executado uma vez;
o runtime não importa `pandas`.

### D-028 — Calendário operacional × conhecimento — APPROVED

Duas visões separadas: `TradingCalendar` (sessões, early close, offsets, horizonte
fechado 2015-01-01..2030-12-31) e `CalendarKnowledge` (o que podia ser sabido e quando).
Nenhuma data de disponibilidade é inventada: fechamentos extraordinários sem URL primária
ficam com `availability_evidence = LIBRARY_DATA` e `announced_at = null`. O teste de
paridade é rotulado `CONSISTENCY_NOT_INDEPENDENT`; o cross-check oficial está
`NOT_FETCHED`, registrado como limitação em `CALENDAR_META.json`.

### D-029 — Schema v2 e `dataset_publications` — APPROVED

`PRAGMA user_version = 2` com `sequences` (única tabela mutável, contador), 
`dataset_publications`, `ingest_ledger`, `instruments`, `instrument_aliases`,
`symbol_history`, `instrument_links` e `schedule_transitions`, todas append-only por
triggers. Cadeia única por dataset (uma raiz, um filho por pai), verificação de
manifesto-pai = head e anti-bifurcação. Migração v1→v2 atômica, testada com rollback.

### D-030 — Parquet write-once — APPROVED

Publicação por `os.link` no-clobber (nunca `os.replace`), `fsync` de arquivo e diretório;
em `EEXIST` valida-se a integridade pelo hash registrado no manifesto **e** a equivalência
lógica (schema, partição, conteúdo), sem exigir `file_sha256` idêntico. Manifestos têm
`manifest_id` com o dataset no nome e são gravados no diretório do próprio dataset.

### D-031 — Registry mestre de identidade — APPROVED

SQLite transacional para instrumentos, aliases, histórico de símbolo e links; Parquet só
para séries. `instrument_id` é surrogate opaco, persistido e imutável. Apenas
`SAME_ENTITY` com `evidence_ref` unifica identidade; `SUCCESSOR_OF` liga dois
instrumentos distintos e nunca funde IDs. Não há merge entre fontes por coincidência de
ticker; aliases fracos são únicos por `(source, symbol, effective_session)` e
idempotentes em reimportação.

### D-032 — Âncoras do scheduler — APPROVED

Âncoras como constantes que citam a SPEC §9.4; `config.yaml` permanece inalterado. O
relatório diário é elegível em `close + 15 min` e tem prazo absoluto `close + 45 min`; a
tolerância não altera janelas de negociação nem autoriza execução retroativa. Prazos fixos
em ET são limitados pelo fechamento oficial (early close).

### D-033 — M1-B é gate documental — APPROVED

Nenhum recurso Oracle é criado antes da aprovação de região, rede, elegibilidade
Always Free e custo exibido na Console. Se não houver capacidade gratuita, registrar
`BLOCKED` sem upgrade pago e preservar `M1-A` validado.

### D-034 — Fronteira `swingtrade.schedule` — APPROVED

Novo pacote pequeno para planejamento, ledger e execução única; sem timers, threads ou
polling no M1.

### D-035 — PIT: identidade de versão e seleção — APPROVED

`version_key` usa `source_version_id` quando a fonte é autoritativa (mesma identidade com
payload divergente → `SOURCE_VERSION_PAYLOAD_CONFLICT`); sem isso, exige evidência de
snapshot/temporal (`VERSION_IDENTITY_INSUFFICIENT` caso contrário). `known_as_of` filtra
disponibilidade e falha por `AMBIGUOUS_VERSION` em conflito de mesma disponibilidade.
`effective_as_of` aplica conhecimento → efetividade → cancelamentos **antes** de escolher
a versão efetiva mais recente, preservando o valor vigente quando a revisão futura ainda
não é efetiva; sem candidatos → `NOT_EFFECTIVE`. `available_at` é monotônico por chave
lógica (`AVAILABILITY_NONMONOTONIC`). Publicação: reserva durável de sequências (lacunas
permitidas), gravação de arquivos e commit atômico de `dataset_publications` +
`ingest_ledger`.

### D-036 — Scheduler idempotente — APPROVED

Uma única reivindicação e um único estado terminal por `(sessão, etapa)`; tentativas com
`attempt_no` e desfecho mutuamente exclusivo. Três tentativas totais com intervalos
sucessivos de 60s e 300s (`t0`, `t0+60s`, `t0+360s`), sempre dentro da janela. Claim sem
desfecho vira `ABANDONED` no reinício e nunca reexecuta; janela perdida é
`MISSED_WINDOW` sem catch-up.

### D-037 — Ações corporativas simultâneas — APPROVED

Um split e um dividendo podem coexistir quando normalizados para a mesma base (fórmula da
SPEC §2.5 inalterada). Qualquer outra combinação simultânea torna o ticker inelegível
(`CORPORATE_ACTION_CONFLICT`) até existir regra normativa explícita.

### D-038 — Aceite formal do M1-A — APPROVED (24/10/2026)

O proprietário aprovou o projeto e encerrou as pendências de M1-A. Registro técnico:

- `M1A-01..M1A-26` declarados **PASS** com teste permanente e resultado observado; matriz de
  rastreabilidade em [`reports/M1_EVIDENCE.md`](../reports/M1_EVIDENCE.md) §1.
- Correção funcional exigida pela auditoria: `effective_as_of` aplica `cancels_version_key` à
  versão especificamente atingida, preservando consultas históricas anteriores ao conhecimento
  do cancelamento, versões independentes e registros passados; referência inexistente,
  auto-cancelamento, atravessar chave lógica ou versão `ACTIVE` declarando cancelamento falham
  de forma explícita (`CANCEL_TARGET_UNKNOWN`, `CANCEL_TARGET_SELF`, `CANCEL_TARGET_MISMATCH`,
  `CANCEL_STATUS_INCONSISTENT`). A mesma validação existe no caminho de escrita.
- Seis pendências da auditoria encerradas com testes permanentes: ordenação por metadados
  temporais com identificadores opacos (M1A-02), concorrência de publicação com processos
  separados (M1A-05), domingos sem sessão sem registros (M1A-07), evidência de calendário `NONE`
  falhando fechado (M1A-08), cancelamento direcionado (M1A-23) e cobertura transacional
  multi-linha/FK/rollback/publicação vazia (M1A-26).
- `prepare_publication([])` passa a falhar com `EMPTY_PUBLICATION` sem consumir sequência.
- Evidência local: 310 testes offline; `ruff check`, `ruff format --check` e `mypy` sem erros;
  `config.yaml` inalterado (`f55a7986…`).
- Limitações preservadas: calendário sem conferência independente da NYSE
  (`CONSISTENCY_NOT_INDEPENDENT`, cross-check `NOT_FETCHED`), fechamentos extraordinários com
  evidência `LIBRARY_DATA`, nenhum dado de mercado real.
- `M1-B`: permanece `NOT_STARTED`; nenhum recurso Oracle, credencial ou custo. `B-011 OCI Free
  capacity` continua `BLOCKING` para deploy.
- Nada de M2a/M2b/M2c foi iniciado; nenhum adaptador, ordem, timer ou serviço foi criado.

