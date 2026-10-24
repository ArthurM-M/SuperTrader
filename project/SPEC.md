# SPEC — Motor quantitativo do Sistema de Swing Trade

**Versão documental:** V9 · **Data:** 24/10/2026

**Hipótese:** reversão à média setorial com resíduos preditivos fora da amostra e estado cumulativo calibrado por AR(1), sob hipótese de comportamento OU.

**Estado:** especificação de um sistema de paper trading agendado, pesquisa quantitativa e coleta persistente de evidências operacionais. Não autoriza capital real. A estratégia pode falhar, perder dinheiro ou não ser validável com dados gratuitos. A operação paper tem finalidade operacional/experimental e pode ser autorizada separadamente do resultado científico; ela nunca transforma `FAIL`, `NOT_PROVEN` ou `INCONCLUSIVE` em aprovação financeira. O Portão 1 pleno (`PASS`) continua exigindo dados `FORMAL` e fidelidade `QUOTE_TRADE`. `live` não existe na V9 e é rejeitado pela configuração.

## Decisões do proprietário (vigentes na V9)

1. **Objetivo principal:** executar campanhas agendadas de paper trading pela Alpaca, coletando métricas operacionais, qualidade de execução e desempenho simulado ao longo do tempo. A coleta não pressupõe disponibilidade futura de live nem prova rentabilidade.
2. **Custo recorrente zero:** Oracle Cloud Infrastructure somente com recursos explicitamente marcados Always Free; dados, runtime, notificações e APIs pagos são proibidos. Quando a gratuidade inviabilizar fidelidade FORMAL, registrar `EXPLORATORY`/`INCONCLUSIVE` em vez de pagar ou substituir silenciosamente a fonte.
3. **Pesquisa e paper são trilhas distintas:** o Gate 1 avalia a hipótese quantitativa; campanhas paper podem ser autorizadas para observar o sistema mesmo sem `PASS`, desde que os pré-requisitos técnicos e de segurança sejam aprovados. Falha científica impede alegações de vantagem e nunca autoriza capital real.
4. **Execução por janelas de mercado:** preparar dados, calcular sinais perto do fechamento oficial, executar a rotina de ordens paper e reconciliar após o fechamento. Fora dessas janelas, o scheduler fica ocioso; somente ordens/posições pendentes exigem verificações adicionais.
5. **Sem live:** não existe adaptador nem caminho de submissão live na V9. O Gate 3 permanece inativo.
6. **Disponibilidade não garantida no Oracle Free:** jobs podem perder janelas por indisponibilidade/reclaim de instância; não há alta disponibilidade. Não gerar carga artificial para evitar reclaim. O sistema registra `MISSED_WINDOW`, não executa catch-up e depende de backup externo gratuito validado para preservar estado.
7. **Rigor quantitativo preservado:** régua congelada, resíduos distintos, 17 features, variantes S0–S8, custos, benchmarks e protocolo estatístico continuam normativos.

### Mudanças V8 → V9

- D-020 passa a exigir um ledger de quotas e um preflight antes de backfill/ingestão em lote; a cota da Tiingo nunca é contornada por contas, nem por redução silenciosa do universo.
- D-019 passa a exigir backup externo privado, validação de hashes, medição de RPO/RTO em teste e reconciliação completa antes de reativar campanha após recuperação; nenhum prazo de restauração é garantido pela OCI.
- D-021 recebe uma proposta pré-registrável de placebo OU com unidade de análise independente, intervalo binomial exato e controles positivos; a execução oficial permanece bloqueada até aprovação humana do protocolo completo.
- A prontidão operacional, a qualidade dos dados e o resultado científico continuam sendo gates distintos. `PASS_EXPLORATORY` é resultado calculado, não uma meta configurável.
- O sizing normativo de 25% por ativo é preservado; os relatórios de stress corrigem a aritmética de gaps e deixam explícito que o stop end-of-day não limita a perda noturna.
- O teste de ordens fracionárias `limit/day` segue obrigatório, sem presumir aceitação/rejeição e sem fallback silencioso para `market`.
- O `VIBECODING_GUIDE.md` foi refeito como roteiro para iniciantes, com o que fazer, o que analisar, como aprovar e quando inserir credenciais em cada milestone.
- Novos campos de configuração registram quotas, ensaio placebo e cenários de gap sem habilitar ordens/campanhas por padrão.

### Histórico de mudanças V7 → V8

- Paper trading agendado e coleta contínua de evidências operacionais passam a ser o objetivo operacional central.
- Monólito modular; serviços distribuídos, framework genérico de provedores e runtime de IA são adiados/removidos da base.
- Oracle Always Free como único alvo de hospedagem inicial; scheduler respeita `America/New_York`, DST e early close e não submete ordens retroativas.
- SQLite passa a ser canônico para estado/campanhas/eventos/experimentos; CSV é exportação e Parquet guarda séries/snapshots.
- A coleta paper é independente da aprovação científica de G1, com classificação de campanha e aprovação humana explícita.
- `config.yaml` passa a existir como fonte única dos parâmetros; a cópia embutida na SPEC é removida.
- Datas do lockbox seguem SPEC/VALIDATION (`2025-07-01` a `2026-10-23`); a independência continua não comprovada até auditoria de contaminação.
- Feed IEX da conta Paper Only é separado dos requisitos SIP/QUOTE_TRADE da validação `FORMAL`.

## Como este arquivo se relaciona com os demais

- `AGENTS.md`: contrato resumido do agente e limites de segurança (deve repetir a proibição de `live`, §1.6).
- `VALIDATION_SPEC.md`: fonte de verdade de métricas, inferência e gates; `config.yaml` contém valores numéricos congelados e testes devem detectar divergências.
- `IMPLEMENTATION_PLAN.md`: milestones, ordem de trabalho e testes de aceite.
- `GUI_SPEC.md`: requisitos da interface e contrato de integração; não altera o motor quantitativo.
- `docs/DATA_SOURCE_AUDIT.md`: auditoria obrigatória de fontes, cobertura, licença e fidelidade.
- `docs/decisions.md`: decisões aprovadas, pendências e aprovações humanas; não substitui regras normativas.

As referências cruzadas internas desta SPEC são normativas para a V9. Métricas e critérios estatísticos estão detalhados em `VALIDATION_SPEC.md`; `config.yaml` é a única fonte dos valores numéricos.

## Princípios normativos

1. **Orçamento recorrente zero para o motor.** Hospedagem somente em recursos OCI explicitamente Always Free; dados, assinaturas, runtime e inferência remota pagos são proibidos. O custo da API usada para desenvolvimento com Cline é separado e não é declarado gratuito.
2. **Correção antes de desempenho.** Resultados negativos e inconclusivos são válidos. Não ajustar parâmetros após olhar OOS.
3. **Point-in-time verificável.** Não reconstruir como conhecido no passado algo publicado ou disponível depois.
4. **Sem fill imaginário.** Toque de preço OHLC não prova preenchimento de ordem limite.
5. **LLM desativado na hipótese-base.** Não gera sinal nem decide a hipótese principal; não deve fazer requisições de rede.
6. **Aprovação humana por milestone.** Código aprovado não equivale a evidência de rentabilidade. O agente nunca habilita `live`.
7. **Lockbox.** Os dados de `backtest.periods.lockbox_start` a `lockbox_end` não são lidos, plotados nem usados em nenhuma decisão até o congelamento formal (§1.7). A trava é imposta pelo carregador de dados, não por disciplina. A avaliação é única; falha exige decisão humana e não é "consertada" por ajuste de parâmetros.
8. **Guardas antes de funcionalidades.** Bloqueio de `live`, trava do lockbox, registro de trials, persistência idempotente e classificação da campanha são implementados antes de qualquer sinal ou envio de ordem.

## 1. Escopo, capital e arquitetura

### 1.1 Estratégia

Ações do S&P 500, long-only, sem alavancagem e sem vendas a descoberto. Um ciclo de decisão por sessão pode selecionar múltiplos ativos e gerar múltiplas ordens; no máximo cinco posições simultâneas e duas por setor GICS; posições não são adicionadas enquanto o mesmo ticker estiver aberto ou houver ordem de compra pendente. Horizonte máximo pretendido: 15 sessões. Capital de referência: US$ 900. Aportes trimestrais são opcionais e explícitos na configuração.

Sinal: reversão à média do estado cumulativo de resíduos preditivos após remover mercado e setor; filtros determinísticos; meta-modelo LightGBM como redutor/ordenador quando os critérios de ativação forem cumpridos. Veto LLM, notícias no loop e inferência remota estão fora do runtime V9.

Fora de escopo: short, alavancagem, opções/derivativos, estratégia de tendência em ETFs e cálculo de IRPF. Exportação de eventos financeiros e dados para apoio fiscal permanece fora do loop de negociação.

### 1.2 Orçamento e limites de custo

O orçamento recorrente para dados, runtime, APIs, notificações e hospedagem é **US$ 0**. A hospedagem inicial usa somente recursos Oracle Cloud explicitamente marcados Always Free. Não criar recursos pagos, iniciar trials ou habilitar consumo fora da camada gratuita. Disponibilidade depende da região/tenancy; sem capacidade gratuita, registrar bloqueio em vez de provisionar forma paga.

Fontes com cota gratuita podem limitar volume, símbolos, requisições, licenças e histórico. Respeitar cotas e direitos de uso; nunca contornar limites com múltiplas contas/chaves. Se o orçamento zero impedir cobertura formal, o estado correto é `INCONCLUSIVE`.

Uma API de provedor usada pelo Cline para escrever código é separada do orçamento do motor e pode ser cobrada por tokens. O usuário deve verificar preço/saldo antes de usar integração paga; isso não é requisito do runtime nem está incluído na promessa de custo zero para a operação do bot.

Na V9, o veto LLM não tem código de runtime nem chamadas externas. Reintrodução exige nova versão e aprovação humana.

### 1.3 Stack de referência

Python 3.12; NumPy; SciPy; Statsmodels; Polars; LightGBM; Pydantic v2 nas fronteiras; SQLite em WAL; Parquet; `pandas_market_calendars`; `alpaca-py`; `pytest`; `mypy`; `ruff`. Streamlit/Plotly somente na fase de UI. Numba, clientes de IA, mensageria e HTTP assíncrono não fazem parte da stack-base; adicioná-los somente após necessidade medida e decisão registrada.

### 1.4 Arquitetura

`Functional Core, Imperative Shell` em um **monólito modular**. A matemática, seleção, sizing, transições de estados, TWRR e gates são funções de domínio testáveis sem I/O. Começar com fronteiras lógicas simples (`config`, `data`, `strategy`, `engine`, `validation`, `storage`, `paper`, `cli`, depois `ui`). Extrair módulos menores quando tamanho/testes justificarem; não criar serviços, filas, framework de plugins ou interfaces abstratas sem segundo consumidor concreto. SQLite é canônico para estado operacional, auditoria e experimentos; Parquet guarda snapshots/séries maiores; CSV é exportação. Backtest e paper chamam a mesma lógica decisória, diferindo na origem dos dados e no mecanismo de fill/ordem.

### 1.5 Notas de implementação (desempenho; não alteram a matemática)

- **Estado como janela.** No dia de decisão, `s_score`, AR(1) e ADF são funções puras dos últimos 60 `epsilon_fech` consecutivos válidos e de `epsilon_intra[D]`, sem estado mutável por segmento. Na custódia, `s_frozen` depende só de `s_entry`, `sigma_eq0`, `tail_D` e dos `epsilon` posteriores à entrada (§3.7). Teste de aceite: igualdade (tolerância 1e-9) com a definição por estado cumulativo explícito `X`, em séries sintéticas e em casos com lacunas.
- **Regressões prequential em lote** (somas rolantes/equações normais ou `numpy.linalg.lstsq` em lote), nunca OLS por ticker em laço.
- **ADF vetorizado.** Calcular τ por OLS em lote (constante, sem defasagens) e decidir por `p(τ) <= adf_pvalue_max`, usando a mesma função de p-valor do `statsmodels.adfuller` (`mackinnonp`, `regression='c'`, `N=1`). Se essa superfície é assintótica (conforme o código conhecido do `statsmodels`), o limiar `tau*` obtido por inversão de `p(τ)=0.10` é o mesmo para T = 50, 60 e 70; não usar valor crítico de amostra finita calibrado para uma única janela. **Teste de aceite pendente, não executado na V7:** para T em {50, 60, 70}, 10.000 séries simuladas cada, decisão idêntica à de `adfuller(maxlag=0, regression='c', autolag=None)` e `|p_vec - p_adfuller| <= 1e-8`. Se falhar, usar `adfuller` diretamente e registrar o custo; nada disso é dado como resolvido até o teste rodar.
- **Barras intradiárias:** pedir apenas a janela de 1 minuto de referência por sessão, em requisições multi-símbolo, e não dias inteiros. Baixar quotes/trades apenas para eventos candidatos.

### 1.6 Guardas de segurança (implementar primeiro)

- `app.mode` aceita somente `backtest` ou `paper`; qualquer outro valor falha antes de abrir rede ou ler credenciais. `app.live_enabled` deve ser `false`.
- Não existe adaptador de execução real. O adaptador paper usa `paper=True` e host fixo `https://paper-api.alpaca.markets`; não aceita base URL arbitrária. A defesa não depende de suposto formato diferente de chaves.
- Credenciais runtime são exclusivas de paper e lidas somente de ambiente/arquivo de serviço protegido; nunca são fornecidas ao Cline, salvas em `config.yaml`, Git, logs, prompts ou relatórios.
- O Portão 3 e qualquer gate de capital real ficam com `active: false`.
- Testes de aceite: config com `mode: live` falha; `live_enabled: true` falha; host fora da allowlist falha; não há ramo de código que envie ordem a endpoint não-paper. `AGENTS.md` repete a proibição.

### 1.7 Períodos de dados, lockbox e congelamento

| Período | Datas | Uso |
|---|---|---|
| DEV | 2016-01-01 a 2018-12-31 (e aquecimento de 2015) | depuração, testes de integração, placebos sintéticos de M3; sem valor de evidência |
| OOS oficial | 2019-01-01 a 2025-06-30 | 13 blocos semestrais completos (2019H1 a 2025H1); somente `run_type=official`, cada run registrada como trial |
| LOCKBOX | 2025-07-01 a 2026-10-23 | uma única avaliação, após congelamento |
| FORWARD | após 2026-10-23 | operação paper; fora de backtests retrospectivos desta versão |

1. `run_type` assume `dev`, `official` ou `lockbox`. O carregador de dados e qualquer cache de features/rótulos recusam, com erro fatal, leitura de registros com `effective_at` posterior ao limite do run (`dev_end`, `oos_end`, `lockbox_end`). Vale para barras, ações corporativas, constituintes, calendários, features e rótulos. A trava retrospectiva não se aplica ao modo `paper`, que lê dados correntes e grava somente no ledger de campanha separado dos artefatos OOS/lockbox. Teste de aceite: leitura além do limite falha.
2. A simulação é contínua: a carteira atravessa as fronteiras de bloco semestral e só o meta-modelo é retreinado no início de cada bloco, com rótulos maduros até a fronteira menos `embargo_sessions` (eventos cujo rótulo cruza a fronteira ficam fora do treino). Cada trade pertence ao bloco em que fecha.
3. Posições abertas em 2025-06-30 entram no NAV a mercado e ficam fora da contagem de trades.
4. O run `lockbox` parte de carteira zerada com NAV de referência em 2025-07-01. O meta-modelo é treinado só com rótulos maduros antes de 2025-07-01 menos o embargo e retreinado a cada 2026-01-01 e 2026-07-01 com rótulos maduros até a data.
5. Congelamento: `freeze.json` (commit limpo, hash de configuração, manifesto de dados, hash de hipótese, run `official` de referência) é criado após aprovação humana. O run `lockbox` exige freeze idêntico ao do último run `official`.
6. Depois da avaliação, o lockbox passa a ser OOS comum inspecionado. Qualquer mudança posterior é nova hipótese e só pode ser confirmada em período forward.
7. O lockbox só pode ser aberto para candidato a `PASS` após freeze e auditoria de independência; `PASS_EXPLORATORY` não o abre e deixa C13 como `NOT_ASSESSED` (`VALIDATION_SPEC.md` §7).

### 1.8 Ordem de implementação obrigatória

- **M0 — guardrails:** schema `config.yaml`, bloqueio estrutural de `live`, host paper fixo, ledger de campanhas/experimentos, trava de lockbox/períodos, instância única, hashes e estados G1.
- **M1 — base PIT e ambiente mínimo:** contratos de dados, storage, calendário/scheduler idempotente e, se disponível, VM de teste explicitamente Always Free, sem segredos nem timers ativos.
- **M2a/M2b — prova antecipada da Alpaca Paper:** primeiro leitura read-only; depois, com autorização independente, uma ordem fracionária limitada controlada e cancelamento. Executar no host aprovado, sem estratégia e sem campanha.
- **M2c — auditoria das fontes gratuitas:** quotas/licenças/histórico/timestamps/cobertura, incluindo volume para liquidez, quotes/trades históricos e constituintes/setores PIT. Conta Paper Only usa IEX; não converter IEX em SIP nem declarar `FORMAL` sem evidência.
- **M3 — núcleo matemático:** régua congelada, ADF de referência/equivalência, filtros, `BAR_PROXY`, features e harness do placebo OU; a avaliação oficial do placebo depende da aprovação D-021.
- **M4 — avaliação científica:** risco, backtester, benchmark DTB3, placebos, calibração, gaps de estresse, gates, freeze/lockbox e relatórios. Resultado negativo não impede evidência operacional, mas impede alegações de vantagem.
- **M5 — integração paper e coleta:** mesma lógica decisória, ledger de eventos, métricas diárias e modo `shadow`; campanha/ordens desabilitadas.
- **M6 — operação robusta:** Oracle Always Free, backup/restore, watchdog, restart/reconciliação e timers desabilitados por padrão.
- **M7 — campanha:** executar `shadow` primeiro; `paper_execution` só mediante aprovação humana separada, preflight aprovado e registro da campanha.
- **Fase UI — I1/I2/I3:** cockpit, operação e pesquisa/auditoria após motor, ledger e recuperação estáveis.

A integração da conta paper é deliberadamente antecipada para revelar problemas de acesso/API antes do investimento na matemática. Ela não contorna o gate de dados e segurança: ordem controlada é uma exceção de teste explicitamente autorizada, não uma ordem gerada pela estratégia. Nenhum milestone inicia automaticamente.
---

## 2. Dados, disponibilidade temporal e universo

### 2.1 Modelo de dados point-in-time

Todos os registros têm, quando aplicável:

- `instrument_id`: ID interno estável, não apenas ticker;
- `symbol`, `symbol_valid_from`, `symbol_valid_to` para mapear trocas de ticker;
- `effective_at`: quando o evento/valor passou a valer;
- `published_at`: quando a fonte o publicou, se conhecido;
- `available_at`: primeiro instante no qual o sistema poderia utilizá-lo;
- `ingested_at`: quando o projeto efetivamente o recebeu;
- `source`, `source_record_id`, `revision_id`, `retrieved_at` e hash do payload bruto.

`as_of(t)` não retorna registro com `available_at > t` e seleciona a versão conhecida em `t`, não simplesmente a versão mais recente hoje. Ingestão append-only: nova versão acrescenta registro; nunca sobrescreve histórico já usado. Dados brutos de origem e dados normalizados são preservados separadamente.

### 2.2 Fontes candidatas gratuitas/comunitárias — sujeitas a auditoria em M2c

Os nomes de provedores abaixo são candidatos, não compromissos de disponibilidade. O estado de cada endpoint, licença, plano, histórico, feed e limite precisa ser registrado em [`docs/DATA_SOURCE_AUDIT.md`](docs/DATA_SOURCE_AUDIT.md). Não considere a fonte validada antes do teste de integração.

A configuração de provedores é uma hipótese operacional sujeita a auditoria, não garantia de cobertura. O agente deve registrar URL oficial, data de consulta, versão/commit, licença, campos, limites, exemplos de resposta e teste de integração em `docs/DATA_SOURCE_AUDIT.md` antes de classificar uma fonte como validada.

**Alpaca Market Data Basic:** a documentação pública descreve o plano como gratuito, com feed IEX para equities, histórico de ações desde 2016 e limite histórico publicado de 200 chamadas/minuto. Esses detalhes precisam ser confirmados para a conta, endpoint, feed, atraso, quota e cobertura durante M2c; a menção documental não prova acesso a SIP nem cobertura de ativos deslistados. Isso não prova cobertura de ativos deslistados nem disponibilidade de SIP com as credenciais utilizadas; não substituir silenciosamente SIP por IEX.

**Tiingo Starter individual:** a página pública de preços consultada na revisão V9 informa plano de US$ 0/mês, 500 símbolos únicos/mês, 50 requisições/hora, 1.000/dia, 1 GB/mês e licença `Internal Use Only`; isso é evidência documental inicial, não substitui a auditoria da conta e dos termos vigentes em M2c. Antes de qualquer backfill em lote, o preflight exige limites verificados e espaço de quota suficiente com margem de segurança. O ledger conta símbolos únicos por mês de calendário e requisições/bytes por janela; cache incremental reduz tráfego, mas não elimina o limite de símbolos únicos. Não publicar nem redistribuir dados brutos. Não usar várias contas/chaves para contornar quota.

**Fontes comunitárias de constituintes:** investigar repositórios públicos versionados e snapshots derivados de fontes públicas/Wikipedia. Não há fonte previamente aprovada por esta SPEC. O agente deve escolher uma fonte concreta, fixar commit/hash/licença e validar as datas de inclusões/exclusões com anúncios oficiais. Se não conseguir reconstruir datas efetivas, a cobertura afetada fica desconhecida e não se declara `FORMAL`.

**Setores/GICS:** holdings públicos dos 11 ETFs SPDR são evidência auxiliar e snapshots presentes são úteis para frente. Não os tratar como histórico GICS completo. Reconstruir mudanças setoriais com anúncios públicos S&P/MSCI e tabela versionada; ticker com setor histórico ambíguo fica inelegível.

**FRED/ALFRED VIX:** `VIXCLS` é série diária de fechamento e pode sofrer revisões. Coletar o último valor de D−1 às 10:00 ET de D, preservando data de recuperação, resposta e vintage quando disponível. Uma série atual revisada não prova por si só o valor conhecido em cada data histórica.

**SEC EDGAR/XBRL para ações em circulação/capitalização — ADIADO na V6:** nenhuma feature depende de capitalização histórica nesta versão. O texto a seguir fica como referência para uma versão futura: reconstruir a partir de filings públicos efetivamente divulgados até D−1; guardar accession number, filing/publication timestamp e revisão. O pipeline deve suportar classes múltiplas de ações e filings atrasados. Não usar capitalização retrospectiva atual como feature histórica. Se a reconstrução ficar incompleta, registrar a feature ausente e aplicar as regras de inelegibilidade/limitação de gate.

**Finnhub gratuito para agenda futura:** usar somente endpoints e limites realmente acessíveis pela conta sem pagamento. Persistir snapshot diário da agenda. Uma data histórica efetiva não equivale à agenda que era conhecida antecipadamente; o plano grátis não deve ser presumido como arquivo histórico de revisões.

**Notícias:** fora da hipótese-base V9; não coletar notícias nem fazer chamadas de notícia no runtime atual.

**Regra de custo:** antes de qualquer chamada, verificar que endpoint e plano utilizados são gratuitos e que a chamada está dentro da cota. Sem essa prova, marcar fonte `UNVERIFIED` e não a usar como pré-requisito operacional. Não permitir APIs pagas como fallback oculto.

### 2.3 Qualidade de dados: DEV, EXPLORATORY e FORMAL

`data_quality` é resultado de auditoria reproduzível, não campo de configuração que o operador possa marcar manualmente para forçar a aprovação. Usar três níveis: `DEV` (fixtures/sintético/incompleto), `EXPLORATORY` (dados reais gratuitos com limitações ou fidelidade parcial) e `FORMAL` (todos os requisitos de histórico, PIT, licenças e execução para gate satisfeitos). Pesquisa histórica e operação diária têm preflightes separados: lacunas históricas podem tornar o backtest `EXPLORATORY/INCONCLUSIVE` sem impedir testes de integração paper com fontes atuais validadas; por outro lado, dado crítico ausente no pregão bloqueia ordens naquele dia.

- `DEV`: fixtures sintéticas ou adaptadores fakes.
- `EXPLORATORY`: dados reais de fontes gratuitas/comunitárias, mas com lacunas de cobertura, PIT, licença, microestrutura ou preenchimentos. Serve para investigação e pode produzir no máximo `PASS_EXPLORATORY` no Portão 1 (autoriza apenas paper), nunca `PASS` pleno.
- `FORMAL`: somente após auditoria reproduzível da cobertura, identidade dos instrumentos, ações corporativas, disponibilidade temporal, divergências, termos de uso e fidelidade de execução exigida pelo Gate 1.

O relatório M2c mede: cobertura por sessão-ativo de barras requeridas e, separadamente, cobertura dos intervalos quotes/trades necessários a cada possível execução; cobertura específica de ativos deslistados; preços/volumes discrepantes; percentis de `|ΔP|` entre provedores; barras ausentes; datas de ações corporativas; cobertura de constituintes, setores, balanços e market cap; consumo das cotas; tempo de ingestão; códigos de erro e retries.

Como mínimos para iniciar uma avaliação formal: cobertura de barras de sinal ≥95% das sessões-ativos elegíveis e ≥90% entre ativos deslistados posteriormente; também medir cobertura quotes/trades dos eventos candidatos e exigir ≥95% no total e ≥90% entre deslistados, sem lacuna crítica sistemática por regime temporal/fonte. Esses limites são necessários, mas não suficientes. A fonte de dados de execução deve também ser apta ao modelo de fill da §10. Se um requisito central não puder ser auditado, o `PASS` pleno é impossível: o resultado fica limitado a `PASS_EXPLORATORY` ou `INCONCLUSIVE`. A ausência de uma fonte gratuita adequada não autoriza reclassificar dados exploratórios como `FORMAL`.

### 2.4 Orçamento de dados e proteção de quotas

O ledger de quota é persistente e separado do cache de mercado. Para cada provedor/end­point registra: mês de calendário, símbolos únicos consultados, requisições por hora/dia, bytes transferidos, respostas de limite/erro, última verificação do plano, licença e hash do relatório M2c. A contagem de símbolos únicos não é decrementada por cache, limpeza local nem mudança de ticker se o provedor contabilizar ambos como símbolos distintos.

Antes de backfill, atualização em lote ou campanha, estimar a demanda máxima do job e compará-la com os limites confirmados. A margem inicial de 10% é uma proteção operacional, não uma afirmação sobre a quota do fornecedor. Se os limites não estiverem verificados, a execução em lote não começa; M2c pode fazer apenas uma amostra pequena e previamente autorizada para auditoria. Ao alcançar a margem, interromper novas consultas não essenciais, persistir o estado e marcar `PROVIDER_QUOTA_BLOCKED`. Nunca girar contas/chaves, dividir identidades para evadir limites, reduzir o universo ou afrouxar o filtro de liquidez para forçar a execução. A campanha da estratégia fica em `shadow` se não for possível validar o volume exigido; leitura read-only e teste controlado de API são trilhas separadas.

O cache incremental e a fila de backfill são obrigatórios, mas não garantem a viabilidade de um universo cujo número de símbolos únicos excede a cota mensal. Essa conclusão só pode ser tomada após o relatório M2c medir a demanda real, incluindo constituintes, ETFs setoriais e benchmarks.

### 2.5 Preços, volumes e ações corporativas

Guardar separadamente preço bruto negociado, fechamento ajustado, volume IEX, volume de mercado composto, volume SIP, volume financeiro bruto, dividendos, splits e fatores de ajuste. O filtro usa `close_raw * volume` por sessão, com média de 20 sessões e limite `filters.min_dollar_volume_20d`. O `close_raw` e o `volume` usados nesse produto precisam vir do mesmo snapshot/provedor diário, sem misturar preço IEX com volume de outro feed. Em `FORMAL`, a fonte deve fornecer volume SIP auditado. Na campanha paper `EXPLORATORY`, pode-se usar `Tiingo EOD Composite` como fonte de volume de mercado **somente** se M2c comprovar campo, cobertura, licença, quota e disponibilidade sem custo, e o usuário aprovar explicitamente `paper.allow_exploratory_composite_volume=true`; esse dado nunca será rotulado SIP nem usado para declarar `FORMAL`. Volume IEX nunca é substituto automático. Se a fonte composta falhar a auditoria, ordens da estratégia permanecem bloqueadas em `shadow`; o teste controlado M2b pode ser autorizado separadamente.

Sinais históricos usam retornos totais coerentemente ajustados por dividendos e splits. Preços de execução/custódia/stops são preços negociáveis brutos e quantidades físicas, com dividendos registrados em caixa, sem dupla contagem.

Para o retorno intradiário de D, seja `q_split` o número de novas ações por ação antiga efetivo em D (1 se não houver split). O fechamento anterior convertido à base de ações de D é `C_prev_same_basis = C_raw[D-1] / q_split`. `div_ex` deve estar expresso por ação na base de D. Então:

`r0 = ln((P_ref + div_ex) / C_prev_same_basis)`

Ações corporativas simultâneas e dados inconsistentes tornam o ticker inelegível. Testar split, ex-dividendo, dividendos especiais, mudança de ticker, fusão em dinheiro/ações e deslistagem. Ativo deslistado não pode desaparecer silenciosamente do backtest: é preciso contabilizar o último preço negociável e os eventos finais conhecidos. Sem resolução, anotar lacuna e impedir `FORMAL`.

### 2.6 Universo e setores

Universo em cada data: constituintes point-in-time do S&P 500, com símbolo/ID correto naquela data. Separar elegibilidade histórica de elegibilidade atual: propriedades atuais da Alpaca (`tradable`, `fractionable`) só podem autorizar execução atual; não determinar retroativamente quais ações seriam negociáveis em 2016.

Mapear setores para `XLK, XLF, XLE, XLV, XLY, XLP, XLI, XLB, XLU, XLRE, XLC`. GICS precisa de versão histórica por data ou tabela de exceções auditada em anúncios oficiais. Se setor histórico for desconhecido/contraditório, não negociar naquele dia. Holdings de ETFs são evidência auxiliar, não verdade única de GICS.

Cortes provisórios de segurança por reclassificação: Real Estate inelegível antes de 01/10/2016; Communication Services inelegível antes de 01/10/2018; mudanças de março/2023 aplicadas conforme tabela de fontes em `docs/decisions.md`. A auditoria pode descobrir que esses cortes não capturam todas as alterações individuais; não inferir que a cobertura é completa sem verificar.

### 2.7 Balanços, VIX e notícias

Blackout de balanço somente pode usar calendário conhecido no instante da decisão (`published_at/available_at <= decision_time`). Snapshots de calendário futuro são guardados diariamente. Datas efetivas de divulgação obtidas retrospectivamente não provam que o anúncio era conhecido antecipadamente. Se não existir histórico adequado da agenda, a campanha paper pode bloquear entradas quando não houver calendário futuro confiável; o backtest formal não passa pelo Portão 1. **Modo exploratório (V6):** o backtest `EXPLORATORY` pode usar datas efetivas retrospectivas de balanço apenas para o blackout (`earnings_historical_pit = retrospective_approx_exploratory_only`), com horário desconhecido tratado de forma conservadora. Isso introduz um viés otimista pequeno e conhecido (empresas costumam pré-anunciar a data); o resultado é rotulado `EXPLORATORY` e esse modo nunca sustenta `PASS` pleno.

Horário de balanço desconhecido: aplicar a sessão de reação mais conservadora compatível com a informação disponível e bloquear a janela correspondente; não usar o horário efetivo descoberto depois como se fosse conhecido antes.

VIX de D−1: coletar às 10:00 ET. Se ausente, não assumir zero nem carregar valor antigo silenciosamente; novas entradas ficam bloqueadas. Persistir o snapshot e sua origem.

Notícias não são coletadas nem consumidas pela hipótese-base V9. Uma futura coleta de notícias exige nova versão e aprovação de custo/licença; nenhum dado de notícia influencia decisões na V9.

### 2.8 Calendário e timestamps

Usar calendário NYSE verificado por `pandas_market_calendars`; fuso `America/New_York`; persistir UTC. Horários operacionais são offsets relativos ao fechamento oficial da sessão (16:00 ET normal; 13:00 ET em early close). Não executar em feriados nem recuperar retroativamente uma rotina perdida como se fosse o horário previsto. Testar early closes e DST.

---

## 3. Sinal OU — estado cumulativo contínuo e resíduos preditivos

### 3.1 Princípio: resíduos preditivos fora da amostra

**Proibido** ajustar uma regressão OLS com constante à mesma amostra de resíduos usada para somar `X_k`. Em OLS com constante, os resíduos da amostra de ajuste somam zero por construção; se `X_60 = sum(residuals)` usar esses mesmos resíduos, o estado final fica artificialmente anulado. Esse erro foi reproduzido por teste sintético NumPy: para 60 observações, `sum(residuals) ≈ -3.75e-15` e `X' residuals ≈ 1.94e-14`. O desenho V9 evita o problema usando resíduos fora da amostra e estado cumulativo contínuo definido sobre resíduos preditivos cronológicos.

A regra atual usa resíduos **one-step-ahead/prequential**: para cada data histórica `u`, os coeficientes são estimados exclusivamente em dados anteriores a `u`, e só então se calcula o resíduo observado em `u`. Nenhum resíduo usado em `X` pertence à amostra que ajustou seus próprios coeficientes.

### 3.2 Retornos, aquecimento e estado temporal

Para ativo, SPY e ETF setorial, calcular retornos de fechamento a fechamento em série total-return consistente com splits/dividendos. No dia D, a barra de referência é o minuto que inicia em `close(D)-40 min`; o fechamento dessa barra só existe após o fim do minuto. `P_signal_ref` é bruto e deve ter timestamp/fonte. O retorno intradiário de D é calculado de `C_raw[D-1]` até `P_signal_ref`, com correções da §2.5.

Para cada sessão `u`, os coeficientes das §3.3 e §3.4, ajustados exclusivamente com dados até `u-1`, geram duas séries de resíduos:

- `epsilon_fech[u]`: aplicados aos retornos de fechamento a fechamento de `u`; é a série histórica que forma `X`.
- `epsilon_intra[u]`: os mesmos coeficientes aplicados aos retornos `r0` de `C_raw[u-1]` até `P_ref[u]` (§2.5); usada apenas na decisão e na avaliação de saída da própria sessão `u`. O intercepto `alpha_asset,u` é aplicado integralmente, sem escala por fração de sessão; `r0` inclui o gap desde o fechamento anterior e a convenção torna consistente a definição de `tail_D`.

`epsilon` sem sufixo significa `epsilon_fech`. O estado histórico é contínuo dentro de cada segmento válido: `X[t] = X[t-1] + epsilon_fech[t]`. O primeiro estado de um segmento válido recebe origem `X=0`; não se reinicia em cada janela de decisão. Uma mudança constante de origem não altera `s_score`, pois `m` muda pela mesma constante. No dia de decisão D, `X_intra[D] = X[D-1] + epsilon_intra[D]`.

Para calibrar o sinal em D, usar os 60 estados históricos `X[D-60]..X[D-1]`; `X_intra[D]` não entra no ajuste AR(1) nem no ADF. Assim, `window_short=60` define o número de estados para calibração AR(1)/ADF e a janela curta de regressão de fatores, e `window_long = window_long_mult * window_short` (120 na baseline; 100 e 140 nas variantes de janela) é usada para estabilidade de betas. Viés conhecido: `epsilon_intra` omite os últimos 40 minutos da sessão, então seu desvio é um pouco menor que o de `epsilon_fech` e `s_score` tende a ter módulo ligeiramente menor; M3 reporta `std(epsilon_intra)/std(epsilon_fech)`.

**Lacunas:** se faltar retorno/barra essencial ou um resíduo histórico em um segmento, não inventar `epsilon=0` nem atravessar a lacuna silenciosamente. Fechar o segmento. Recomeçar um segmento com origem zero após a lacuna e só permitir entrada quando houver 60 estados históricos consecutivos válidos mais o estado atual; posição aberta mantém stop de preço/tempo, mas alvo/stop de sinal ficam suspensos até o fechamento da posição (ver §3.7). Ingerir aquecimento desde `2015-01-01`; não negociar antes de `data.start_date`.

### 3.3 Ortogonalização prequential do setor

Para cada sessão `u`, ajustar com as últimas 60 observações diárias disponíveis **antes de u**:

`r_sector[v] = alpha_sector,u + beta_mkt,u * r_spy[v] + error_sector[v]`

para `v < u`. Calcular então:

`r_sector_perp[u] = r_sector[u] - (alpha_sector,u + beta_mkt,u * r_spy[u])`

Para a observação intradiária de D, usar o modelo ajustado até D−1 e aplicá-lo a `r_spy_0` e `r_sector_0`. Não estimar `alpha_sector`/`beta_mkt` incluindo a observação que está sendo residualizada.

### 3.4 Resíduo preditivo do ativo

Para cada sessão `u`, ajustar OLS **com constante** usando somente os 60 pares prévios de:

`r_asset[v] = alpha_asset,u + beta_spy,u * r_spy[v] + beta_sector,u * r_sector_perp[v] + residual[v]`, `v < u`.

Prever a observação u e calcular:

`epsilon_fech[u] = r_asset[u] - (alpha_asset,u + beta_spy,u * r_spy[u] + beta_sector,u * r_sector_perp[u])`, com retornos de fechamento a fechamento. `epsilon_intra[u]` é a mesma expressão com os coeficientes de `u` aplicados a `r0` do ativo, do SPY e do setor até `P_ref[u]`.

Para D, os coeficientes são ajustados em dados diários até D-1 e aplicados a `r0` do ativo, SPY e setor, produzindo `epsilon_intra[D]`. A série usada em `X` é composta por `epsilon_fech` gerados one-step-ahead. `R²_centered` é calculado no ajuste histórico dos últimos 60 retornos até D−1, com constante, e nunca inclui a observação intradiária D.

A janela de regressão de betas longos usa os 120 pares diários anteriores a D e os `r_sector_perp` prequential correspondentes. Comparar os betas de 60 e 120 dias antes de calcular a entrada.

### 3.5 Calibração AR(1) e escore

Em D, obter `X_intra[D]` conforme a §3.2. Ajustar OLS AR(1) com intercepto sobre os 60 estados históricos consecutivos `X[D-60]..X[D-1]`, produzindo 59 pares:

`X[t+1] = a + b*X[t] + zeta[t]`

- `kappa = -ln(b) * 252` (anualizado);
- `m = a / (1-b)`;
- `sigma_eq = sqrt(Var(zeta, ddof=2) / (1-b^2))` (`ddof=2`: o AR(1) estima 2 parâmetros sobre 59 pares, 57 graus de liberdade);
- `half_life = -ln(2) / ln(b)` em pregões;
- `s_score = (X_intra[D] - m) / sigma_eq`.

Executar ADF sobre os mesmos 60 estados históricos até D−1 com `maxlag=0`, `regression='c'`, `autolag=None` (consistente com o AR(1) sem defasagens adicionais; `maxlag=1` só consumiria graus de liberdade). O critério é o p-valor do `adfuller`; a implementação vetorizada da §1.5 deve reproduzi-lo para T = 50, 60 e 70 (teste pendente). Não incluir `X_intra[D]` no ajuste nem no ADF. O ajuste é inválido se algum dado for não finito, `b<=0`, `b>=1`, `Var(zeta)<=0` ou `sigma_eq<=0`; não substituir por zero.

**Hipótese estatística a validar:** a trajetória `X` é uma soma cumulativa de retornos residuais preditivos e pode comportar-se como passeio aleatório. AR(1) e ADF em janela curta não provam um processo OU. V9 define um protocolo candidato em `VALIDATION_SPEC.md` §6.1 e `config.yaml` → `validation.ou_placebo`: para cada cenário nulo, gerar 1.000 trajetórias independentes de 252 sessões, aplicar a pipeline de admissibilidade OU e pontuar apenas a última decisão válida de cada trajetória; a unidade de análise é a trajetória, evitando tratar janelas sobrepostas como observações independentes. Cenários primários: passeio aleatório com inovações Gaussianas e passeio aleatório com inovações t(5) padronizadas. Para cada cenário, exigir que o limite superior unilateral exato de 95% da taxa de aceitação falsa não exceda 5%, equivalente a no máximo 38 aceitações em 1.000 no critério binomial definido. Controles positivos são processos OU conhecidos com meia-vida de 3, 7 e 15 sessões; medir o poder e a taxa de sinais de entrada separadamente. O protocolo e os critérios de poder precisam de aprovação humana registrada em D-021 antes da execução oficial; até lá, harness e fixtures podem ser implementados, mas o gate permanece `BLOCKED`. Não escolher/alterar limiar após ver resultados. Se o placebo falhar, não ajustar filtros para forçar aprovação. Reportar também autocorrelação lag 1 de `epsilon_fech` como diagnóstico, sem alterar regras.

### 3.6 Critérios de entrada — todos obrigatórios

1. `3 <= half_life <= 15` sessões, equivalente aproximadamente a `0.7937 <= b <= 0.9548`.
2. ADF sobre os 60 estados históricos `X[D-60]..X[D-1]`: `adfuller(X_hist, maxlag=0, regression='c', autolag=None)`, `p <= 0.10`. Versão de Statsmodels é fixada; a implementação vetorizada deve reproduzir este p-valor (§1.5).
3. `R²_centered >= 0.30`, calculado no ajuste histórico de 60 retornos com constante até D−1.
4. `abs(beta_sector_60 - beta_sector_120) <= 0.30` e `abs(beta_spy_60 - beta_spy_120) <= 0.35`.
5. `abs(epsilon_intra[D]) < 5 * std(epsilon_fech[D-59..D-1], ddof=1)`. A distribuição histórica contém resíduos preditivos de fechamento; não inclui `epsilon_intra[D]` no denominador.
6. Todos os dados usados são finitos, têm timestamps corretos e passaram pela qualidade mínima.

Os limites-base permanecem em ADF 0,10 e R² 0,30. Eles não são declarados ótimos; são uma hipótese congelada escolhida para não ampliar o funil sem evidência. Permanecem hipóteses congeladas e podem falhar legitimamente no Portão 1.

### 3.7 Entrada e saída

Entrada: `-3.00 < s_score <= -1.25`, critérios da §3.6 e filtros da §4 satisfeitos. `entry_s_floor` (-3.00) é apenas uma guarda contra outliers extremos e é um parâmetro independente do stop de sinal.

**Régua congelada.** Na decisão de entrada em D, persistir `s_entry` (calculado com `X_intra[D]`), `sigma_eq0`, `half_life0` e a data D. Depois do fechamento de D (rotina Close+10), calcular e persistir `tail_D = epsilon_fech[D] - epsilon_intra[D]` (resíduo dos últimos 40 minutos, com os coeficientes de D). A régua não é recalibrada durante a posição. Em cada sessão de avaliação `t > D`:

`s_frozen[t] = s_entry + ( tail_D + sum_{u=D+1}^{t-1} epsilon_fech[u] + epsilon_intra[t] ) / sigma_eq0`

A soma é vazia em `t = D+1`. A expressão é algebricamente igual a `(X_intra[t] - m0) / sigma_eq0` com o estado explícito partindo de `X[D-1]`; o teste de equivalência da §1.5 cobre este caso, inclusive `tail_D`. A régua impede que alvo e stop se movam junto com a média móvel e remove a assimetria de distância ao stop entre entradas diferentes. Substitui o recálculo diário anterior e conta como novo trial no DSR.

Saídas, avaliadas no pipeline diário usando `P_exit_eval` para stop de preço e o sinal calculado na mesma data; prioridade: **stop de preço > stop de sinal > alvo > stop de tempo** (o alvo precede o tempo para que um trade que atingiu o alvo não gere cooldown):

1. Preço: `P_exit_eval <= 0.90 * preço_médio_real_de_entrada`. `P_exit_eval` é o midpoint (`(bid+ask)/2`) da última cotação IEX válida e não cruzada no instante de avaliação; deve ter fonte, timestamp e idade registrados e respeitar `data.max_quote_age_seconds`. Se estiver ausente/stale, o stop de preço fica sem avaliação nessa sessão, gera evento operacional e bloqueia novas entradas até recuperar dados; não substituir silenciosamente por `P_signal_ref`.
2. Sinal: `s_frozen <= s_entry - stop_delta_s` (`stop_delta_s = 1.5`, pré-registrado, não otimizado).
3. Alvo: `s_frozen >= -0.50`.
4. Tempo: número de sessões completas decorridas desde a sessão de entrada `>= ceil(min(2*half_life0, 15))`. Sessão de entrada conta como 0 sessões decorridas.

Na custódia não se reexecuta AR(1)/ADF nem se revalida R²/beta/choque. Se `tail_D`, `epsilon_fech[u]` ou `epsilon_intra[t]` ficarem indisponíveis (lacuna), alvo e stop de sinal ficam suspensos até a posição fechar; stop de preço e de tempo continuam ativos. A posição pode, portanto, sair por stop de preço/tempo mesmo com sinal indisponível.

Stop de preço é observado uma vez ao dia, não é stop residente nem protege de gaps ou queda intradiária. Documentar esse risco.

### 3.8 Cooldown e piramidação

Proibido comprar um ticker com posição aberta, compra aberta/pendente/desconhecida ou cooldown ativo. Não piramidar. Após uma saída integral por stop de preço, sinal ou tempo, iniciar cooldown de 5 pregões; saída integral por alvo não gera cooldown. Se houver saída parcial, cooldown e motivo final só se consolidam após a posição ficar zerada. Contar pregões pelo calendário, não dias corridos.

---

## 4. Filtros determinísticos

1. **Balanços:** bloquear se uma sessão de reação de balanço conhecida na data estiver entre D e `D + ceil(min(2*half_life, 15))` sessões; também bloquear se a reação ocorreu nos três últimos pregões, incluindo D. Horário desconhecido implica janela conservadora. Falha de agenda ou histórico necessário ausente bloqueia novas entradas. No backtest formal, usar somente calendários conhecidos à época.
2. **Liquidez:** fechamento bruto de D−1 ≥ US$ 10 e média de 20 sessões do `close_raw * volume` ≥ `filters.min_dollar_volume_20d` (US$ 50 milhões). Em `FORMAL`, `volume` precisa ser SIP validado. Em paper `EXPLORATORY`, pode ser a coluna de volume do Tiingo EOD Composite apenas após auditoria M2c e aprovação humana específica. Sem essa fonte validada/aprovada, bloquear ordens da estratégia e manter `shadow`; nunca usar volume IEX como proxy.
3. **VIX de D−1:** `<30 -> m_VIX=1`; `30..40` inclusive -> `0.5`; `>40 -> 0`. VIX ausente/desatualizado bloqueia novas entradas.
4. **Capacidade:** máximo 5 posições abertas ou com saída ainda não confirmada como executada; máximo 2 posições por setor GICS; exposição setorial de acordo com §8.
5. **Operacional:** ativo `tradable` e `fractionable` no cadastro atual da Alpaca, ticker válido, barra atual disponível, sem cooldown e sem discrepância crítica. Essa elegibilidade atual só é usada para execução atual, nunca para selecionar retrospectivamente o universo.

Se `m_VIX=0`, `HALT`, `KILL`, conciliação divergente, ordem de estado desconhecido, orçamento de risco indisponível ou dado crítico ausente, não abrir posições novas. Saídas e monitoramento seguem §8–9, exceto sob `KILL`, que bloqueia todas as submissões automáticas.

---

## 5. Seleção, vagas e auditabilidade

1. Processar saídas de posições existentes primeiro; isso não libera vaga até o preenchimento e conciliação confirmados.
2. `vagas = max(0, 5 - posições_abertas - compras_pendentes - compras_de_estado_desconhecido)`. Saídas pendentes ainda contam como posição aberta. Se zero, não buscar compras, mas completar monitoramento/saídas.
3. Candidatos que passaram sinais e filtros são ordenados por `p_calibrada` decrescente quando meta-modelo ativo; senão, por `s_score` crescente (mais negativo primeiro). Desempate: maior média de volume financeiro de 20 pregões; ticker alfabético.
4. Percorrer candidatos: meta-modelo quando ativo -> sizing -> teto setorial -> reserva de caixa -> ordem. Uma vaga só é reservada quando intenção de compra persistida. A reserva de caixa é cumulativa dentro do lote.
5. Registrar cada candidato e cada rejeição com código enumerado e valores relevantes: etapa, causa, timestamps, dados de decisão, modelo e hash de config. Evitar logs genéricos sem causa.

---

## 6. Meta-modelo LightGBM

### 6.1 Evento e rótulo

Evento de treino = sinal que passou em §3.6 e nos filtros da §4 antes da alocação de vagas, desde que todos os dados de features estejam válidos. Para cada evento, simular uma operação contrafactual independente com as regras e o modelo de execução de §10, sem ignorar custos nem deslistagem. `y=1` se o P&L líquido final for estritamente positivo; caso contrário `y=0`. Descartar eventos cujo desfecho ainda não seria conhecido na fronteira temporal do treino.

O rótulo deve usar as mesmas regras de saída de §3.7, a mesma convenção de dividendos e custos, e preços/fills temporalmente possíveis. Se não houver dados de fill com qualidade suficiente, o meta-modelo pode ser testado em DEV, mas não pode validar o Portão 1.

Pesos: unicidade média de eventos concorrentes no tempo. Registrar pesos individuais, soma dos pesos e tamanho efetivo `N_eff=(sum(w)^2)/sum(w^2)`. Descrever no código a unidade de concorrência e validar o cálculo em fixtures.

### 6.2 Features exatas (17)

`s_score`, `half_life_sessions`, `sigma_eq`, `r2_centered`, `beta_spy`, `beta_sector`, `atr14_over_price`, `realized_vol_5d`, `realized_vol_20d`, `realized_vol_60d`, `vix_d1`, `vix_change_5d`, `relative_return_sector_5d`, `relative_return_sector_20d`, `relative_return_spy_5d`, `relative_return_spy_20d`, `log_dollar_volume_20d`.

Definições congeladas das features:

- `s_score`, `half_life_sessions`, `sigma_eq`, `r2_centered`, `beta_spy`, `beta_sector`: resultados da §3 calculados no instante da decisão; os betas/R² de ajuste usam retornos até D−1, enquanto `s_score`/estado corrente inclui `r0`.
- `atr14_over_price`: true range diário baseado em OHLC bruto em base split-consistent; ATR de Wilder de 14 sessões até D−1 dividido por `close_raw[D-1]`.
- `realized_vol_Nd` para N=5,20,60: desvio-padrão amostral (`ddof=1`) dos últimos N retornos logarítmicos total-return completos até D−1, multiplicado por `sqrt(252)`.
- `vix_d1`: último `VIXCLS` de D−1 disponível às 10:00 ET em D. `vix_change_5d = VIX[D-1]/VIX[D-6]-1`; denominador ausente/zero invalida essa feature.
- `relative_return_sector_Nd` e `relative_return_spy_Nd`, N=5,20: soma dos log-retornos do ativo nos N intervalos terminando em `P_ref` (N−1 retornos diários completos mais `r0`) menos a soma correspondente do ETF/SPY, todos na mesma convenção de retorno total.
- `log_dollar_volume_20d`: logaritmo natural da média de 20 sessões de `close_raw * volume` até D−1, usando exatamente o mesmo snapshot OHLCV e a mesma fonte do filtro de liquidez (§4), sem misturar feeds para formar o produto: volume SIP em `FORMAL`, ou preço/volume do Tiingo EOD Composite explicitamente aprovado e rotulado `EXPLORATORY` na campanha paper.
- Removidas na V6 por dependerem de fontes históricas PIT não verificadas: `sessions_since_last_earnings` e `log_market_cap`. Podem retornar em versão futura se houver fonte auditada.

Toda feature traz fórmula, unidade, fonte, timestamps e razão de nulo. ATR/volatilidades terminam em D−1; somente features de retorno relativo indicadas acima incluem `r0`. Valores ausentes em features não essenciais podem permanecer nulos e ser tratados pela ramificação nativa do LightGBM, mas a razão de ausência é registrada; dados críticos para calcular sinal/filtro tornam o evento inelegível. Não imputar silenciosamente.

### 6.3 Treino temporal

Parâmetros base congelados: `objective='binary'`, `max_depth=3`, `num_leaves=7`, `min_child_samples=100`, `learning_rate=0.03`, máximo de 300 iterações, `early_stopping_rounds=20`, `subsample=0.7`, `subsample_freq=1`, `colsample_bytree=0.7`, `seed=42`, `deterministic=true`, CPU e número de threads fixos; escolher e fixar `force_col_wise` ou `force_row_wise` de acordo com benchmark. Fixar versão LightGBM.

Agrupar eventos por **data de entrada**; nunca dividir eventos do mesmo pregão entre partições. Dentro de cada janela histórica de 36 meses, gerar previsões OOF por validação temporal expanding-window em pelo menos 5 blocos cronológicos. Cada modelo de fold só treina em eventos que já teriam desfecho antes da fronteira, com purging completo de vidas/rótulos que cruzem a fronteira e embargo de 5 pregões. Dentro de cada fold, usar uma validação cronológica posterior para early stopping. Escolher o número final de iterações como a mediana dos `best_iteration` dos folds válidos; treinar o modelo final com essa quantidade fixa de iterações usando todos os eventos maduros permitidos na janela. As previsões OOF são usadas para calibrar probabilidade, nunca as previsões in-sample do modelo final.

`p_base` é a prevalência ponderada de rótulos positivos no conjunto de treino, **não acurácia do classificador**. As probabilidades do LightGBM não podem ser tratadas como calibradas por padrão. Ajustar um calibrador predefinido (Platt/logístico) nas previsões OOF, com pesos consistentes e somente dados da janela de treino; congelá-lo para o bloco OOS. Se a calibração for instável, faltar classe ou houver poucas previsões OOF válidas, meta-modelo inativo. Nenhuma decisão pode usar rótulos OOS para calibrar o modelo do mesmo bloco. Reportar, por janela de treino, o número de datas de entrada únicas e de clusters de entrada (datas a até 5 pregões umas das outras) ao lado de `N_eff` temporal; o critério de ativação continua dependendo apenas de `N_eff`.

### 6.4 Ativação e multiplicador

Ativar somente se a janela de treino de 36 meses tiver pelo menos 1.500 eventos válidos **e** `N_eff >= 500`, ambas as classes existirem em quantidade suficiente para treino/validação e a calibração temporal for válida. Caso contrário, `m_meta=1` e ranking por `s_score`; reportar o motivo de desativação. O limiar de 1.500 é conservador herdado da v2; `N_eff>=500` é uma condição adicional de segurança inicial, registrada como escolha de engenharia, não garantia estatística universal.

Com `p` calibrado e `p_base` como prevalência positiva ponderada:
- `p < p_base`: `m_meta=0`;
- `p_base <= p < p_base + 0.05`: `m_meta=0.5`;
- `p >= p_base + 0.05`: `m_meta=1`.

Retreino semestral no início de cada bloco walk-forward. O relatório apresenta AUC/PR-AUC apenas como métricas auxiliares, prevalência, calibração, Brier score, distribuição das probabilidades, taxa de desativação e tamanho efetivo. Nenhuma métrica isolada prova vantagem financeira.

---

## 7. IA e veto qualitativo — fora do runtime V9

A V9 não implementa cliente, schema, prompts, regras nem chamadas de veto LLM, e não coleta notícias para uso na decisão. Isso reduz custo, dependências e resultados não reprodutíveis sem alterar a hipótese quantitativa atual, que não dependia desse veto. Reintrodução futura exige nova versão, hipótese/trial registrado, orçamento aprovado, análise de segurança e aprovação humana; não adicionar interfaces ou dependências antecipadamente.

---

## 8. Sizing, portfólio e circuit breakers

### 8.1 Volatilidade EWMA

Retornos diários logarítmicos do ativo até D−1. Inicializar `var_d` pela variância amostral (`ddof=1`) dos primeiros 30 retornos diários válidos. Para cada novo retorno observado `r_t`, atualizar `var_d_t = 0.94 * var_d_(t-1) + 0.06 * r_t^2`; `var_d_t` só é usado depois que `r_t` se tornou disponível. No instante D, usar apenas retornos completos até D−1. Volatilidade anualizada: `sigma_i = sqrt(252 * var_d)`. Testes manuais fixam ordem e índices. Variância não finita, nula ou dados insuficientes tornam o ticker inelegível.

### 8.2 Peso e combinação de multiplicadores

`w_base = min(0.25, (0.12 / sqrt(5)) / sigma_i)`.

`m_total = m_meta * m_VIX * m_DD`; cada multiplicador deve pertencer a `{0, 0.5, 1}`. A multiplicação independente é a regra congelada; **não substituir por `min()`** para evitar ordens pequenas. `w = w_base * m_total`. A V9 não inclui multiplicador de veto LLM.

A posição pretendida em dólares é `w * NAV`. É referência de dimensionamento, não garantia de US$ 100–225 por posição. Nunca elevar o peso para alcançar mínimo operacional. Se a ordem ficar abaixo de US$ 25, descartar a **entrada** e registrar causa; o mínimo não impede a saída integral de posição pequena.

### 8.3 Ordem dos limites

1. Peso pela fórmula.
2. Teto de 25% do NAV por ativo.
3. Teto de 40% do NAV por setor, contando posições existentes a mercado; reduzir proporcionalmente só compras novas.
4. Exposição bruta total ≤100% do NAV.
5. Caixa liquidado disponível após deduzir **todas** as reservas de compra pendentes e de estado desconhecido; ordens propostas no mesmo lote reservam caixa antes de calcular a próxima.
6. Arredondar quantidade para baixo a quatro casas decimais como regra v1; testar contra mínimo/precisão efetivamente aceita pela API. Não aumentar quantidade após arredondamento.
7. Se notional < US$ 25, descartar entrada. Posições existentes não são vendidas para abrir espaço.

Definir `NAV` a partir de caixa + valor de mercado de posições + recebíveis/pagamentos aplicáveis, reconciliado com a corretora. Distinguir caixa liquidado, compras reservadas, ordens ativas, vendas não liquidadas e buying power; para novas compras vale caixa liquidado menos reservas. Incerteza no caixa bloqueia entrada.

A meta de volatilidade de 12% é aproximação por posição sob hipótese de baixa correlação, não garantia de volatilidade da carteira. Reportar volatilidade realizada da carteira e exposição correlacionada; v1 não vende posições existentes para corrigir sobre-exposição.

### 8.4 NAV unitizado e circuit breakers

Calcular TWRR por unidade: capital inicial cria unidades; cada fluxo externo cria/resgata unidades pelo valor unitário imediatamente antes do fluxo. Retorno diário vem da variação do valor unitário, isolando aportes/saques. Registrar fluxo com UTC, valor, moeda e fonte.

- Perda diária do índice unitizado >2%: bloquear novas compras na sessão seguinte.
- Drawdown desde o pico de referência ≥10%: `m_DD=0.5` até drawdown <5% (histerese congelada no motor paper e no backtest).
- Drawdown ≥20%: criar `HALT` atomicamente; bloquear novas compras, manter monitoramento e permitir saídas paper autorizadas. Em campanha paper, a remoção de `HALT` exige ação humana auditada após no mínimo 20 sessões e reconciliação; não há remoção automática em paper.
- `KILL`: antes de submissão, bloquear qualquer compra ou venda automática; solicitar cancelamento de todas as ordens abertas (compra e venda) e esperar confirmação/reconciliação. Posições ficam para decisão humana. Se cancelamento estiver pendente/desconhecido, permanecer bloqueado e alertar; não declarar KILL concluído sem confirmação.

**Retomada após HALT.** No backtest, a retomada simulada pode ocorrer automaticamente após no mínimo `risk.halt_min_resume_sessions` (20) pregões. Em paper, a retomada exige remoção humana auditada após o período mínimo, reconciliação e verificação de segurança. Ao retomar, o **pico operacional de referência** usado por `m_DD` e HALT é re-baselinado para o NAV unitizado do momento (`risk.halt_rebaseline_peak: true`). O drawdown máximo reportado no Portão 1 continua medido sobre o pico histórico real, sem reset, e o número de eventos HALT é reportado. Divergência de reconciliação bloqueia novas compras.

### 8.5 Atribuição de P&L (diagnóstico; não altera ordens)

Duas séries de resíduo distintas, nunca misturadas:

- `epsilon_fech` / `epsilon_intra` (sinal, §3.4): coeficientes prequential, reajustados todo dia.
- `e_attr` (atribuição): coeficientes `alpha0`, `beta_spy0`, `beta_sector0` ajustados uma única vez no dia da decisão (60 pares até D-1, mesma regressão da §3.4), mantidos fixos durante o trade e aplicados aos retornos totais do ativo, do SPY e de `r_sector_perp` (série prequential da §3.3).

Para cada trade, particionar o intervalo [fill de entrada, fill de saída] em pernas: entrada (fill até o fechamento de D), sessões inteiras e saída (fechamento anterior até o fill de saída). Em cada perna, `r_asset = alpha0*f + beta_spy0*r_spy + beta_sector0*r_sector_perp + e_attr`, com `f` = minutos decorridos na perna / minutos da sessão (1 em sessões inteiras; ajustar early close). Componentes de preço: `M = sum(beta_spy0*r_spy)`, `S = sum(beta_sector0*r_sector_perp)`, `A_price = sum(alpha0*f + e_attr)`. Definir `R_log_price = ln(P_fill_saida/P_fill_entrada)` e `D_log = R_log_bruto - R_log_price`, derivado dos dividendos brutos por ação efetivamente creditados no intervalo. Assim `M+S+A_price=R_log_price` e `M+S+A_price+D_log=R_log_bruto`; não forçar dividendos dentro de `e_attr`.

Testes obrigatórios:

1. **Fechamento em log:** ambas identidades fecham até 1e-9 para trades sem dividendos, um/múltiplos dividendos, lacunas e early closes; retornos de ativo/setor/mercado usam convenção compatível.
2. **Reconciliação monetária:** o ledger deve corresponder ao valor de saída mais dividendos em caixa, menos notional de entrada, retenção e custos, até US$ 0,01/trade e erro relativo ≤ 1e-6 agregado. Modelar dividendos como cashflows efetivos, sem supor reinvestimento não documentado.

Reportar `M`, `S`, `A_price`, `D_log` por trade e acumulados. Nenhum hedge é executado; decomposição é diagnóstico. Reportar também: fração dos candidatos descartada por ordem mínima (<US$ 25) e por tetos, volatilidade realizada da carteira, correlação média entre posições simultâneas e número de eventos HALT.

---

## 9. Execução e máquina de estados de ordens

### 9.1 Cotações e preços

Distinguir `P_signal_ref` (barra usada pelo sinal), `P_exit_eval` (midpoint da última cotação IEX válida, não cruzada e com idade ≤ `data.max_quote_age_seconds`, usado exclusivamente para o gatilho diário do stop de preço) e `P_quote_submit` (bid/ask IEX usado imediatamente antes da ordem), cada um com timestamp/fonte/idade. `P_exit_eval` aciona o gatilho, não é promessa de preço de fill; se ausente/stale, registrar falha de avaliação e bloquear novas entradas até recuperar dados. Cotação de submissão com mais de 5 segundos, inválida, cruzada ou sem mercado regular válido bloqueia novas compras. A regra de spread relativo acima de `execution.max_spread_pct` ou midpoint desviado acima de `execution.max_midpoint_deviation_from_signal_pct` de `P_signal_ref` bloqueia a compra; registrar cada motivo. Essa verificação não transforma IEX em NBBO nem garante melhor preço nacional.

Limite de compra = `ask_IEX * 1.001`; limite de venda = `bid_IEX * 0.999`, quantizado com `Decimal` segundo incremento de preço aceito; arredondamento conservador: compra para cima, venda para baixo. Revalidar preço e quantidade antes do envio. Um limite é preço máximo/mínimo aceitável, não garantia de fill.

### 9.2 Compatibilidade de ordens fracionárias

A documentação da Alpaca para ordens fracionárias precisa ser revalidada na integração. Qualquer divergência documental não pode ser resolvida por suposição: M2b deve testar, com credenciais paper atuais, compra e venda fracionárias `limit/day` no horário regular, inclusive cancelamento e fills parciais. Se não for suportado, parar M2b e pedir decisão humana; **não fazer fallback silencioso para market nem alterar o modelo de risco**.

A quantidade v1 tem até quatro casas por decisão interna, sujeita a validação de precisão/mínimo da API. Sem fallback automático para ações inteiras.

### 9.3 Estado, idempotência e reconciliação

Antes da chamada externa, persistir ordem-intenção com ID determinístico derivado de conta/ambiente, data, ticker, lado, motivo e sequência. O mesmo retry usa o mesmo `client_order_id`. Estados mínimos: `CREATED`, `SUBMITTING`, `SUBMISSION_UNKNOWN`, `ACCEPTED`, `PARTIALLY_FILLED`, `FILLED`, `CANCEL_REQUESTED`, `CANCELED`, `REJECTED`, `EXPIRED`, `RECONCILIATION_ERROR`.

Se houver timeout após submissão, marcar `SUBMISSION_UNKNOWN`; consultar a corretora pelo `client_order_id` antes de qualquer reenvio. Nunca presumir que timeout significa rejeição. Estado desconhecido ocupa vaga e reserva o notional máximo plausível. Aplicar o mesmo princípio a cancelamentos e vendas emergenciais.

Antes de qualquer lote, consultar estado atual de posições, caixa, ordens abertas e fills recentes da corretora. Conciliação considera eventos manuais, depósitos/retiradas, splits, dividendos e alterações corporativas. Divergência não explicada bloqueia novas compras até correção auditada. Impedir duas instâncias de motor simultâneas com lock de processo/lease durável.

### 9.4 Rotina diária (offsets relativos ao fechamento oficial)

O dispatcher usa `America/New_York` e calendário de bolsa, respeita DST/early close e fica ocioso entre tarefas. Não consulta a API fora das janelas programadas. Se uma janela já passou após reboot, grava `MISSED_WINDOW` e não envia ordens retroativas. A estratégia não calcula sinais continuamente. A campanha paper não usa volume IEX como proxy automático de `volume_sip`; sem fonte gratuita aprovada para os insumos críticos (inclusive liquidez), ordens da estratégia permanecem bloqueadas em `shadow`.

- **06:00 ET:** ingerir dados D−1, ações corporativas, constituintes/holdings disponíveis e agenda; validação de qualidade.
- **10:00 ET:** VIX D−1, retries limitados até 15:00; dado ausente bloqueia novas entradas.
- **Close−40 min:** barra de um minuto de referência. Em pesquisa `FORMAL`, usar fonte SIP auditada; na campanha paper, usar somente o feed gratuito aprovado (por padrão IEX), salvar origem/feed/timestamp e declarar divergência de metodologia. Nunca chamar IEX de SIP.
- **Close−22 min:** pipeline em lote: validar dados/cotação, saídas, sinais, filtros, seleção, meta-modelo quando ativado, risco e reservas de caixa. Se os dados críticos não chegarem dentro do deadline, não comprar.
- **Close−15 min:** buscar cotação IEX recente, construir limites e submeter ordens válidas. Reavaliar cotação se tiver envelhecido. Cada ordem persistida antes do POST.
- **Close−2 min:** para saída urgente ainda não executada, pedir cancelamento da limitada; aguardar confirmação. Só após confirmar cancelamento e atualizar quantidade disponível, submeter market para quantidade restante enquanto mercado regular estiver aberto. Se não houver confirmação/tempo de execução, não criar ordem duplicada: alertar, manter estado desconhecido e exigir intervenção. Não prometer que a posição será liquidada antes do fechamento.
- **Close+5 min:** consultar o estado terminal das compras não preenchidas e reconciliar. Ordens `day` normalmente expiram no fechamento; só solicitar cancelamento se a corretora ainda reportar a ordem como aberta e a API permitir. `EXPIRED` é desfecho válido e não é erro de conciliação. Saídas não devem ser carregadas automaticamente para D+1.
- **Close+10 min:** conciliação de posições, ordens, caixa, execuções e ações corporativas; divergência bloqueia compra.
- **Close+15 min:** relatório auditável e heartbeat.

Para early close, calcular todos os horários usando o fechamento oficial da sessão. O agendador deve garantir um deadline global para cada lote, lidar com rate limits e medir latência total. Se perder o horário, registrar `MISSED_WINDOW` e não operar retroativamente.

### 9.5 Risco de gap e emergência

Stops de estratégia são avaliados na janela diária e não ficam residentes na corretora nesta versão. Há risco de gap, suspensão, API indisponível ou fill não concluído. Monitorar ordens/posições após a sessão se houver estado pendente; não há polling contínuo quando tudo está reconciliado. A política não garante liquidação a preço determinado nem antes do fechamento. Qualquer posição residual após falha deve disparar alerta, congelar novas entradas e exigir revisão. Paper não elimina risco de gap nem replica filas, market impact ou slippage real.

O relatório de stress calcula choques de -10%, -20% e -30% no preço de abertura de posições existentes, individualmente, por setor e simultaneamente na carteira, comparando o impacto resultante no NAV com o NAV anterior ao choque. Com `risk.max_weight_per_asset=0.25`, uma queda de 20% em uma única posição de 25% produz aproximadamente -5% do NAV antes de custos. Esse limite de peso não garante uma perda máxima de 5%, pois o gap pode superar 20% e várias posições podem cair juntas. A V9 preserva 25% como regra da hipótese; mudar para 20% para buscar impacto de ~4% exige decisão humana, versão de hipótese e repetição dos testes/backtests afetados.

---

## 10. Validação científica e portões

A validação, o benchmark, as métricas, o bootstrap, as variações de sensibilidade e os critérios de Portão 1–3 são definidos em [`VALIDATION_SPEC.md`](VALIDATION_SPEC.md). Esse arquivo é a fonte de verdade para os portões. Nenhum gate pode ser implementado apenas na UI ou decidido por um teste de software.

**Regras normativas de validação (detalhadas em `VALIDATION_SPEC.md`):**

- Resultados do Portão 1: `PASS`, `PASS_EXPLORATORY`, `NOT_PROVEN`, `FAIL`, `INCONCLUSIVE`.
- `BAR_PROXY` com regras de fill explícitas e custo efetivo maior; rótulo "baixa fidelidade, potencialmente otimista".
- Sharpe e benchmark em excesso sobre DTB3 convertida em retorno diário; drawdown do gate sobre o pico real, sem o reset pós-HALT.
- Simulação contínua entre blocos, com cada trade atribuído ao bloco em que fecha; períodos e lockbox conforme §1.7.
- DSR por hipótese única (`hypothesis_hash`); sensibilidade 8 de 9 por contagem inteira.
- Calibração do próprio gate antes do primeiro run `official`.

## 11. Configuração: contrato normativo

A fonte única dos valores numéricos é [`config.yaml`](config.yaml). Esta SPEC define semântica, unidades e invariantes; `VALIDATION_SPEC.md` define cálculos e gates. Testes de consistência devem falhar se valores congelados divergirem entre os arquivos; não duplicar YAML aqui.

Requisitos do validador:

- Rejeitar chaves ausentes/desconhecidas, valores fora de faixa, segredos em configuração e modo diferente de `backtest`/`paper`.
- `app.live_enabled` deve ser `false`; o cliente Alpaca usa `paper=True` e host fixo paper. Nenhuma URL live é configurável e não há caminho live no código.
- `paper.campaign_enabled` e `paper.strategy_orders_enabled` começam `false`; a ativação exige aprovação humana e registro da campanha.
- Credenciais vêm de arquivo/ambiente protegido do serviço, nunca de `config.yaml`, Cline, Git, log ou relatório.
- `data.paper_runtime_feed` identifica o feed real (IEX por padrão para Paper Only). `data.formal_research_requires_sip` aplica-se à pesquisa retrospectiva formal; não trocar feed silenciosamente. `paper.require_validated_liquidity_data=true`, `paper.allow_iex_volume_as_sip_proxy=false` e `paper.allow_exploratory_composite_volume=false` por padrão bloqueiam ordens da estratégia se a fonte de volume exigida para o modo da campanha não estiver validada e aprovada.
- `backtest.quote_trade.participation_cap` e `backtest.bar_proxy.participation_cap` são parâmetros distintos, versionados e registrados como hipótese.
- `gates.g1` reproduz `VALIDATION_SPEC.md`, incluindo os cinco status. `gates.g2` avalia confiabilidade operacional separada da evidência científica. `gates.g3.active` permanece `false`. A configuração `backup` exige armazenamento de snapshots/ledger em Object Storage Always Free (ou recurso gratuito equivalente auditado), com retenção limitada, teste de restauração e bloqueio de novas ordens se o backup obrigatório falhar; não incluir segredos nem dados brutos sem auditoria de licença.
- Scheduler idempotente: cada etapa tem chave por sessão; janela perdida é registrada, não executada retroativamente. Fora de eventos agendados não há polling de dados/sinais; checagens adicionais só ocorrem com ordens/posições pendentes ou reconciliação incompleta.

## 12. Backlog de pesquisa (NÃO implementar na V9)

Itens deliberadamente fora desta versão para não alterar a hipótese-base além do decidido. Cada um só entra com nova hipótese registrada em `docs/decisions.md`:

- cesta setorial equal-weight ex-própria-ação (PIT) no lugar do ETF setorial;
- encolhimento/pooling de `b` e `sigma_eq` por setor;
- teste de autocorrelação negativa de `epsilon_fech` (variance ratio/ACF) como alternativa ao ADF (na V7 existe apenas como diagnóstico, §3.5);
- baseline simples de reversão de retorno residual para comparação;
- rótulo do meta-modelo por "alvo antes de stop" ou regressão do retorno líquido, e rótulo ajustado por beta;
- limiares de `m_meta` por quantis do OOF;
- dimensionamento por volatilidade da carteira ou teto de beta agregado.

Promovido a relatório na V7: tamanho efetivo por datas únicas de entrada no treino do meta-modelo (§6.3), ao lado de `N_eff` temporal.

## 13. Mapa de autoridade documental

- `config.yaml`: valores de configuração únicos.
- `SPEC.md`: hipótese, dados, matemática, risco e execução.
- `VALIDATION_SPEC.md`: métricas e gates.
- `IMPLEMENTATION_PLAN.md`: ordem, milestones e aceites.
- `AGENTS.md` e `.clinerules/01-project-safety.md`: trabalho e segurança.
- `VIBECODING_GUIDE.md`: checkpoints, aprovações e credenciais.
- `ORACLE_FREE_RUNBOOK.md`: implantação/execução sem recursos pagos.
- `docs/DATA_SOURCE_AUDIT.md` e `docs/decisions.md`: evidências e decisões.

## Limitações e critérios de parada

A auditoria de dados e os itens abertos estão em [`docs/DATA_SOURCE_AUDIT.md`](docs/DATA_SOURCE_AUDIT.md) e [`docs/decisions.md`](docs/decisions.md). Se um requisito de dados, execução ou licença não for verificável, o status do experimento precisa permanecer `EXPLORATORY` ou `INCONCLUSIVE`.

A validação não deve ser implementada como um conjunto de métricas dentro da UI. O motor produz métricas e decisão de gate; a UI apenas apresenta esses resultados.
