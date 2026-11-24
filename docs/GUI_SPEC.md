**Versão:** V9 · 24/10/2026

# Especificação da interface V9 — cockpit de paper e laboratório quantitativo

> **Escopo:** especificação futura, fora dos milestones atuais. Não autoriza código,
> testes, endpoints, componentes visuais ou tabelas antes do milestone **I1** (após
> aprovação de M7). Todo campo exibido precisa de origem e timestamp persistidos no
> motor (B-010); sem fonte persistida, o estado correto é "sem dados" — nunca demo.

## 1. Objetivo

Criar, após aprovação de M7, uma interface web local de supervisão para o **Sistema Quantitativo de Swing Trade V9**. A V9 aceita somente modos `BACKTEST` e `PAPER`; não existe nem é exibido modo `LIVE`. Deve permitir que uma pessoa não técnica entenda rapidamente a condição do sistema e, ao aprofundar, audite carteira, ordens, decisões, dados, backtests e experimentos. A interface deve parecer um **cockpit de monitoramento quantitativo combinado a um laboratório de pesquisa**, com estética retrofuturista de terminal, mas mantendo hierarquia visual clara e navegação simples.

### Parágrafo visual normativo

> A direção visual deve combinar a densidade informativa de um cockpit quantitativo com a organização de um laboratório de pesquisa, inspirando-se na paleta retrofuturista **Retro ’82 do Omarchy**: fundos azul-marinho muito escuros, superfícies em camadas, tipografia de alto contraste em tom creme, destaques âmbar e telemetria em verde-petróleo/ciano. Use bordas finas, divisórias discretas, rótulos monoespaçados e pequenos indicadores de estado para sugerir instrumentação técnica, sem imitar uma tela de terminal ilegível. Gráficos quantitativos interativos são a representação principal; **micrográficos monoespaçados em caracteres ASCII** (barras, sparklines simplificadas e linhas de tendência) complementam cartões compactos, listas e resumos. A interface precisa ser visualmente interessante para quem gosta de ambientes técnicos, mas imediatamente compreensível para não especialistas, com rótulos em linguagem comum, explicações sob demanda, hierarquia consistente e ausência de informação decorativa que pareça dado real.

## 2. Regras de integração e limites

1. A interface é apresentação/supervisão, **não um segundo motor de trading**.
2. Reutilizar serviços e cálculos do domínio. Não duplicar NAV, TWRR, retorno, custo, slippage, stop, sizing, sinais, transições de ordens, filtros ou lógica de gates.
3. SQLite em modo somente leitura (`mode=ro`) para consultas de carteira/financeiras. Metadados de UI/jobs e eventos próprios podem ser escritos apenas em tabelas separadas e auditáveis.
4. Não acessar diretamente a API da corretora nem enviar, cancelar, substituir ou liquidar ordens pela UI. A UI não possui botões de compra/venda discricionária. Operações `HALT`/`KILL`, se expostas, chamam apenas o mecanismo oficial existente e são registradas; não significam que posições foram liquidadas.
5. Começar somente depois da aprovação humana de M7. Inicializar sem disparar pipeline, ingestão ou ordem automaticamente.
6. Hospedar localmente e vincular a `127.0.0.1`. Acesso remoto requer arquitetura adicional de autenticação/autorização e aprovação separada.
7. Não armazenar nem exibir segredo. Indicar apenas presença/ausência de credenciais quando necessário.
8. Se uma informação não existir, exibir `Sem dados`, `Desconhecido`, `Desatualizado` ou `Fonte indisponível`; nunca fabricar amostras para preencher gráficos.

## 3. Paleta e linguagem visual

A paleta é inspirada, não uma cópia obrigatória de todos os arquivos do tema. Valores de referência publicados para Retro 82 incluem fundo azul-marinho `#05182e`, texto creme `#f6dcac`, âmbar `#faa968` e acentos turquesa como `#028391`/`#8cbfb8`. Referência: [Omarchy Gallery — Retro 82](https://omarchy.gallery/themes/retro-82) e [Omarchy Manual — Themes](https://learn.omacom.io/2/the-omarchy-manual/90/extra-themes). Verificar a paleta vigente antes da implementação.

| Papel | Cor sugerida | Uso |
|---|---|---|
| Fundo da aplicação | `#05182e` | Fundo principal. |
| Fundo profundo | `#020c17` | Barra superior/áreas de estado crítico, com contraste verificado. |
| Superfície de painel | `#0a2540` | Cards, tabelas e painéis de detalhe. |
| Texto principal | `#f6dcac` | Títulos, números e texto primário. |
| Acento/ação/foco | `#faa968` | Seleção ativa, foco, valor destacado e ação primária não financeira. |
| Telemetria/estado saudável | `#028391` ou `#3f8f8a` | Indicadores positivos e gráficos de apoio. |
| Texto secundário/ciano | `#8cbfb8` | Metadados, eixos, subtítulos. |
| Separadores | `#134e5a` / `#2a6b78` | Borda, gridline e linhas de divisão. |
| Erro/perigo | `#f85525` | Falha real, risco crítico, `HALT`/`KILL`; não usar como decoração. |
| Aviso | âmbar/laranja, com rótulo explícito | Stale, atraso, limitação ou alerta não fatal. |

**Regras:**

- Não depender somente da cor: incluir texto (`OK`, `WARN`, `ERROR`, `UNKNOWN`, `STALE`, `HALT`, `KILL`) e, quando útil, ícone/forma.
- Reservar vermelho para eventos críticos; âmbar para atenção; teal para saudável/ativo.
- Verificar contraste de texto e foco de teclado; texto pequeno em baixa opacidade não pode carregar informação crítica.
- Layout em painéis com alinhamento rigoroso, grade fina, espaços de respiro e números alinhados à direita; evitar neon exagerado, efeitos piscantes e animação contínua.
- Preferir fonte sans-serif legível para explicações e monoespaçada para valores, timestamps, IDs, símbolos de estado e micrográficos. Usar fontes do sistema como fallback, sem exigir download remoto.

## 4. Gráficos: Plotly + micrográficos ASCII

### Gráficos principais

Usar Plotly para séries temporais, drawdown, comparação estratégia/benchmark, distribuição por trade, exposição, funil e heatmaps de retornos mensais. Cada gráfico deve exibir título, unidade, período, data de referência, legenda e origem do cálculo quando relevante. Evitar eixo cortado ou escala enganosa; zero e unidades devem ficar explícitos.

### Micrográficos em caracteres ASCII

Micrográficos são complementares e derivados da mesma série que alimenta o gráfico principal. Exemplos permitidos:

- barra: `[##########------] 62.5%`;
- sparkline simplificada de tendência: `__--==++**`;
- linha de sinal em miniatura com legenda e faixa, por exemplo `s: -2.1  <----|---->`;
- funil/contagem por etapa usando `#` e contagens textuais.

Não usar micrográficos como única representação de métricas financeiras ou de risco. Sempre mostrar valor numérico e período. Não converter dados ausentes em zero, não extrapolar linhas vazias e não colocar valores ilustrativos na tela operacional. Em modo de teste, dados sintéticos devem estar claramente marcados `DEMO/SYNTHETIC`.

## 5. Informação progressiva: amigável a não especialistas

- A primeira tela explica “o sistema está saudável?”, “qual é o modo?”, “há bloqueios?”, “qual é o estado da carteira?” e “quando os dados foram atualizados?”.
- Usar linguagem primária simples; termos técnicos podem aparecer ao lado e ter tooltip curto com definição, unidade e limitações.
- Cada métrica deve distinguir `valor`, `data de referência`, `origem` e `atualização`.
- Exibir estado do ambiente persistentemente: `BACKTEST`, `PAPER`, `HALT`, `KILL` e qualidade dos dados. Nunca depender de um usuário reconhecer apenas uma cor.
- Priorizar visão resumida, com detalhes sob demanda: clique para abrir ticker, decisão, ordem ou experimento; filtros e tabelas paginadas evitam sobrecarregar a tela.
- Todo status de gate (`PASS`, `PASS_EXPLORATORY`, `NOT_PROVEN`, `FAIL`, `INCONCLUSIVE`) deve mostrar resultado e critério por critério, com observado, limiar e falta de evidência. Mostrar em painel separado `DATA_READINESS`, `SCIENTIFIC_GATE` e `PAPER_OPERATIONAL_GATE`; nenhum status deve ser inferido da cor ou de outro gate.
- Incluir estados de erro, loading, vazio, stale e indisponibilidade em todas as páginas.
- A aplicação deve continuar utilizável em janela de notebook/desktop; testar resolução 1280×720 e layouts estreitos razoáveis.

## 6. Páginas e conteúdo

### 6.1 Overview / Cockpit

- Estado geral, modo/campanha e timestamp de atualização.
- `NAV`, TWRR/retorno unitizado, drawdown atual/máximo, exposição bruta, caixa disponível, posições ocupadas/vagas, concentração setorial.
- `HALT`/`KILL`, frescor de feed e reconciliação com alerta prioritário.
- Mini linha de NAV/drawdown, últimos eventos operacionais e próximos checks.
- Qualquer métrica indisponível recebe motivo, nunca estimativa silenciosa.

### 6.2 Carteira e ordens

- Separar posição, ordem aberta/pendente, fill e histórico encerrado.
- Exibir ticker/ID, setor, quantidade fracionária, preço médio executado, preço/timestamp de referência, valor de mercado, P&L calculado pelo motor, sessões em carteira e condição de saída registrada.
- Para ordens: ID interno/idempotente e da corretora, lado, tipo, quantidade desejada/executada, limite, estado, timestamps, motivo e vínculo à decisão.
- Exibir parciais, estados desconhecidos, cancelamentos e falhas explicitamente.
- Nenhuma compra/venda manual arbitrária.

### 6.3 Sinais e trilha de decisão

- Funil de candidatos e status (`candidato`, filtrado, selecionado, intenção, submissão, fill, saída) de acordo com estados que existirem no motor.
- S-score, meia-vida, `sigma_eq`, ADF, R², betas e estabilidade quando persistidos.
- Cada filtro determinístico com resultado e motivo de rejeição; meta-modelo ativo/inativo e multiplicador; veto LLM não implementado na V9; não criar componente de IA nem requisições externas.
- Versão/hash de código/configuração, timestamp, qualidade dos dados, IDs de registros e snapshot de features.
- Não inferir retrospectivamente motivo que não foi persistido.

### 6.4 Laboratório de backtests

- Formulário para nome/objetivo, janela permitida, capital/custos e configuração experimental versionada.
- Mostrar que execução é backtest e não chama corretora.
- Job ID, estado, duração, progresso, logs sem segredo, snapshot da configuração, hash/manifesto de dados, commit e resultado.
- Gráficos: curva unitizada da estratégia, SPY passivo, benchmark SPY risco-casado, drawdown, retornos mensais/semestrais, distribuição por trade, exposição, funil e custos.
- Métricas exclusivamente do motor; exibir todos os critérios do `VALIDATION_SPEC.md`, intervalos e `PASS/FAIL/INCONCLUSIVE` com evidência.
- Comparar experimentos lado a lado sem apagar ou reescrever resultados anteriores; exportar CSV/JSON/Markdown/HTML.
- Mudanças de parâmetros experimentais nunca alteram `config.yaml` de produção.

### 6.5 Paper trading

- Identificação visual clara de `PAPER`, feed usado, tipo de campanha e estado de habilitação das ordens. O padrão inicial é desabilitado.
- Duração da campanha, pregões realizados, trades concluídos, rotinas no horário, estado de reconciliação, erros, slippage apenas se medido adequadamente e status de cada item do Portão 2.
- Uso de quotas por provedor: símbolos únicos no mês, requisições por hora/dia, bytes, percentual consumido, data da última verificação do plano e estado `VERIFIED/UNVERIFIED/PROVIDER_QUOTA_BLOCKED`.
- Backup/restore: horário do último backup consistente, integridade/hash, duração observada de restauração, RPO/RTO observados e bloqueio de campanha quando o pré-requisito falhar.
- Stress de gaps: perda estimada no NAV para choques de 10%, 20% e 30% por posição, setor e carteira, claramente rotulada como cenário e não como limite garantido.
- Contagem de tempo/trades não aprova o gate automaticamente; a decisão vem do motor e exige aprovação humana.

### 6.6 Saúde do sistema

- Último sucesso/falha de ingestão, cobertura e timestamp de dados, VIX, calendário de mercado/earnings, scheduler, heartbeat, conexão paper, SQLite/Parquet, backup/restauração e erros recentes. Notificações externas ficam opcionais/desativadas por padrão.
- Estados permitidos: `OK`, `WARN`, `ERROR`, `UNKNOWN`, `STALE`. Ausência de heartbeat nunca é `OK`.
- Informar janela temporal e último valor conhecido; evitar um “semáforo verde” agregado que esconda um componente crítico em falha.

### 6.7 Auditoria e configuração

- Pesquisar decisões, jobs, ordens, alertas, experimentos e eventos; exportar CSV/JSON sem segredos.
- Configuração inicialmente somente leitura: modo, hash, versão, parâmetros não secretos e presença/ausência de credenciais.
- Não editar `config.yaml` de produção pela UI na primeira versão. Não remover/editar/apagar logs de auditoria pela interface.

## 7. Ações operacionais: HALT e KILL

- Podem ser expostos somente se chamarem a rotina oficial validada do motor.
- `HALT` e `KILL` precisam de distinção visual, confirmação e registro de motivo, origem e horário.
- `KILL` bloqueia submissões automáticas de acordo com a política do motor; não prometer liquidação de posições.
- Não implementar reset/remoção de flags na UI sem política de recuperação aprovada.
- Botões desabilitados na tela nunca substituem a validação no backend.

## 8. Contrato de integração

A UI consome um contrato documentado do motor, idealmente tipos de leitura/serviços existentes, sem consultas ad hoc que duplicam matemática. Antes de construir telas, inspecionar schema e registrar o mapeamento campo → tabela/serviço → timestamp → atualização → tratamento de nulo.

Entidades conceituais: `PortfolioSnapshot`, `PositionView`, `OrderView`, `SignalDecisionView`, `DataHealthView`, `ExperimentSummary`, `GateReport`, `AuditEvent` e `JobStatus`. Elas não são autorização para inventar tabelas ou duplicar entidades já existentes. Criar apenas os campos que faltarem e testar a persistência no motor.

O `JobManager` usa allowlist de comandos e argumentos, IDs determinísticos/únicos e estados persistidos; nunca executa texto livre do usuário como shell. Bloquear jobs duplicados quando aplicável e preservar logs sem segredos.

## 9. Critérios globais de aceite

- Todas as páginas funcionam com banco vazio, fixtures sintéticas marcadas e dados reais válidos.
- Nenhum gráfico ou número operacional é inventado ou recalculado em duplicata.
- A UI nunca envia ordens nem contorna modo, gates, `HALT`/`KILL` ou reconciliação.
- Estados stale/desconhecidos são visíveis e não aparecem como saudáveis.
- Interface visual é coerente com a paleta, legível, navegável por teclado e explica termos técnicos.
- Testes de UI não precisam de credenciais ou rede e toda regressão do motor permanece verde.

## 10. Referências de design

- [Omarchy Gallery — Retro 82](https://omarchy.gallery/themes/retro-82)
- [Omarchy Manual — Extra Themes](https://learn.omacom.io/2/the-omarchy-manual/90/extra-themes)
- [Streamlit — multipage apps](https://docs.streamlit.io/develop/concepts/multipage-apps/overview)
- [Streamlit — Plotly charts](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart)
- [Streamlit — local app architecture](https://docs.streamlit.io/develop/concepts/architecture/run-your-app)


## 11. Integração com gates V9 e diagnóstico de atribuição

- Exibir `PASS_EXPLORATORY` em destaque sem confundi-lo com `PASS`; explicar que só autoriza investigação/paper e que dados `EXPLORATORY` ou `BAR_PROXY` nunca autorizam capital real. `G3` é `INACTIVE_NO_LIVE_PATH`.
- Apresentar métricas financeiras, bootstrap, DSR e resultado dos gates diretamente do motor/relatório imutável; a UI não calcula, arredonda para aprovar ou reinterpreta o estado.
- Apresentar separadamente `epsilon_prequential` (sinal) e a decomposição de retorno com betas congelados na entrada. Exibir aviso de que a atribuição é diagnóstico e não hedge efetivo. Separar reconciliação monetária do P&L.
- Laboratório de experimento deve exibir as nove variantes identificadas, custos 10/20 bps, lockbox bloqueado até freeze e os hashes correspondentes. Nunca revelar estatística/gráfico do lockbox antes do evento de congelamento autorizado.
- Modo paper usa endpoint paper validado; nenhum botão, campo, rota ou comando da UI pode referenciar ou habilitar endpoint live.
