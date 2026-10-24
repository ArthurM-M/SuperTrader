# Alterações da V9 — Sistema Quantitativo de Swing Trade

**Data:** 24/10/2026  
**Base:** pacote documental V8.  
**Natureza:** revisão de especificação, configuração, plano operacional e guia; não é a implementação do motor Python.

## Resumo executivo

A V9 não altera a hipótese central de reversão à média, as features, os benchmarks nem os limiares científicos existentes. Ela converte riscos documentais em regras implementáveis e testes de aceite, mantendo orçamento recorrente US$ 0, Oracle Always Free, Alpaca Paper e ausência completa de caminho live.

## Alterações aplicadas

### 1. Quotas de dados (D-020/D-024)

- Configuração `data.quota_guard` para preflight, verificação de limites, margem inicial de 10%, ledger de uso, cache incremental e parada segura.
- Registro planejado de símbolos únicos por mês, requisições por janela, bytes, erros e data da verificação do plano.
- Backfill em lote bloqueado enquanto as quotas estiverem `UNVERIFIED`.
- Proibido reduzir o universo, mudar o limiar de US$ 50 milhões, tratar IEX como volume consolidado ou rotacionar contas para contornar limites.
- Mantida a decisão de permanecer `shadow` se não houver volume de liquidez gratuito válido.

### 2. Oracle e recuperação (D-019)

- Backup consistente do SQLite, hashes, metadados e ledger em bucket privado Always Free aprovado.
- Teste de restauração isolada e reconciliação com Alpaca antes de reativar timers.
- RPO/RTO passam a ser medidos em cada teste. Não há promessa fixa de 15 minutos nem garantia de que haverá capacidade livre na região.
- Falha de backup/restore bloqueia ordens da estratégia. Janela perdida continua `MISSED_WINDOW`, sem catch-up.

### 3. Validação de OU (D-021)

- Métrica primária definida como taxa de falsas aceitações do modelo OU, pontuando apenas a última janela válida de cada trajetória sintética independente.
- Dois cenários nulos: passeio aleatório com inovações Gaussianas e passeio aleatório com inovações t(5) padronizadas; 1.000 trajetórias de 252 sessões por cenário, seed base 21021.
- Critério proposto: limite superior unilateral Clopper–Pearson de 95% ≤5%, equivalente a no máximo 38 falsas aceitações em 1.000 para cada cenário.
- Controles positivos OU com meias-vidas de 3, 7 e 15 sessões.
- `registered=false` e `official_gate_enabled=false` permanecem no YAML até aprovação humana, incluindo o critério mínimo de poder dos controles positivos.
- Placebo OU permanece distinto do placebo de seleção C11 e da calibração do Gate 1.
- A definição binomial primária testa o detector univariado OU; estabilidade de betas e filtros de painel são testados com fixtures separados, evitando misturar unidades de análise.

### 4. Risco de gaps

- Configurados cenários -10%, -20% e -30%, individualmente, por setor e em toda a carteira.
- Relatórios mostram impacto no NAV antes/depois dos custos. Com peso de 25%, gap de -20% implica aproximadamente -5% do NAV para a posição isolada, antes de custos.
- `max_weight_per_asset=0.25` foi preservado. Reduzir para 20% para visar aproximadamente 4% de impacto isolado exigiria nova decisão e backtests.
- A documentação deixa claro que o stop end-of-day não é stop residente nem garante perda máxima.

### 5. Ordens fracionárias

- M2b segue como teste controlado da combinação `fractional qty + limit + day`, seguido de cancelamento, consulta de fills e reconciliação.
- Não presume a aceitação/rejeição final e não permite fallback silencioso para `market`.

### 6. Gates separados

- Prontidão dos dados (`DATA_READINESS`), avaliação científica (`SCIENTIFIC_GATE`) e prontidão operacional (`PAPER_OPERATIONAL_GATE`) são separadas.
- `PASS_EXPLORATORY` é resultado do motor, não uma configuração nem uma meta.
- Resultado exploratório ou negativo não se transforma em prova financeira. Testes isolados de API podem ocorrer sem liberar a estratégia.

### 7. Guia de vibecoding

`VIBECODING_GUIDE.md` foi totalmente reescrito em linguagem para iniciantes. Inclui:

- preparação de pasta/Git e mapa de arquivos;
- glossário de termos como PIT, gate, IEX/SIP e RPO/RTO;
- prompts prontos para planejar, implementar e auditar um milestone;
- checklist universal de aprovação;
- tabelas de o que o usuário precisa conferir em cada milestone;
- instruções exatas de quando inserir a chave Alpaca e tokens de dados, sempre diretamente no servidor;
- explicação simples do que fazer quando houver `BLOCKED`, `FAIL` ou falta de evidência.

## Arquivos atualizados

- `SPEC.md`
- `VALIDATION_SPEC.md`
- `config.yaml`
- `IMPLEMENTATION_PLAN.md`
- `VIBECODING_GUIDE.md`
- `docs/decisions.md`
- `docs/DATA_SOURCE_AUDIT.md`
- `ORACLE_FREE_RUNBOOK.md`
- `GUI_SPEC.md`
- `AGENTS.md`
- `.clinerules/01-project-safety.md`
- `README.md`
- `docs/CHANGELOG.md`
- `docs/MANIFEST.md` (gerado após as alterações)

## Verificações realizadas nesta entrega

- YAML parseável e campos novos presentes.
- Campanha e ordens de estratégia continuam `false` por padrão.
- `live_enabled` continua `false`; host Alpaca é fixo em paper.
- Parâmetros de gap stress não alteram automaticamente o sizing de 25%.
- O placebo OU não pode rodar oficialmente até aprovação (`registered=false`, `official_gate_enabled=false`).
- Links Markdown relativos e manifesto SHA-256 conferidos.
- ZIP testado por `unzip -t`.

## Limitações mantidas

- Este pacote é documental/configuracional; não inclui o motor Python implementado.
- A cobertura gratuita necessária ao filtro de liquidez e à validação formal não está comprovada até M2c.
- O protocolo de placebo requer aprovação humana do poder mínimo dos controles positivos antes do ensaio oficial.
- Disponibilidade da Oracle, aceitação de ordem fracionária paper e fidelidade dos dados dependem de testes atuais no ambiente do usuário.
