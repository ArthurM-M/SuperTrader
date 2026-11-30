# Plano de implementação V9 — paper trading, pesquisa e evidências

**Versão:** V9 · atualizado em 24/11/2026. Um milestone por tarefa, com testes e checkpoint humano. Runtime planejado em servidor doméstico Debian Trixie, sem gasto recorrente de nuvem ou serviços; os custos domésticos incrementais de energia e internet são considerados desprezíveis pelo proprietário e não são quantificados. Este pacote contém documentação, não o motor Python implementado.

## Princípios

1. A primeira entrega deve provar segurança, persistência e viabilidade operacional — não provar rentabilidade.
2. Validar a conta Alpaca Paper cedo, antes de construir todo o motor quantitativo. Read-only, teste de ordem e campanha são três autorizações distintas.
3. Demonstrar a viabilidade de dados gratuitos antes de declarar `FORMAL`; custo zero pode tornar o Gate 1 pleno impossível.
4. SQLite é o registro canônico para estado/eventos/campanhas/trials; Parquet guarda séries e snapshots; CSV é exportação determinística.
5. Backtest e paper compartilham a lógica decisória. Uma única estratégia, sem runtime LLM, sem serviços distribuídos e sem framework de provedores genérico.
6. Implementar matemática de referência antes de otimizações; medir desempenho e demonstrar equivalência antes de vetorizar/JIT.
7. Gate científico G1, prontidão dos dados e prontidão operacional G2 são independentes. Paper não prova vantagem financeira; `PASS_EXPLORATORY` é resultado, não objetivo garantido.
8. Nenhum milestone avança automaticamente. Se houver bloqueio, parar em `BLOCKED` com evidência e decisão solicitada.

## Fluxo de milestones

```text
M0  guardrails + config + ledger + testes sem rede
 -> M1  modelos PIT + storage + calendário/scheduler + qualificação do host Debian (timers desligados)
 -> M2a Alpaca Paper read-only no host aprovado
 -> M2b uma ordem paper limitada controlada + cancelamento
 -> M2c auditoria e seleção de fontes de dados gratuitas
 -> M3  matemática/estratégia de referência e testes sintéticos
 -> M4  risco + backtest + métricas + gates científicos
 -> M5  integração do motor com paper + eventos/métricas; campanha ainda desligada
 -> M6  hardening do host doméstico + backup/restore + recuperação; timers desligados
 -> M7  campanha shadow; depois, aprovação separada para paper_execution
 -> I1  cockpit -> I2 operação paper -> I3 pesquisa/auditoria/exportação
```

M1-B qualifica o computador doméstico real, sem habilitar timers nem guardar credenciais. M2a/M2b rodam nesse host depois de aprovação, para provar conectividade e compatibilidade real sem esperar pela pesquisa quantitativa. A indisponibilidade da máquina, energia ou internet deve gerar `MISSED_WINDOW`, sem execução retroativa.

G1 pleno permanece impossível sem os requisitos `FORMAL` e `QUOTE_TRADE`; o lockbox histórico permanece fechado até auditoria de contaminação. `DATA_READINESS`, `SCIENTIFIC_GATE` e `PAPER_OPERATIONAL_GATE` são avaliações separadas; `PASS_EXPLORATORY` não pode ser fixado como objetivo nem ativado por configuração. Se houver risco de look-ahead, dados inválidos, estado de ordem desconhecido ou falha de segurança, operar apenas `shadow`, sem ordens da estratégia.

## M0 — Scaffold, configuração, guardrails e ledger

**Escopo:** `pyproject.toml`/lockfile, schema de `config.yaml`, `.gitignore`, logging estruturado, hashes, SQLite WAL, tabelas append-only por política para campanhas/eventos/experimentos, exportação CSV determinística e lock de instância. Rejeitar `live` antes de rede/credenciais; não criar cliente LLM; começar com ordens/campanha desabilitadas.

**Aceite:** configuração ausente/extra/inválida falha; segredos não aparecem na configuração; `mode: live`, `live_enabled=true` e host não-paper falham antes de qualquer requisição; testes offline; trial classification/deduplicação; CSV reconstruível do SQLite; lock impede duas instâncias; nenhum caminho de submit live.

**Você aprova:** escopo da hipótese, capital de referência de US$ 900, configuração inicial sem ordens e lista de tabelas/eventos. Nenhuma chave necessária.

## M1 — Modelos PIT, persistência, calendário e qualificação do host

**Escopo M1-A (aceito):** entidades com `effective_at/published_at/available_at/ingested_at`, `as_of(t)`, identidade de instrumentos, ações corporativas, Parquet, calendário NYSE/DST/early close e scheduler idempotente.

**Escopo M1-B (pendente):** qualificar o computador doméstico Debian Trixie para os testes seguintes. Registrar hardware/armazenamento disponíveis, versão exata do Debian e Python 3.12 isolado sem substituir o Python do sistema, boot/restart, espaço livre, relógio sincronizado e conectividade de saída. Confirmar usuário de serviço sem privilégios, projeto sem segredos, ausência de serviços/timers habilitados, administração restrita à LAN ou acesso privado já aprovado, sem encaminhamento de portas nem UI exposta. Identificar destino de backup separado do host; nenhum segredo será inserido nesta etapa.

**Aceite:** injeção de dado futuro recusada; revisões não alteram consultas históricas antigas; DST/feriados/early close testados; uma etapa por sessão no máximo uma vez; janela perdida vira `MISSED_WINDOW`, sem catch-up; config/banco persistem após restart; nenhuma porta administrativa exposta.

**Aceite M1-B:** evidências sanitizadas dos itens acima; `swingtrade doctor`, `swingtrade calendar-check` e testes offline passam no host; serviço permanece desabilitado, sem credenciais, portas públicas ou timers. O destino de backup deve ser fora do computador e estar disponível sem novo gasto recorrente; sem meio independente de backup, manter o projeto bloqueado.

**Você aprova:** o computador e o método de acesso/backup antes de testes no host. Não comprar hardware/serviço, abrir portas públicas ou armazenar credenciais nesta etapa.

## M2a — Alpaca Paper read-only

**Escopo:** validar conta/credenciais/host/API e leitura de conta, relógio, mercado, posições/ordens e feed configurado. O cliente fixa `paper=True` e `https://paper-api.alpaca.markets`; não aceita URL definida pelo usuário. Nenhuma ordem nesta etapa.

**Antes do teste:** você confirma conta **Paper**, saldo atual e aprovação das consultas; só então insere `ALPACA_PAPER_KEY_ID` e `ALPACA_PAPER_SECRET_KEY` diretamente em `/etc/swingtrade/paper.env` no host via SSH. Segredos nunca passam por chat, Cline, Git, `config.yaml`, logs ou relatórios.

**Aceite:** chaves ausentes falham antes da rede; conta reportada é paper; o host não-paper é impossível; logs sanitizados; relógio/frescor/feed registrados; nenhum endpoint de ordem é chamado; resultado read-only exportado sem dados sensíveis.

**Você aprova:** plano de chamadas e campos antes do teste; depois inspeciona o relatório e confirma que não houve submit.

## M2b — Uma ordem paper controlada e cancelamento

**Escopo:** teste isolado da aceitação de uma ordem fracionária `limit/day` e seu cancelamento confirmado. Não executar a estratégia nem iniciar loop. Exigir sessão regular aberta. Imediatamente antes do POST, consultar a cotação latest do feed Paper IEX e exigir timestamp com no máximo `data.max_quote_age_seconds`; para compra, `limit_price` deve ser estritamente menor que o `ask`. Cotação ausente, inválida, cruzada, futura ou antiga bloqueia o POST. IEX não é NBBO: a cotação é um snapshot de um feed parcial e não garante que o mercado não se mova entre consulta e aceitação pela corretora.

**Aceite:** plano mostra símbolo, lado, quantidade, limite, notional, `client_order_id`, horário/validade e critério de parada; a intenção é persistida antes da chamada; retry usa mesmo ID; timeout vira `SUBMISSION_UNKNOWN`; consulta/reconciliação antes de retry; confirmação de cancelamento e evento terminal persistidos; nenhum fallback silencioso para `market`. Se a API rejeitar fractional `limit/day`, parar e abrir decisão — não alterar o modelo de execução.

**Você aprova explicitamente:** uma ordem de teste e cancelamento. Depois compara dashboard Alpaca, estado final da ordem e ledger. A aprovação não autoriza novas ordens nem campanha contínua.

**Aceito (2026-11-30, D-044):** a ordem Paper aprovada AAPL `buy` de `0.3` ação a
`USD 354` (`limit/day`) foi aceita, cancelada e reconciliada com o dashboard (filled
quantity `0.00`) e ledger. B-005 resolvido para esta compatibilidade observada. Evidência
detalhada e limites do aceite: [`../reports/M2b_EVIDENCE.md`](../reports/M2b_EVIDENCE.md).

## M2c — Auditoria de fontes de dados gratuitas

**Escopo:** verificar feed, endpoint, cotas, histórico, licença e timestamps da Alpaca; fontes gratuitas para barras/volume, quotes/trades históricos, constituintes/GICS PIT, earnings, ações corporativas, VIX e DTB3. Antes de qualquer backfill, gerar preflight de demanda por símbolo/mês, requisições, bytes e margem; gravar um ledger persistente de uso por provedor/endpoint e mês. Implementar somente adaptadores concretos selecionados após auditoria; um primário por dataset. Fallback apenas após prova e licença.

**Aceite:** matriz com URL oficial, data consultada, plano/endpoint, quota, licença, história, timestamps, cobertura por ano/universo/deslistados, exemplo sanitizado, hash e impacto em cada critério formal. Preflight estima símbolos únicos/mês, requisições/hora/dia, bytes e margem; ledger persistente reconstrói o uso observado. O job em lote falha se o limite não foi verificado ou se a demanda exceder 90% do limite confirmado; cache não contorna o limite de símbolos únicos. IEX da conta Paper Only não é SIP. Tiingo EOD Composite é candidato para filtro paper `EXPLORATORY`, sujeito a prova de acesso/campo/cobertura/licença/cota; nunca é SIP por inferência. Se o volume necessário não puder ser obtido gratuitamente, manter ordens da estratégia bloqueadas em `shadow`; não reduzir universo nem limite de US$ 50M em silêncio.

**Você aprova:** fornecedores, termos, quotas, cobertura, dados a persistir e rótulos `EXPLORATORY`/`FORMAL`. Tokens só são inseridos no host após o provedor específico ser escolhido, sua necessidade confirmada e sua inclusão aprovada.

## M3 — Núcleo matemático de referência e harness OU

**Escopo:** resíduos prequential, estado OU/AR(1), régua congelada, ADF, filtros e 17 features, sem I/O. Implementar referência primeiro. Vetorização/JIT só depois de benchmark e teste de equivalência.

**Aceite:** equivalência da régua em séries sintéticas/lacunas; ADF equivale à versão pinada do Statsmodels para T=50/60/70 e casos-limite; teste de truncamento sem look-ahead; regressões tratam variância baixa/colinearidade; harness do placebo OU executável em `dev`. O protocolo V9 define 1.000 trajetórias independentes por cenário nulo, 252 sessões por trajetória, uma única decisão pontuada no último timestamp, e limite superior unilateral Clopper–Pearson de 95% ≤5% (máximo 38 falsos aceites por cenário de 1.000). A execução oficial permanece bloqueada até a aprovação humana do critério mínimo de poder dos controles OU positivos e do pré-registro completo D-021.

**Você aprova:** fórmulas, tolerâncias, fixtures e limitações. Nenhuma chave externa necessária.

## M4 — Risco, backtest e validação científica

**Escopo:** carteira/sizing, HALT/KILL, máquina de estados, BAR_PROXY, fills parciais, ledger de P&L, TWRR, walk-forward/purging/embargo, S0–S8, bootstrap, DSR, placebo OU e de seleção, calibração de gate, stress test de gaps por ativo/setor/carteira, freeze e proteção do lockbox.

**Aceite:** sizing validado independentemente; caixa/exposição respeitados; fill usa dados posteriores à submissão; idempotência/timeout/cancelamento; `M+S+A_price=R_log_price` e `+D_log=R_log_bruto`; DTB3/conversão/unidades/staleness; cinco estados G1; stress tests de gaps de -10%, -20% e -30% para posição/setor/carteira; lockbox nunca lido antes de freeze/auditoria. Custo zero que inviabilize dados formais deve resultar em `INCONCLUSIVE`, não em flexibilização do critério.

**Você aprova:** relatório de gates, evidências, trials DSR e estado de contaminação do lockbox. G1 não habilita paper automaticamente nem permite alegar vantagem se falhar.

## M5 — Integração do motor paper e coleta operacional (desabilitada)

**Escopo:** conectar a mesma lógica decisória do backtest ao adaptador paper; persistir cada ciclo, inclusive ciclo vazio, candidatos e motivos de rejeição, decisões, intenção/estado de ordens, fills, latência, erros, fonte/feed/timestamp, NAV, TWRR, drawdown, custos simulados e hashes. Implementar relatórios diários e modo `shadow`. Não habilitar campanha nem timer de ordens.

**Aceite:** dados críticos stale/inválidos não geram ordens; qualquer evento tem origem/timestamp/run/config hash; reconciliação manual simulada e testes de restart não duplicam ciclo/ordem; papéis de Gate 1/2 são separados; retorno financeiro é `UNVALIDATED` enquanto G1 não aprovar. Falha do feed ou divergência bloqueia estratégia de ordens.

**Você aprova:** mapeamento campo→fonte, o que é financeiro versus operacional, limiares de alerta e amostra do relatório.

## M6 — Hardening do host doméstico, backup/restore e recuperação

**Escopo:** serviço sob usuário sem privilégios, arquivo protegido de segredos, limites RAM/disco, rotação de logs, watchdog simples, backup consistente em mídia/host fisicamente separado do servidor, política de retenção/cota, restore em diretório separado e timers `systemd oneshot` desabilitados. O destino deve ser uma opção já disponível e sem gasto recorrente aprovado; cópia local no mesmo host não qualifica como backup externo. Não expor serviço administrativo à Internet.

**Aceite:** backup consistente e restore verificam hashes/ledger; retenção cabe no destino; segredo não entra no backup; heartbeat stale detectado; restart recupera sem duplicação; divergência, backup/restore falho ou estado desconhecido bloqueia novas ordens; timers continuam desabilitados no fim do milestone. Registrar duração observada de restore e instante do último estado consistente (RTO/RPO observados), sem promessa fixa. Reconciliação de ordens, posições e fills com a Alpaca deve passar antes de reativar timers. Perda de energia, conexão ou host produz janela perdida sem catch-up.

**Você aprova:** permissões, método de acesso, destino/retenção de backup, restore e ausência de gasto recorrente; continuidade elétrica e de internet não é garantida.

## M7 — Campanha e evidências

**Etapa A — `shadow`:** executar agenda diária sem enviar ordens da estratégia; coletar ciclo vazio, dados, sinal, filtro, sizing proposto, latência, erro, relatório e hashes. Verificar sessões perdidas, restart, backup e persistência.

**Etapa B — `paper_execution`:** somente após revisar o ensaio `shadow`, o relatório de dados, reconciliação e riscos. Exige aprovação humana separada, configuração versionada e registro da campanha. Pode rodar mesmo se G1 não for `PASS` apenas quando os preflight de integridade/segurança passam; nesse caso resultados financeiros são `UNVALIDATED` e descritivos. Falha de dados/fill/look-ahead mantém `shadow`.

**Aceite:** cada etapa executada no máximo uma vez; `MISSED_WINDOW` não faz catch-up; métricas operacionais/financeiras persistidas; feed IEX rotulado; nenhuma ordem quando fonte de liquidez crítica não foi aprovada; campanha/sinais não habilitados sem aprovação registrada; relatório inclui negativos e limitações.

**Você aprova:** duração, saldo, limites, janelas, alertas, condições de parada e ativação explícita de ordens paper. A autorização não cria caminho live.

## Fase 2 — UI em três entregas (após aprovação de M7)

- **I1 — Fundação/cockpit:** navegação, consultas read-only, saúde do serviço/campanha/dados e estado vazio/stale.
- **I2 — Operação paper:** carteira, ordens, fills, funil de sinais, timeline, métricas operacionais e HALT/KILL via serviços de domínio autorizados. Sem envio de ordens manuais pela UI.
- **I3 — Pesquisa/auditoria:** backtests, variantes, cinco status G1, relatórios/hashes, auditoria e exportação sem segredos. A UI não calcula métricas/gates.

## Critério final

M0–M7 e I1–I3 têm aceite e aprovação próprios. Campanha paper pode produzir evidência operacional útil e resultado financeiro negativo; ambos devem ser preservados. Nenhum gate ou milestone autoriza capital real.
