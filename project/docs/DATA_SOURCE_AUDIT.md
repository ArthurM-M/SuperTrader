# DATA_SOURCE_AUDIT — fontes, PIT, cotas e execução (V9)

**Estado inicial: PENDENTE (V9).** A menção a um fornecedor não comprova acesso, cobertura ou licença. `UNVERIFIED`, `EXPLORATORY`, `FORMAL`, `FAILED` são resultados da auditoria, não flags manuais.

## Regras
- Orçamento recorrente USD 0: Oracle Cloud só com recursos Always Free elegíveis; dados/serviços pagos proibidos.
- Separar o caminho de dados da campanha paper do caminho de pesquisa retrospectiva `FORMAL`. A conta Alpaca Paper Only usa IEX; IEX não é SIP e não satisfaz automaticamente os requisitos formais.
- Registrar URL oficial, data de consulta, plano/conta, endpoint/params, licença, cota, versão de biblioteca, exemplo sanitizado, timestamps, cobertura, latência e falhas.
- Separar `effective_at`, `published_at`, `available_at`, `ingested_at`, `retrieved_at`; manter dados brutos/versionados e `as_of(t)`.
- Nunca pagar, contornar quotas ou substituir silenciosamente feed gratuito por SIP pago. Uma fonte é `FORMAL` somente após evidência reproduzível.

## Matriz de fontes
| Campo | Candidato | Prova obrigatória | Estado inicial |
|---|---|---|---|
| Diário/quotes atuais — paper | Alpaca Basic/Paper Only | provar feed IEX, endpoint, limites de subscrição, janela histórica e licença atuais | UNVERIFIED |
| Volume para filtro de liquidez paper | Tiingo EOD Composite (plano Starter $0/mês, candidato) | confirmar campo `volume`, composição/cobertura, acesso atual, cota de 500 símbolos únicos/mês, 50 req/h, 1.000/dia, 1 GB/mês e licença Internal Use Only; não assumir SIP | UNVERIFIED; M2c decide se pode sustentar campanha `EXPLORATORY` |
| Volume SIP para pesquisa formal | fornecedor SIP gratuito licenciado a identificar | volume consolidado e quotes/trades históricos, cobertura por sessão/ativo, delistados e licença | BLOCKING para `FORMAL` até prova |
| Diário secundário | Tiingo Starter opcional | cota/termos, ajustamento, delistados e retenção permitida | UNVERIFIED |
| Historical quotes/trades | fornecedor gratuito a identificar | eventos pós-submissão, timestamps, volume, deslistados, cobertura e licença | BLOCKING para QUOTE_TRADE/PASS pleno |
| S&P 500 constituents PIT | repositório público versionado | commits/hash/licença, mudanças comparadas com anúncios públicos | UNVERIFIED |
| GICS/setores | anúncios S&P/MSCI + snapshots SPDR auxiliares | reclassificações históricas por data; atuais holdings não bastam | UNVERIFIED |
| Earnings futuro | Finnhub se a cota gratuita permitir | endpoint/terms/cota e snapshot diário | UNVERIFIED |
| Earnings histórico | data efetiva retrospectiva apenas em exploratory | snapshots PIT necessários para FORMAL | `EXPLORATORY_ONLY` |
| VIX | FRED/ALFRED `VIXCLS` | vintage/available-at e revisão | UNVERIFIED |
| Taxa livre de risco | FRED `DTB3`, cross-check `DGS3MO` | unidade, desconto vs yield, timestamps/vintage, staleness e dias corridos | UNVERIFIED |
| Market cap | SEC EDGAR/XBRL | adiado; nenhuma feature da hipótese V9 depende dele | DEFERRED |
| Notícias | fora do runtime V9 | nenhuma ingestão/chamada de notícias nesta versão | NOT_USED_V9 |
| Calendário | `pandas_market_calendars` + bolsa | feriados, early close, DST e versão | UNVERIFIED |

## Ledger e preflight de quotas (obrigatório V9)

Antes de qualquer consulta em lote, gerar um relatório de demanda planejada: provedor/endpoint, mês de calendário, símbolos únicos previstos, requisições por hora/dia, bytes estimados, páginas/intervalos de backfill, cache reaproveitável e margem. O ledger de uso persistido registra símbolo normalizado + ID do provedor por mês, hora das requisições, contagem de respostas, bytes observados e erros de limite. Símbolos únicos não são liberados por apagar cache nem por trocar de conta. A cota deve estar marcada como verificada com data/URL e plano de conta; se estiver `UNVERIFIED`, apenas amostra de auditoria explicitamente aprovada é permitida, nunca backfill/campanha. Parar ao atingir 90% do limite confirmado e emitir `PROVIDER_QUOTA_BLOCKED` antes de nova consulta. Cache incremental é otimização, não exceção de quota.

## Cobertura a medir em M2c
- Barras essenciais por sessão/ativo ≥95% total e ≥90% nos ativos posteriormente deslistados, como pisos necessários, não suficientes. Separar explicitamente volume IEX de volume consolidado; a origem não pode ser inferida do nome do campo.
- Quotes/trades para eventos candidatos ≥95% total e ≥90% entre deslistados, sem lacuna sistemática. Medir por evento, ano, universo, fill e período; cobertura média não oculta gaps temporais.
- Discrepância `|ΔP|`, barras faltantes, splits/dividendos, ticker changes, deslistagens, constituents/GICS/earnings/VIX PIT, licenças, latência, retries e consumo das cotas.
- O warm-up começa em 2015-01; o histórico declarado pelo plano gratuito pode começar em 2016. Se não houver dados de warm-up, não inventar; atrasar as primeiras decisões válidas ou deixar o requisito bloqueado.

## Separação paper e validação formal

- A conta Paper Only da Alpaca usa feed IEX conforme a documentação oficial. Os limites atuais de websocket, histórico e chamadas devem ser rechecados na integração; não presumir cobertura SIP.
- A campanha paper pode usar IEX para cotações/execução, armazenando `feed=IEX`. Para o filtro de liquidez, Tiingo EOD Composite é um candidato gratuito, não uma fonte SIP presumida: só pode ser usado em campanha `EXPLORATORY` depois de comprovar os campos/cobertura, termos, cotas e volume necessário e receber aprovação humana. A cota pública de 500 símbolos únicos/mês pode não cobrir S&P 500 + ETFs; calcular a demanda no universo completo antes de aprovar. Se essa auditoria falhar, não cobrir o universo ou exceder a cota gratuita, campanhas de estratégia ficam em `shadow`; M2b testa separadamente a API de ordens e não comprova a qualidade dos dados de estratégia. A performance paper nunca satisfaz por si só `FORMAL`.
- `FORMAL`/`QUOTE_TRADE` exige prova de cobertura de quotes/trades e histórico representativo conforme `VALIDATION_SPEC.md` §12. Se não houver fonte gratuita adequada, `BLOCKED`/`INCONCLUSIVE`, sem contratar fonte paga.

## BAR_PROXY e QUOTE_TRADE
`BAR_PROXY` serve apenas para pesquisa/paper: barra começa depois da submissão; limite derivado do último preço conhecido antes dela; compra só se `low < limit`, venda só se `high > limit`; participação máxima padrão inicial 5% do volume, com fill parcial; cancelar restante no fechamento. Isso continua sujeito a viés de fila e não prova fill real. Relatar métricas principais também a 20 bps/lado.

`QUOTE_TRADE` exige fonte quotes/trades histórica adequada, timestamps posteriores, compatibilidade de limite, regra de fill documentada, quantidade e cancelamento parciais, custos sem dupla contagem, cobertura representativa incluindo delisted e auditoria de licença. Sem isso o Gate 1 pleno é impossível.

## Fontes oficiais de referência
- Paper Trading (simulator limits/fill assumptions): https://docs.alpaca.markets/docs/paper-trading
- Alpaca Market Data: https://docs.alpaca.markets/us/docs/about-market-data-api (Basic: IEX em tempo real para equities, histórico desde 2016, restrição de dados recentes; verificar plano/conta/endpoint no momento da integração).
- Alpaca real-time stock data: https://docs.alpaca.markets/us/docs/real-time-stock-pricing-data
- Tiingo EOD fields/composite/volume: https://www.tiingo.com/documentation/end-of-day
- Tiingo current free plan, quotas and internal-use license: https://www.tiingo.com/pricing
- FRED DTB3: https://fred.stlouisfed.org/series/DTB3
- FRED DGS3MO: https://fred.stlouisfed.org/series/DGS3MO
- FRED VIXCLS: https://fred.stlouisfed.org/series/VIXCLS
- ALFRED: https://alfred.stlouisfed.org/
- SEC EDGAR APIs (feature adiada): https://www.sec.gov/edgar/sec-api-documentation
- Statsmodels ADF: https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html

## Resultado M2c
Anexar evidência de cada teste, usar estado por campo, declarar limitações e hash do relatório. Se um requisito central continuar incerto: `EXPLORATORY` ou `INCONCLUSIVE`, nunca `FORMAL` por conveniência.


## Infraestrutura Oracle: disponibilidade e backup

A VM Always Free pode ser reclamada por ociosidade segundo métricas da Oracle. Isso é risco operacional, não uma falha a contornar com carga artificial. M6 exige backup privado externo gratuito validado, restauração testada, limitação de retenção/armazenamento e procedimento de reconciliação após perda/recriação da VM. Medir o tempo real de recuperação e a idade do último backup consistente; não prometer RTO fixo, nem disponibilidade de capacidade. Sessões não executadas não são recuperadas retroativamente.
