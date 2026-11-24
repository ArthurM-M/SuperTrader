# VALIDATION_SPEC — V9

**Versão:** V9 · 24/10/2026 · alinhada à SPEC V9. Normativa para avaliação financeira. Valores numéricos: `config.yaml` é a fonte; os números aqui são os valores V9 e um teste de consistência deve falhar se divergirem. Só o motor calcula métricas e gates; a UI apenas exibe. Nenhum limiar muda depois de ver OOS ou lockbox: mudar limiar = nova hipótese (§10).

## 1. Convenções e períodos

- `r_t`: retorno simples diário do NAV unitizado (TWRR), líquido de custos e retenções; sessões NYSE; aportes neutralizados. `x_t = r_t - r_f,t`. Anualização: 252.
- Períodos (SPEC §1.7): DEV 2016-01-01..2018-12-31; OOS 2019-01-01..2025-06-30 (13 blocos semestrais completos, 2019H1..2025H1); LOCKBOX 2025-07-01..2026-10-23; FORWARD depois. `run_type` ∈ {dev, official, lockbox}; o carregador de dados recusa leituras além do limite do run.
- Simulação contínua no OOS: a carteira atravessa as fronteiras de bloco; só o meta-modelo é retreinado (rótulos maduros até a fronteira menos embargo). Cada trade pertence ao bloco em que fecha. Posições abertas em 2025-06-30 entram no NAV a mercado e ficam fora da contagem de trades. Só blocos completos entram nos critérios; retorno de bloco = produto de `(1+r_t) - 1`.
- Lockbox: uma única execução com `freeze.json` (commit limpo, hash de config, manifesto de dados, hash de hipótese) idêntico ao último `official`, após aprovação humana. A janela normativa é 2025-07-01 a 2026-10-23, conforme SPEC/config. Como já terminou nesta versão, a independência não pode ser presumida: realizar auditoria de contaminação sem consultar resultados. Se influenciou decisões antes do freeze, marcar `LOCKBOX_CONTAMINATED` e não alegar holdout independente. Após avaliação autorizada, vira OOS comum inspecionado.

## 2. Fidelidade e fill

Níveis: `QUOTE_TRADE`, `BAR_PROXY`, `NONE` (inválido). O feed IEX da conta Paper Only pode sustentar observação operacional, mas não satisfaz por si só requisitos SIP/`FORMAL`. Não rotular o feed ou os resultados paper como SIP. Regras comuns: ordem submetida em `t_sub = close - 15 min`; só dados com timestamp estritamente posterior a `t_sub` decidem o fill; toque no preço não é fill; ordens `day` expiram no fechamento; compra não preenchida é cancelada (sem posição); venda não preenchida mantém a posição para a sessão seguinte.

**QUOTE_TRADE.** Compra com limite `L` preenche no primeiro quote posterior a `t_sub` com `ask <= L`, ao `ask` vigente, com quantidade ≤ min(tamanho exibido, `backtest.quote_trade.participation_cap` × volume de trades desde `t_sub`); parciais permitidos; venda simétrica com `bid >= L`. Remanescente cancelado no fechamento.

**BAR_PROXY** (pesquisa; parâmetros em `backtest.bar_proxy`):
- `P_sub` = fechamento da última barra de 1 min encerrada em ≤ `t_sub`. `L_buy = P_sub * buy_ask_factor * (1 + half_spread_bps/1e4)`; `L_sell = P_sub * sell_bid_factor * (1 - half_spread_bps/1e4)`.
- Só barras com início ≥ `t_sub` e até `close - 1 min`. Compra preenche na primeira barra com `low < L_buy` (trade-through estrito); venda na primeira com `high > L_sell`. Preço de fill = limite (nunca melhor).
- Quantidade = min(`q`, `participation_cap` × volume da barra do feed declarado e auditado, desde o início da barra de fill até `close - 1 min`); parcial permitido; resto cancelado no fechamento. Gravar fonte/feed em cada fill. Se for IEX, rotular como IEX e manter qualidade `EXPLORATORY`; não chamar SIP nem usar `BAR_PROXY` para aprovar `PASS` pleno.
- Ordem a mercado (saída de emergência): abertura da primeira barra com início ≥ submissão, piorada em `half_spread_bps`.
- Rótulo obrigatório: "aproximação de baixa fidelidade, potencialmente otimista" (sem fila, impacto ou seleção adversa além do trade-through). Nunca tratar como limite matemático. Custo efetivo maior (§3).

## 3. Custos

- Spread e slippage vêm do modelo de fill. Alocação adicional por lado: 10 bps (`BAR_PROXY`: 20) cobrindo taxas regulatórias de venda, latência, impacto e seleção adversa não modelados; comissão 0. Não modelar taxas separadamente (evita dupla contagem). Estresse: 20 bps (`BAR_PROXY`: 30).
- Dividendos: retenção de 30% na estratégia e no SPY dos benchmarks. IRPF e câmbio ficam fora do escopo e devem ser declarados no relatório.
- Nas métricas principais com `BAR_PROXY` vale o custo efetivo de 20 bps; o estresse do critério C9 usa 30 bps.

## 4. Taxa livre de risco e benchmarks

- **DTB3:** `d = DTB3/100` (desconto bancário, base 360); `y = 365*d / (360 - 91*d)` (equivalente de título; verificar na auditoria contra DGS3MO). Para a sessão `t`, `Δ` = dias corridos desde a sessão anterior; `r_f,t = (1 + y_obs)^(Δ/365) - 1`, com `y_obs` da última observação de data ≤ sessão anterior e `available_at` ≤ abertura (backtest: data da observação + 1 sessão). Observação ausente: carregar a última válida por até 5 sessões; depois, sessão inválida. Mais de 1% de sessões inválidas: `INCONCLUSIVE`.
- Caixa ocioso da estratégia e dos benchmarks rende `r_f` (efeito neutro nos excessos; a conta real pode não render, declarar).
- **Benchmark A (gate):** `w_t = min(1, v*/sigma_SPY,t)`, `v* = 0.12`, `sigma_SPY,t` = desvio anualizado dos 60 retornos do SPY até `t-1`; `r_A,t = w_t*r_SPY,t + (1-w_t)*r_f,t`; sem custos de rebalanceamento; válido após 60 sessões.
- **Benchmark B (diagnóstico):** igual a A, com `v*` = volatilidade anualizada da própria estratégia nas 60 sessões anteriores (ex ante).
- **P (passivo):** `r_P = r_SPY` líquido de retenção. Ex post proibido como gate.

## 5. Métricas (líquidas)

- Retorno acumulado unitizado; `Sharpe_ann = sqrt(252)*mean(x)/std(x, ddof=1)`; Sortino (alvo 0 em `x`); volatilidade; Calmar; assimetria e curtose; MaxDD sobre o pico histórico real (sem reset pós-HALT).
- Por trade: `contrib_i = pnl_usd_i / NAV_na_entrada_i` (primária); `ret_i = pnl_usd_i / notional_entrada_i` (secundária); duração, motivo de saída, slippage versus referência.
- Alfa: OLS `r_t - r_f,t = alpha + beta*(r_P,t - r_f,t) + e`; descritivo com erro-padrão HAC (Newey-West, lag 5); a inferência vem do bootstrap.

## 6. Inferência

**Bootstrap** de blocos móveis, `B = 10000`, semente 42; comprimentos `L = 20` (primário), 10 e 40. Limite inferior `LB_L` = percentil 5 (unilateral 95%, chave `lower_bound_confidence_one_sided`).
- `S1 = 252*mean(r_t - r_A,t)`: reamostra sessões pareadas.
- `S2 = mean(contrib_i)`: reamostra blocos de sessões de entrada; um trade entra a cada vez que sua sessão de entrada é sorteada.
- `S3` = alfa diário: reamostra pares `(x_t, r_P,t - r_f,t)` e reestima o OLS.
- Relatório: IC do Sharpe e teste de diferença de Sharpe contra P e contra A (pareado, mesmo bootstrap).

**Estabilidade.** Para `S1` e `S2`: estimativa > 0 e `LB_20 > 0` e (`LB_10 > 0` ou `LB_40 > 0`). Para `S3`: estimativa > 0 e `LB_20 > 0`.

**DSR** (Sharpe em unidades diárias, `SR = mean(x)/std(x)`):
- `T_eff = T/eta`, `eta = max(1, 1 + 2*sum_{k=1..15} (1 - k/16)*rho_k)` (autocorrelação de `x`); `g3`, `g4` = assimetria e curtose (não excesso) de `x`.
- `N` = trials únicos (§10). `V` = variância de `SR` entre os trials `official` se `N >= 10`; senão `V = 1/T_eff`.
- `SR0 = sqrt(V)*[(1-gE)*Phi^-1(1-1/N) + gE*Phi^-1(1-1/(N*e))]`, `gE` = Euler-Mascheroni; `SR0 = 0` se `N = 1`.
- `DSR = Phi( (SR - SR0)*sqrt(T_eff - 1) / sqrt(1 - g3*SR + ((g4-1)/4)*SR^2) )`. Reportar também `N_eff` por clusterização de retornos dos trials (diagnóstico; o gate usa `N` único).

**Placebo de seleção.** Para cada trade real, trocar o ticker por sorteio uniforme entre os elegíveis do mesmo setor GICS na mesma data (filtros da SPEC §4, sem exigir sinal), mantendo data de entrada, peso e duração `h` em sessões; retorno do fechamento de D ao fechamento de D+h menos 2× custo-base. `T_obs` = média de `contrib` pelo mesmo método (fechamento a fechamento) nos trades reais; `T_k` nas 1.000 permutações; `p = (1 + #{T_k >= T_obs})/(1 + 1000)`.

### 6.1 Placebo da admissibilidade OU (D-021)

Este ensaio é distinto do placebo de seleção C11 e da calibração do Gate 1. Ele testa se os critérios usados para declarar um estado compatível com OU aceitam com frequência excessiva trajetórias sem reversão à média.

**Unidade de análise primária:** uma trajetória sintética independente completa, com 252 sessões e uma única decisão pontuada na última janela válida. Executar o detector de admissibilidade OU definido na SPEC sobre essa série (AR(1), ADF, meia-vida, R² e verificações de validade numérica); não aplicar o limiar de entrada do trade. Uma trajetória conta como falso aceite se a janela final for classificada como estado OU elegível sob o cenário nulo. Pontuar apenas uma janela por trajetória evita tratar janelas rolantes sobrepostas como ensaios independentes. A estabilidade dos betas e os filtros que exigem dados de painel serão verificados separadamente com fixtures sintéticas de ativo/setor; esses testes não entram no denominador binomial primário, pois não são observações da mesma unidade estatística.

**Cenários nulos primários:** (N1) passeio aleatório `X_t = X_(t-1) + ε_t`, `ε ~ N(0, σ²)`; (N2) passeio aleatório com inovações t(5) padronizadas para variância unitária. Gerar 1.000 trajetórias independentes por cenário, com gerador/versão e sementes derivados deterministicamente de `validation.ou_placebo.seed`. Padronizar escala sem alterar os limiares de decisão; registrar toda a configuração e hashes antes da geração.

**Critério proposto para cada cenário nulo:** limite superior unilateral Clopper–Pearson de 95% para a probabilidade de falso aceite ≤ 0,05. Com `n=1000`, isso equivale a `x <= 38` trajetórias aceitas (x=38 dá limite superior aproximado 0,04951; x=39 ultrapassa 0,05). O critério é aplicado separadamente por cenário; não combinar cenários para esconder falha num deles.

**Controles positivos:** gerar processos OU estacionários conhecidos para meias-vidas de 3, 7 e 15 sessões, com inovações independentes e parâmetros registrados. Reportar taxa de admissibilidade do modelo, poder por meia-vida e taxa de candidatos de entrada. Não considerar o placebo oficialmente aprovado enquanto o proprietário não aprovar também o critério mínimo de poder dos controles positivos; os valores observados em DEV servem para propor esse limite, mas não podem ser usados para escolher thresholds que otimizem OOS. Toda alteração posterior exige nova versão/hipótese.

**Diagnóstico secundário de campanha:** em trajetórias nulas completas, executar a regra em todas as sessões após aquecimento e reportar distribuição de candidatos por trajetória e taxa de candidato por sessão. Não usar o total de janelas sobrepostas como se fossem independentes nem aplicar o limite binomial primário a essa taxa sem método de dependência apropriado.

**Estado inicial V9:** o harness pode ser construído e testado em modo `dev`; `official_gate_enabled=false`. D-021 fica `BLOCKING` até que o proprietário aprove o protocolo, inclusive o limite de poder e as sementes/configuração congeladas. Falha não pode ser corrigida alterando silenciosamente os thresholds do modelo.

## 7. Portão 1

Avaliado no OOS oficial, líquido, com o custo da §3. Todos os critérios são verificados pelo motor.

| # | Critério |
|---|---|
| C1 | ≥ 300 trades concluídos; ≥ 100 datas de entrada únicas; ≥ 10 blocos semestrais completos |
| C2 | `S2 > 0` com estabilidade (§6) |
| C3 | `Sharpe_ann >= 0.70` |
| C4 | retorno acumulado OOS > o do benchmark A; `S1` com estabilidade |
| C5 | `S3` (alfa) com estabilidade |
| C6 | MaxDD ≤ 25% |
| C7 | blocos positivos ≥ `ceil(0.60 * n_blocos)`; positivo = retorno > 0 estrito (bloco em HALT sem retorno não é positivo) |
| C8 | variantes S0..S8 (`config.yaml` → `backtest.sensitivity.variants`, `window_long = 2*window_short`): ≥ 8 de 9 com `mean(contrib) > 0` e `Sharpe_ann > 0` no custo-base |
| C9 | estresse (§3): `mean(contrib) > 0` e retorno total OOS > 0 |
| C10 | `DSR >= 0.95` |
| C11 | placebo de seleção `p <= 0.05` (exigido só para `PASS`; reportado no exploratório) |
| C12 | qualidade `FORMAL` (§12) e fidelidade `QUOTE_TRADE` (exigido só para `PASS`) |
| C13 | lockbox (só candidato a `PASS`): no run `lockbox`, `mean(contrib) > 0` e retorno líquido total > 0 (coerência de sinal, sem teste de significância); `PASS_EXPLORATORY` não abre o lockbox e deixa C13 como `NOT_ASSESSED` |

**Atribuição do resultado:**
1. `INCONCLUSIVE`: C1 falha; nível de dados `DEV`/fidelidade `NONE`; ou DTB3 inválida (§4).
2. `FAIL`: C3, C6, C7, C8 ou C9 falham; a estimativa de C2 ou C5 é ≤ 0; a condição de C4 de retorno acumulado acima do benchmark A falha (mesmo que a média diária de excesso seja positiva); ou o retorno total OOS é ≤ 0.
3. `NOT_PROVEN`: estimativas positivas, mas limite inferior/estabilidade (C2, C4, C5), C10, ou — para candidato a `PASS` — C11/C13 falham ou C13 não pode ser avaliado independentemente.
4. `PASS`: C1..C13 satisfeitos com dados `FORMAL` e `QUOTE_TRADE`.
5. `PASS_EXPLORATORY`: C1..C10 satisfeitos com dados em {`EXPLORATORY`, `FORMAL`} e fidelidade em {`BAR_PROXY`, `QUOTE_TRADE`}, auditoria concluída e limitações listadas; C11 é reportado sem exigir aprovação; C12/C13 não são usados para aprovar o status exploratório. O lockbox permanece fechado para esse status. Permite descrever a hipótese como exploratória, não como vantagem demonstrada.

`NOT_PROVEN`, `FAIL` e `INCONCLUSIVE` nunca autorizam alegação de vantagem financeira nem capital real (`live` não existe). Esses status não bloqueiam por si sós uma campanha paper de coleta operacional, desde que preflight técnico/de segurança seja aprovado e o usuário autorize. Se a causa envolver integridade de dados, look-ahead, fills inválidos ou falha de segurança, ordens da estratégia ficam bloqueadas; coletar em `shadow` (decisões sem ordens) até resolver.

O lockbox só pode ser consultado em um candidato a `PASS` depois de C1..C12 satisfeitos no OOS, de freeze imutável e da auditoria de contaminação aprovada. `PASS_EXPLORATORY` não abre o lockbox; C13 fica `NOT_ASSESSED`. Se a janela histórica já influenciou decisões, marcar `LOCKBOX_CONTAMINATED`: não há `PASS` pleno nessa janela; qualquer confirmação futura exige uma janela prospectiva congelada e uma nova decisão de protocolo.

### Stress test de gaps (diagnóstico operacional/financeiro)

Executar cenários de abertura em gap de -10%, -20% e -30% para cada posição, por setor (choque conjunto) e para todas as posições simultaneamente. Reportar impacto absoluto e relativo no NAV anterior ao gap, caixa, exposição remanescente e perdas combinadas, antes e depois dos custos aplicáveis. Não tratar o stop end-of-day como proteção intradiária ou garantia de perda máxima. Com peso individual de 25%, o cenário de -20% implica aproximadamente -5% do NAV por posição isolada, antes de custos; vários ativos podem sofrer gaps correlacionados. O relatório é obrigatório mesmo que nenhum limite de risco seja alterado. Mudança do peso máximo exige decisão/hipótese versionada.

## 8. Portões 2 e 3

- **G2 — prontidão operacional paper (independente de G1):** campanha ≥ 3 meses e ≥ 30 trades concluídos quando houver ordens; zero divergências de reconciliação não resolvidas; rotinas no prazo ≥ 99% (denominador são todas as rotinas agendadas, incluindo ciclos sem ordem); testes de restart/recuperação, idempotência, `HALT`/`KILL`, backup/restore e integridade do ledger aprovados. O relatório separa (a) `shadow`, (b) `paper_execution` e (c) testes controlados de integração. Ativar ordens paper exige aprovação humana vinculada a commit/config hash. G2 avalia operação, não fidelidade dos fills ou vantagem financeira (`promotes_to_real_capital: false`).
- **Métricas operacionais obrigatórias:** execuções agendadas/concluídas/perdidas; pontualidade e atraso por etapa; latência/falhas por endpoint; retries/rate limits; frescor e feed de cada dataset; candidatos e motivos de rejeição; decisões sem ordem; ordens aceitas/rejeitadas/expiradas/canceladas/parciais; tempo até primeiro/último fill; quantidades solicitadas/preenchidas; slippage versus referência explicitamente definida; estados desconhecidos; divergências e tempo para resolução; reinícios; alertas; hashes de código/config/dados e duração da campanha.
- **Campanhas antes de G1:** podem coletar evidência operacional mesmo com `FAIL`, `NOT_PROVEN` ou `INCONCLUSIVE`, desde que data integrity e safety preflight estejam aprovados e haja autorização do usuário. Métricas financeiras são `UNVALIDATED`/descritivas. Se a causa for falha de dados/fill ou look-ahead, usar `shadow` sem ordens até correção.
- **G3:** inativo (`active: false`), sem caminho live. Parâmetros históricos de G3 não autorizam negociação real.

## 9. Relatório mínimo

Cabeçalho (versão, commit, hashes, `run_type`, fidelidade, nível de dados); métricas da §5 com benchmarks A, B e P; tabela de bootstrap (S1, S2, S3 por `L`); DSR com `N`, `V`, `T_eff`; tabela por bloco; tabela S0..S8; estresse; placebo; tabela C1..C13 com resultado; limitações. Diagnósticos (não decidem gate): regressão em fatores diários gratuitos (Ken French: mercado, tamanho, valor, rentabilidade, investimento, momento, reversão de curto prazo; HAC lag 5); retorno por ano; resultado sem os 5 melhores e sem os 5 piores trades; por faixa de VIX; atribuição M/S/A (SPEC §8.5); funil de candidatos e descartes; métricas do meta-modelo (`N_eff` temporal, datas únicas, clusters) e quando inativo.

## 10. Registro de experimentos e trials

A tabela `experiments` no SQLite é o ledger canônico transacional, append-only por política (nunca apagar/reescrever): `run_id, run_type, timestamp, commit, config_hash, data_manifest_hash, hypothesis_hash, trial_class, fidelity, data_quality, oos_inspected, daily_returns_hash, sharpe_daily, n_trades, notes`. `experiments.csv` é exportação determinística para auditoria, não uma segunda fonte autoritativa.
- `hypothesis_hash` = hash de {parâmetros e regras de sinal, filtros, sizing, execução, custos, meta-modelo, escolha de benchmark, versão semântica do código} + manifesto de dados.
- `trial_class`: `HYPOTHESIS` (conta), `BUGFIX` (não conta; exige entrada em `docs/decisions.md` mostrando que nenhuma regra, parâmetro ou limiar mudou) ou `RERUN` (mesmo `daily_returns_hash`). Padrão: `HYPOTHESIS`. Qualquer mudança feita depois de ver resultado do OOS é `HYPOTHESIS`.
- `N` do DSR = nº de `hypothesis_hash` distintos entre runs `official` e `lockbox`, incluindo as hipóteses v1..v5 e V6 conhecidas e S1..S8; S0 tem o mesmo hash do run principal e conta uma vez. Runs `dev` não contam.

## 11. Calibração do próprio gate (antes do primeiro run `official`)

Harness sintético versionado, resultado em `reports/gate_calibration.md`: 1.000 realizações por cenário; `T` ≈ nº de sessões do OOS; excesso diário AR(1) com `phi = 0.1`, inovações t(5), volatilidade anual 8%; SPY sintético com volatilidade 16% e correlação 0,5; ~330 trades sintéticos (duração média 8 sessões, até 5 posições) consistentes com o retorno diário; `SR` verdadeiro ∈ {0, 0.5, 1.0, 1.5}. Reportar a distribuição de resultados da §7 por cenário. Exigência: taxa de falso `PASS`/`PASS_EXPLORATORY` com `SR = 0` ≤ 5%; se maior, o gate é reemitido (nova versão) antes de qualquer run `official`. O poder em `SR = 1.0` é reportado; se < 20%, registrar em `docs/decisions.md` que o gate é pouco sensível.

## 12. Checklist de qualidade `FORMAL` (C12)

Todos verdadeiros e auditados em `docs/DATA_SOURCE_AUDIT.md`: (1) constituintes PIT com fonte congelada (hash) e datas efetivas validadas contra anúncios oficiais em amostra aleatória de 50 eventos, sem divergência não explicada; (2) setor GICS por data em ≥ 99% dos ticker-dias (ausente = inelegível); (3) preços e ações corporativas reconciliados entre duas fontes, `p99 |Δ preço ajustado| <= 50 bps`; (4) cobertura de barras: constituintes ≥ 95%, deslistadas ≥ 90%; (5) barra de referência disponível em ≥ 99% das decisões simuladas, respeitando o atraso do SIP; (6) quotes/trades históricos cobrindo 100% das execuções simuladas (senão a fidelidade cai para `BAR_PROXY`); (7) calendário de balanços com snapshots PIT cobrindo ≥ 95% das sessões ou fonte com `available_at` histórico (o modo retrospectivo não vale); (8) timestamps em UTC com `effective_at`/`available_at` e teste de look-ahead aprovado (injeção de dado futuro falha); (9) DTB3 válida (§4); (10) tratamento de retorno terminal de deslistadas documentado; (11) licenças compatíveis. Limiares pré-registrados na V9; só podem ser endurecidos.
