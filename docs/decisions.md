# Decisões e bloqueios — V9

**Estado:** `APPROVED` é normativo. `PENDING/BLOCKING` continua bloqueado até evidência e aprovação humana; o agente não pode preencher lacunas por suposição.

## Decisões vigentes

### D-001 — Orçamento recorrente zero — APPROVED
Dados, runtime, APIs, notificações e hospedagem: sem gasto recorrente do projeto. D-040 especifica a hospedagem doméstica atual. O proprietário considera desprezíveis os custos domésticos incrementais de energia e internet, que não são quantificados. API de desenvolvimento do Cline é separada e pode cobrar tokens.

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

### D-012 — Oracle Always Free — SUPERSEDED por D-040
Decisão histórica: a hospedagem seria limitada a recursos explicitamente Always Free na região home, sem upgrade Pay As You Go nem recurso pago. A hospedagem vigente é definida por D-040.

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
- **B-004 API/feed/cotas/licenças — BLOCKING para integração:** conferir conta/plano/endpoints atuais e limites IEX. A parcela do M2a (conta Paper, endpoint paper e feed IEX) foi confirmada por D-043; cotas, licenças e limites de IEX permanecem no M2c.
- **B-005 Fractional `limit/day` — RESOLVED para M2b (D-044):** uma ordem paper fracionária `limit/day` foi aceita e cancelada; ver [`../reports/M2b_EVIDENCE.md`](../reports/M2b_EVIDENCE.md). Sem fallback market silencioso.
- **B-006 Hipótese OU — BLOCKING para conclusão científica:** placebos contra random walks/resíduos independentes e processos OU conhecidos.
- **B-007 ADF — BLOCKING para aceite M3:** equivalência Statsmodels ainda não executada no software.
- **B-008 DTB3/vintage — BLOCKING para gate:** testar conversão, publicação, feriados e accrual.
- **B-009 Lockbox — BLOCKING para independência:** auditoria de contaminação antes de consulta; se usado previamente, não é holdout independente.
- **B-010 Schema UI — BLOCKING para tela sem fonte persistida:** mapear campo→origem→timestamp antes da implementação.
- **B-011 OCI Free capacity — SUPERSEDED por D-040:** o preflight OCI foi encerrado sem provisionamento; relatórios M1 anteriores preservam esse estado histórico.
- **B-012 Saldo paper — RESOLVED (D-042, 2026-11-29):** saldo observado da conta Paper (US$ 100.000, `cash`/`portfolio_value`) alinhado ao `risk.initial_cash_usd` alterado para 100000.0; não bloqueia mais o M2b.
- **B-014 Quota ledger/preflight — BLOCKING para backfill em lote:** implementar contabilidade persistente e testar bloqueios por limite/margem antes de autorizar uso de Tiingo.
- **B-015 Backup/restore verificável — BLOCKING para M7:** provar backup externo, hash, restauração isolada e reconciliação após recuperação.
- **B-013 Volume de liquidez gratuito — BLOCKING até M2c:** Tiingo EOD Composite é candidato de US$0 para uso `EXPLORATORY`, sujeito à comprovação do campo/cobertura/limites/licença; não é automaticamente SIP. Se falhar, manter `shadow`; nunca usar IEX como substituto.
- **B-017 Qualificação do host doméstico — RESOLVED (M1-B PASS, 2026-11-29):** evidências do preflight em `ORACLE_FREE_RUNBOOK.md` §8 coletadas e aceitas (D-041); nenhum segredo, serviço ou timer configurado. B-011 permanece superseded.

### D-018 — Volume IEX, volume composto e liquidez — APPROVED com gate humano

O limiar de dólar-volume permanece US$50M. Em `FORMAL`, exige `volume_sip` auditado. Em campanha paper `EXPLORATORY`, o campo `volume` do Tiingo EOD Composite pode ser usado apenas após M2c confirmar acesso gratuito, licenciamento para uso pessoal interno, quota, cobertura, timestamp/disponibilidade e semântica do campo, e o proprietário aprovar. O log/manifesto deve identificar `source=tiingo_eod_composite`, `quality=EXPLORATORY`; nunca rotular como SIP. A ativação exige `paper.allow_exploratory_composite_volume=true`, mudança versionada e hash de hipótese/dados. `volume_iex` nunca substitui automaticamente o campo.

Toda hipótese/parâmetro/feature/custo/fill novo gera trial antes de leitura OOS. Não transformar limitações em presunção de dados válidos.


### D-019 — Oracle Free: reclaim e backup — PARCIALMENTE SUPERSEDED por D-040

Os princípios de disponibilidade não garantida, backup consistente fora do host, hashes, versões, retenção limitada, exclusão de segredos/dados sem licença, drills de RPO/RTO observados, bloqueio após falha e reconciliação Alpaca permanecem. Reclaim Oracle, Object Storage Always Free e IAM de instância eram detalhes da hospedagem antiga e foram substituídos por D-040 e pelo destino doméstico aprovado em M6.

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

M0 implementado conforme o plano aprovado e aceito pelo proprietário: `M0-01..M0-13` `PASS`, M0-14 `DEFERRED` (N do DSR no M4). Detalhe técnico (schema Pydantic, SQLite append-only, CSV, lock, invariantes de segurança, CLI, 172 testes) em [`../reports/M1_EVIDENCE.md`](../reports/M1_EVIDENCE.md) e no `CHANGELOG.md`. D-026/B-016 permanecem `BLOCKING` para o M4 e não bloqueiam o M0.

### D-026 — Política de N do DSR — BLOCKING para M4; fora do M0

A contagem definitiva de `N` não foi implementada no M0. Permanecem as ambiguidades: tratamento de `BUGFIX` quando o `hypothesis_hash` muda, entrada de resultados de lockbox antes da abertura autorizada, momento de inclusão do lockbox e comparação de `RERUN`. A `VALIDATION_SPEC.md` §10 é explícita quanto a runs `dev` (“Runs `dev` não contam”); qualquer mudança nisso seria nova hipótese/norma. O M0 persiste e classifica trials, mas não cria view/função de N. Decidir antes do cálculo de DSR no M4.

- **B-016 N do DSR — BLOCKING para M4:** não implementar contagem normativa sem resolver D-026; não é bloqueio do M0.

## M1 — decisões aprovadas e estado de implementação (24/10/2026)

As decisões abaixo foram aprovadas pelo proprietário antes da implementação de M1-A.
`M1-B` permanece `NOT_STARTED` e depende de aprovação item a item no preflight descrito em
[`ORACLE_FREE_RUNBOOK.md`](ORACLE_FREE_RUNBOOK.md) §8.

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

### D-033 — M1-B é gate documental — SUPERSEDED por D-040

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

M1-A aprovado; `M1A-01..M1A-26` `PASS` com testes permanentes (matriz em [`../reports/M1_EVIDENCE.md`](../reports/M1_EVIDENCE.md)). Correção exigida: `effective_as_of` aplica `cancels_version_key` à versão atingida, preservando histórico/versões independentes e falhando explícito (`CANCEL_TARGET_*`). Limitações preservadas: calendário sem conferência independente da NYSE e sem dado de mercado real. Na data daquele aceite, M1-B permanecia `NOT_STARTED` (`B-011` `BLOCKING`); D-040 substituiu esse bloqueio. Detalhes no `CHANGELOG.md`.

## Delegação de decisões

### D-039 — Delegação técnica × decisões reservadas — APPROVED (24/11/2026)

Regra geral: dentro de um milestone autorizado, o agente decide a implementação
técnica (estrutura de módulos, nomes, testes, ferramentas locais e refatorações que
não alteram comportamento) e pode simplificar documentação, estado, CLI e automação,
desde que explique as decisões relevantes, registre os arquivos alterados e mantenha
o comportamento com os testes passando.

Quatro categorias (classificação em [`INVARIANTS.md`](INVARIANTS.md)):

1. **Implementação delegada** — o agente decide, sem aprovação por arquivo.
2. **Aprovação humana** — contas, hardware/hospedagem, credenciais, provedor de
   dados, ordem paper ou campanha, custo/orçamento/recurso pago, capital real.
3. **Nova decisão registrada** — arquitetura, provedores, hospedagem, política de risco.
4. **Nova hipótese registrada** — matemática, parâmetros, dados, benchmark e gates.

Reservadas ao proprietário (sempre pedir aprovação): contas e credenciais; hardware
e hospedagem; provedores e dados; ordens e campanhas; mudanças científicas (fórmula,
universo, benchmark, threshold, custo, fill); dinheiro, risco ou contratação; avanço
de milestone.

O agente nunca altera hipóteses, resultados, segurança, parâmetros científicos ou
risco. Os guardrails em `config.yaml`, código e testes permanecem normas objetivas e
não dependem desta delegação.

### D-040 — Hospedagem doméstica Debian Trixie — APPROVED (24/11/2026)

O runtime V9 será hospedado no computador doméstico do proprietário com Debian Trixie. Esta decisão substitui D-012 e os requisitos específicos Oracle/OCI de D-019/D-033. Não provisionar recursos OCI, nuvem ou serviços com cobrança recorrente. O proprietário considera desprezíveis os custos domésticos incrementais de energia e internet e não os quantifica; isso não é uma afirmação de custo físico literalmente zero. `budget.cloud_spend_usd` representa gasto de nuvem, permanece em zero, e `budget.cloud_provider` identifica `self_hosted_debian_trixie`. Custos de dados/serviços externos permanecem zero e sem fallback pago.

M1-B qualifica o host real antes de qualquer credencial, serviço ou timer: comprovar Debian Trixie, recursos/disco, relógio, conectividade de saída, reinício, Python 3.12 isolado sem substituir o Python do sistema, usuário sem privilégios e administração sem exposição pública. A disponibilidade de energia, internet e máquina não é garantida; indisponibilidade gera `MISSED_WINDOW`, sem catch-up. Não comprar equipamento/serviço nem abrir portas públicas como parte do milestone.

Antes de M7, M6 deve demonstrar backup consistente fora do host em destino já disponível e sem gasto recorrente aprovado, retenção/capacidade suficientes, exclusão de segredos, restore isolado, integridade, RPO/RTO observados e reconciliação com Alpaca. Backup no próprio host não atende ao requisito. Se não houver destino externo adequado ou ocorrer falha de backup/restore, manter campanha/ordens bloqueadas. SSH/administração fica na LAN ou em mecanismo de acesso privado previamente aprovado; não encaminhar portas administrativas à Internet.

## M1-B — aceite da qualificação do host (2026-11-29)

### D-041 — Aceite do M1-B (host doméstico Debian Trixie) — APPROVED (2026-11-29)

M1-B qualificado no host doméstico real e aceito pelo proprietário: Debian 13 (trixie); recursos e disco suficientes; Python 3.12 isolado via `uv` sem substituir o Python do sistema; relógio NTP sincronizado e saída HTTPS funcional; usuário de serviço sem privilégio de execução; persistência comprovada após reboot real; nenhum serviço/timer, credencial ou porta pública; administração restrita à LAN (teste externo negativo para 22/9090). O destino de backup externo foi identificado como um computador separado do host, já disponível e sem gasto recorrente, com smoke test de cópia/hash sem dados sensíveis. Evidência em [`../reports/M1_B_EVIDENCE.md`](../reports/M1_B_EVIDENCE.md). `B-017` fica `RESOLVED`. Não há caminho `live`, campanha ou ordem habilitados; backup operacional, restore/RPO/RTO e hardening (firewall/UPnP) permanecem no M6.

## M2a — aceite do read-only Alpaca Paper (2026-11-29)

### D-042 — Capital de referência paper alinhado a US$ 100.000 — APPROVED (2026-11-29)

O proprietário alterou `risk.initial_cash_usd` de `900.0` para `100000.0` no `config.yaml`,
alinhando o capital de referência ao saldo observado na conta Alpaca Paper (`cash` e
`portfolio_value` = US$ 100.000 no relatório read-only do M2a). Esta decisão substitui o
capital de referência de US$ 900 aprovado no M0. É uma mudança de escala/orçamento de
referência, não de fórmula, threshold, custo, fill, universo, benchmark ou gate. O
`config.yaml` passa a ter SHA-256 `a0fb1b2a…` e `EXPECTED_CONFIG_SHA256` em
`tests/test_security_invariants.py` foi atualizado. `B-012` (saldo paper) fica `RESOLVED`.
Independentemente do `buying_power` 4x da conta Paper, a estratégia não usa margem:
`max_gross_exposure=1.00` e `use_settled_cash_only=true` continuam válidos.

### D-043 — Aceite do M2a (Alpaca Paper read-only) — APPROVED (2026-11-29)

M2a aceito com base no commit `24c254a` e no smoke test read-only executado no host
(evidência em [`../reports/M2a_EVIDENCE.md`](../reports/M2a_EVIDENCE.md)): conta paper
`ACTIVE`, endpoint/host `https://paper-api.alpaca.markets`, feed `IEX` (não SIP),
`clock_age_seconds≈0,4`, zero posições e zero ordens abertas, credenciais apenas
`present/absent`, nenhum `id`/`account_number` e nenhum segredo na saída, e nenhum caminho
de mutação de ordem (`order_mutation=false`). Suíte offline: 367 passed; `ruff`/`mypy`
limpos. A parcela do `B-004` referente ao M2a (conta/plano/endpoint/feed) fica resolvida;
auditoria de cotas/licenças/limites de IEX permanece no M2c. `B-012` resolvido por D-042.
`M2b` permanece bloqueado por `B-005`.

### D-044 — Aceite do M2b (ordem Paper controlada e cancelamento) — APPROVED (2026-11-30)

O proprietário aceitou formalmente M2b após revisar o dashboard Paper da Alpaca e os
eventos do ledger da ordem aprovada `M2B-ORDER-002`. A ordem AAPL `buy`, quantidade
`0.3`, limite `USD 354`, `limit/day`, foi aceita pela API (`pending_new`), cancelada
(`canceled`) e mostrou quantidade preenchida `0.00` no dashboard. O feed IEX foi rotulado
e a quote tinha 0.163910 s de idade no preflight. Evidência, horários, testes e limitações
estão em [`../reports/M2b_EVIDENCE.md`](../reports/M2b_EVIDENCE.md).

`B-005` fica resolvido para este teste: a compatibilidade fractional `limit/day` foi
demonstrada na conta Paper observada. Isso não autoriza ordens adicionais, estratégia,
campanha contínua ou capital real; não muda a regra de não usar fallback `market`.

## M2c — FRED/ALFRED autorizado para uso interno exploratório (2026-11-30)

### D-045 — FRED/ALFRED como fonte macro interna `EXPLORATORY` — APPROVED (30/11/2026)

O proprietário autorizou o FRED/ALFRED (Federal Reserve Bank of St. Louis) como fonte
das entradas macro (`VIXCLS`, `DTB3`, `DGS3MO`) para **uso interno pessoal do projeto,
sem redistribuição**, em escopo `EXPLORATORY`. Não é licença aberta e não autoriza
`FORMAL`, redistribuição dos dados nem uso por terceiros em desenvolvimento de software.

Evidência declarada pelo proprietário (consulta em 2026-11-30):

- Conta/chave: <https://fredaccount.stlouisfed.org>; chave registrada e armazenada apenas
  no arquivo protegido do host (`/etc/swingtrade/paper.env`, fora do repositório). O valor
  nunca entra em chat, config, código, logs, banco, relatórios, exportações ou Git.
- Plano: gratuito para uso pessoal, sem cobrança pela API.
- Licença: Termos de Uso do FRED (não é licença aberta); há direitos autorais de terceiros
  e restrições ao uso em desenvolvimento de software. Uso aprovado: interno,
  `EXPLORATORY`, sem redistribuição.
- Limites: API v1 120 requisições/minuto; API v2 2 requisições/segundo. Sem limite diário,
  mensal ou de banda documentado oficialmente.

Representação no ledger: `requests_hour_limit=7200` (teto conservador derivado de
120 req/min); `monthly_symbol_limit=0`, `requests_day_limit=0` e
`bandwidth_bytes_per_month_limit=0` significam **sem teto documentado**
(`LIMIT_NOT_SPECIFIED`), nunca "teto zero"; toda linha com dimensão sem teto exige `note`.
O preflight ignora dimensões sem teto e continua bloqueando acima de 90% das dimensões com
teto confirmado. Isso não resolve `B-001`/`B-002`/`B-003` para `FORMAL`: vintage PIT,
cobertura, fórmula da taxa e timestamps seguem pendentes de medição no host. A chave não
foi exposta nem testada pelo agente, cujo ambiente não tem acesso ao host.
