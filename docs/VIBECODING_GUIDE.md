# Guia passo a passo — construir o Sistema de Swing Trade com Cline (V9)

Este guia foi escrito para quem está aprendendo o projeto. Você não precisa dominar estatística, APIs ou infraestrutura para acompanhar cada etapa, mas precisa entender **o que está sendo testado, quais decisões são suas e quais resultados devem ser vistos antes de avançar**.

O Cline é o ajudante que escreve e testa o código. Ele não é o responsável por decidir se a estratégia é boa, se um dado é confiável ou se uma ação arriscada pode ser executada. Você aprova uma etapa de cada vez.

## A ideia geral em cinco passos

1. **Planejar:** pedir ao Cline que explique o milestone em linguagem simples e liste os arquivos que pretende mudar. Ainda não deve editar nada.
2. **Entender e aprovar:** ler o plano e responder às perguntas de decisão. Se não entender uma sigla, peça uma explicação e um exemplo antes de aprovar.
3. **Implementar:** autorizar somente aquele milestone. O Cline altera o código e executa os testes permitidos.
4. **Conferir:** revisar o relatório, as saídas reais dos testes e os dados que exigem sua aprovação.
5. **Parar:** não iniciar o próximo milestone até que você aprove explicitamente o resultado.

**Importante:** este ZIP contém especificações e configuração, não um bot pronto. O programa só existirá à medida que os milestones forem implementados e aprovados.

---

## 1. Antes de começar

### 1.1 Abra o projeto corretamente

1. Extraia o ZIP em uma pasta local.
2. Abra no VS Code a pasta do projeto — a que contém `AGENTS.md`, `config.yaml` e `docs/` (com `SPEC.md`, `VALIDATION_SPEC.md` etc.).
3. Confirme que a extensão Cline está habilitada e consegue ver esses arquivos.
4. Abra um terminal integrado do VS Code.
5. Inicialize Git, se ainda não existir, e faça um commit inicial antes de o agente alterar arquivos.

Comandos típicos:

```bash
git status --short
git init                 # somente se o repositório ainda não existir
git add .
git commit -m "baseline V9"
```

Se `git init` ou o commit já tiverem sido feitos, não os repita sem necessidade. Nunca adicione `.env`, `paper.env`, banco de dados, dados de mercado ou chaves ao Git. Revise `.gitignore`.

### 1.2 Onde encontrar cada informação

O mapa de fontes de verdade está no [`README.md`](../README.md) §Fontes de verdade, e
o mapa de arquivos/módulos para tarefas está em [`AGENT_MAP.md`](../AGENT_MAP.md).
Para saber o milestone atual sem ler vários documentos, rode `swingtrade status`
(ou `swingtrade next-milestone`). Se dois arquivos se contradisserem, não escolha por
conta própria: peça os dois trechos e marque `BLOCKED`.

### 1.3 Palavras que você precisa reconhecer

- **Milestone:** etapa pequena com objetivo e testes específicos.
- **API:** uma forma de um programa conversar com outro serviço, neste projeto a Alpaca ou um provedor de dados.
- **Paper trading:** ordens simuladas; não movimentam dinheiro real, mas também não provam que o resultado real seria igual.
- **IEX / SIP:** feeds diferentes de mercado. IEX é um subconjunto do volume negociado nos EUA; não pode ser chamado de volume consolidado SIP.
- **Point-in-time (PIT):** usar somente a informação que já estava disponível na data em que a decisão teria sido tomada.
- **Gate:** um conjunto de critérios de aprovação. `PASS` significa que os critérios foram satisfeitos; `BLOCKED` significa que falta uma condição ou evidência.
- **Hash:** uma espécie de impressão digital digital para conferir se arquivo/dados/código mudaram.
- **Look-ahead:** usar, sem perceber, informação do futuro para tomar uma decisão no passado. Isso invalida o teste.
- **RPO/RTO:** RPO mede quanto estado pode ter sido perdido desde o último backup; RTO mede quanto tempo foi observado até restaurar e reconciliar. São medidos em testes, não prometidos.

Você não precisa calcular essas métricas manualmente. Precisa conferir se o relatório mostra a fonte, o resultado e a limitação de cada uma.

---

## 2. Regras de segurança e custo

O contrato normativo completo está em [`AGENTS.md`](../AGENTS.md) §Segurança obrigatória.
Para conduzir o dia a dia, basta lembrar:

1. Custo recorrente de dados, runtime, API e hospedagem: **US$ 0**; sem trial, upgrade ou fallback pago.
2. Não existe caminho `live` na V9 — não peça nem aceite um.
3. Campanha, ordens e credenciais nunca são ativadas automaticamente; cada uma tem aprovação separada.
4. Testes unitários não usam Internet nem credenciais; não peça ao Cline que “termine o projeto inteiro”.
5. Nunca autorize mudar sinal, custos, sizing, thresholds ou gates porque um teste falhou.
6. Nunca use conta/chave alternativa para contornar quota de provedor.

### Como agir quando o Cline diz `BLOCKED`

Isso não significa necessariamente que o código está ruim. Pode significar que falta uma chave, a fonte não é gratuita, o teste revelou uma limitação ou você precisa tomar uma decisão. Peça: “Explique o bloqueio em português simples, mostre a evidência, diga quais opções existem e o que cada opção altera. Não edite nada até eu decidir.”

---

## 3. Segredos e chaves de API: o que você deve fazer

**Nunca envie as chaves ao ChatGPT, ao Cline, a um prompt, ao Git ou a uma captura de tela.** O agente só precisa saber se a variável está presente e se o teste autorizado passou — nunca o valor.

### 3.1 Chave da Alpaca Paper (somente depois de M2a planejado e aprovado)

1. Abra o painel da Alpaca e selecione a conta **Paper**, não Live.
2. Confirme que o saldo está alinhado a `risk.initial_cash_usd` (US$ 900 na configuração-base) ou aprove uma mudança registrada.
3. Peça ao Cline para explicar o plano M2a: quais endpoints read-only serão consultados e como provar que nenhuma ordem será enviada.
4. Só depois de aprovar esse plano, entre no servidor doméstico Debian por um método privado aprovado e insira as chaves no arquivo protegido `/etc/swingtrade/paper.env` seguindo `ORACLE_FREE_RUNBOOK.md`.
5. As variáveis permitidas são `ALPACA_PAPER_KEY_ID` e `ALPACA_PAPER_SECRET_KEY`. O arquivo deve ter permissões restritas ao usuário do serviço.
6. Faça você mesmo a inserção no servidor. Nunca cole a linha real no Cline nem peça que ele leia o arquivo de segredo.
7. Rode o comando de teste aprovado e compartilhe com o Cline apenas a saída **sanitizada**, sem cabeçalhos de autenticação, chaves, saldo que você não queira divulgar ou identificadores sensíveis.

M2a não envia ordens. M2b testa **uma ordem paper específica e seu cancelamento**, somente após você aprovar símbolo, lado, quantidade, limite e procedimento. Esse aceite não autoriza a estratégia automatizada.

### 3.2 Token de provedor de dados (somente após M2c)

1. Primeiro, o Cline deve entregar a auditoria: nome do provedor, URL oficial, plano usado, quota, licença, campos, timestamps e cobertura.
2. Você verifica se o plano está realmente gratuito e se a licença permite o uso pessoal pretendido.
3. Se for necessário um token, aprove explicitamente o provedor e os campos que serão consultados.
4. Só então insira o token no arquivo protegido do servidor. Não deixe tokens de fontes rejeitadas no ambiente.
5. O relatório informa apenas `token presente/ausente`, quota consumida e resultado. O token não é exibido.

O projeto menciona Tiingo como candidato, não como fonte já aprovada. A quota de símbolos únicos pode ser insuficiente para todo o universo. Se a auditoria falhar, a solução é continuar `shadow`, não comprar dados nem reduzir o universo sem uma decisão formal.

### 3.3 Chave do provedor do Cline

É diferente das credenciais do bot e pode gerar custo de tokens. Antes de conectar, confira preço, limites e saldo. Se seu objetivo for não pagar nada, não habilite um provedor pago; use somente uma opção cujo custo você verificou.

---

## 4. Como conduzir QUALQUER milestone

Repita os passos a seguir para M0, M1, M2a… e I1–I3.

### Passo A — pedir o plano, sem edição

Cole este prompt no Cline e substitua `Mxx` pelo milestone desejado:

> Leia `AGENTS.md`, `SPEC.md`, `VALIDATION_SPEC.md`, `config.yaml`, `IMPLEMENTATION_PLAN.md`, `docs/decisions.md` e o arquivo relevante de auditoria. Analise o estado atual do Git, código e testes. Explique o objetivo de Mxx em português simples, quais arquivos seriam alterados, quais testes serão executados, que dados/serviços são necessários e quais decisões eu preciso tomar. Nesta etapa não edite arquivos, não use rede, não leia segredos e não execute ordens. Termine com os itens que eu preciso aprovar.

Leia a resposta. Se houver termo desconhecido, peça uma explicação com exemplo. Confira se o plano faz somente o milestone escolhido.

### Passo B — aprovar o plano ou pedir ajustes

Antes de aprovar, confirme:

- Entendi o que será construído e para que serve?
- Os arquivos a alterar estão listados?
- O plano não muda uma regra quantitativa sem decisão registrada?
- Os testes não dependem de chaves/rede, exceto os testes externos que eu aprovei separadamente?
- O custo continua em US$ 0?
- O relatório final vai mostrar evidências e limitações?

Se algo estiver errado, responda com a correção ou peça novo plano. Sua aprovação autoriza apenas a implementação descrita, não os milestones seguintes.

### Passo C — pedir implementação limitada

Depois de aprovar o plano, cole:

> Implemente somente Mxx conforme o plano aprovado. Escreva primeiro testes determinísticos para os comportamentos exigidos e depois implemente o menor código suficiente. Não mude matemática, thresholds, custos, fills, sizing, benchmark, qualidade de dados ou gates. Não use rede nem credenciais, exceto o teste específico que aprovei. Se surgir uma ambiguidade, limitação ou requisito de custo, pare em `BLOCKED` e explique. Não avance para outro milestone. Rode testes reais, revise as alterações e produza o relatório de aceite.

### Passo D — revisar o relatório

O Cline deve fornecer:

1. Lista dos arquivos alterados e resumo do que mudou.
2. Comandos executados e respectivas saídas reais.
3. Testes aprovados, reprovados e **não executados**.
4. Decisões em aberto e bloqueios.
5. Evidência dos dados, origem, timestamps, quota, licença e lacunas.
6. Hash do commit/config/dados quando aplicável.
7. Confirmação de que nenhum segredo apareceu e de que ordens/campanhas continuam desabilitadas.
8. Passos de recuperação ou rollback.

Não aceite “tudo funciona” sem comandos/saídas. Se o agente disser que um teste passou sem executá-lo, peça correção do relatório.

### Passo E — decidir se pode avançar

Classifique o resultado:

- **APROVAR:** todos os aceites foram demonstrados, sem bloqueio relevante.
- **REVISAR:** há um problema corrigível no mesmo milestone; peça ajuste e nova bateria de testes.
- **BLOQUEAR:** falta informação, licença, segurança ou evidência. Não avance.

Use uma resposta explícita, por exemplo:

> Aprovo Mxx conforme o relatório `<commit/hash>`. Autorizo somente Mxy, o próximo milestone indicado no plano. Permanecem bloqueados: `<lista>`.

Para M2b e M7, essa resposta genérica não basta: você precisa autorizar claramente a ordem exata ou a campanha de estratégia. Não inclua chaves no texto.

---

## 5. O que você precisa conferir em cada milestone

| Milestone | O que você deve entender e aprovar | O que ainda não está autorizado |
|---|---|---|
| **M0 — segurança** | `config.yaml` é validado; ordens/campanha começam desligadas; ledger e bloqueio de `live` existem; testes sem rede passam. | Rede, credenciais e ordens. |
| **M1 — armazenamento e calendário** | Datas, timezone Nova York, horário de fechamento antecipado, estado salvo, idempotência e janela perdida. | Timers de campanha ativos. A VM só pode ser criada se a Console marcar todos os recursos como gratuitos. |
| **M2a — Alpaca read-only** | Lista de endpoints/campos; conta confirma Paper; feed IEX e frescor; logs não mostram segredos; nenhuma chamada de ordem. | Enviar/cancelar ordem; iniciar campanha. |
| **M2b — ordem controlada** | Símbolo, lado, quantidade, preço limite, validade, `client_order_id`, limite de parada, resultado do cancelamento e reconciliação. | Qualquer outra ordem e campanha da estratégia. |
| **M2c — fontes gratuitas** | Plano, endpoint, licença, limites, cobertura, ativos deslistados, volume usado na liquidez, timestamps e demanda real de símbolos/mês. | Usar provedor ainda não aprovado; ativar estratégia se a liquidez não tiver fonte válida. |
| **M3 — matemática** | Igualdade da régua; equivalência ADF; casos-limite; placebos; resultados negativos e limites de validade. | Declarar placebo OU aprovado sem D-021. |
| **M4 — backtest/gates** | Custos, benchmark, métricas, C1–C13, S0–S8, DSR, calibração e integridade/contaminação do lockbox. | Tratar backtest como garantia de resultado futuro ou liberar ordens automaticamente. |
| **M5 — telemetria paper** | Ciclos vazios registrados, eventos de ordem, latência, erros, sinais descartados, NAV e relatórios persistidos. | Campanha contínua. |
| **M6 — backup/recovery** | Restore em lugar separado, hashes corretos, banco coerente, RPO/RTO observados, reconciliação da Alpaca, timers ainda desligados. | Campanha até passar backup/restore. |
| **M7 — campanha** | Relatório preflight, dados atuais válidos, quotas, backup, HALT/KILL, limites, horários e procedimento de parada. Primeiro `shadow`. | `paper_execution` até nova aprovação explícita. Live nunca. |
| **I1 — cockpit** | Cada número aponta para uma fonte persistida; ausência/staleness são claros. | Botões de trading direto. |
| **I2 — operação** | Estados de ordens, reconciliação, saúde, quota, backup e alertas são compreensíveis. | Enviar/cancelar ordens discricionárias pela UI. |
| **I3 — pesquisa** | Relatórios, experimentos, gates e exportações sem segredos; resultados antigos não podem ser apagados. | Modificar parâmetros de produção sem registro/aprovação. |

---

## 6. Como avaliar dados sem precisar ser especialista

Para cada provedor, peça uma tabela respondendo:

- Qual é o nome exato do plano usado e quanto custa por mês?
- A página oficial confirma que custa US$ 0?
- Quantos símbolos únicos, chamadas e bytes são permitidos, e em qual período?
- O dado é IEX, SIP consolidado, EOD composto ou outro feed?
- Quais datas estão disponíveis? Existem ações deslistadas?
- Os timestamps mostram quando a informação ficou disponível ou apenas quando o evento ocorreu?
- A licença permite armazenar e usar os dados no seu próprio programa?
- Quantos símbolos a estratégia realmente exigirá em um mês normal e em um backfill?
- O relatório aponta claramente o que a fonte **não** fornece?

Você não precisa concluir se um provedor é estatisticamente perfeito. Precisa exigir evidências objetivas e não aceitar o rótulo `FORMAL` sem cada requisito da SPEC. Para cotas, confirme que o ledger calcula a demanda e para antes de atingir o limite. Para preço/volume, confirme que o relatório não mistura feed IEX com volume de outra fonte na mesma medida sem uma regra auditada.

Se a conclusão for “não existe fonte gratuita suficiente”, a decisão correta é `BLOCKED` para ordens da estratégia; o sistema ainda pode testar conexão, persistência e reconciliação com campanhas de observação autorizadas.

---

## 7. Servidor doméstico Debian Trixie: preflight antes do deploy

Antes de instalar o runtime, o Cline deve propor o preflight do computador Debian Trixie real: versão do sistema, recursos e disco disponíveis, Python 3.12 isolado, sincronização de relógio, reinício, conectividade de saída, usuário de serviço, acesso privado e destino de backup fora do host. Não substituir o Python do sistema. Não contratar serviços, comprar hardware, encaminhar portas administrativas nem expor UI à Internet. Custos domésticos incrementais de energia/internet são considerados desprezíveis pelo proprietário, sem quantificação.

### Testes no host e acesso do agente

Separe os testes offline executados no workspace dos testes que dependem do Debian, da conta Paper ou de outros recursos do host. O agente não recebe acesso direto ao servidor, à chave privada SSH nem aos arquivos de segredos. Quando um teste no host for autorizado, o proprietário inicia e controla a sessão, executa o comando aprovado e compartilha apenas a saída sanitizada.

Um `push` ou a aprovação de um milestone não autoriza deploy, execução remota ou testes no host; essas etapas permanecem manuais e exigem a aprovação específica prevista para o teste. Qualquer automação futura que conceda execução remota ou acesso persistente precisa de plano e aprovação próprios, sem expor serviços administrativos à Internet.

Antes de M1-B ser aceito, confira:

- usuário do sistema sem privilégios e SSH com chave protegida;
- nenhuma porta administrativa exposta ao público;
- timers inicialmente desligados;
- destino de backup externo ao host, já disponível e sem gasto recorrente aprovado;
- restore testado em diretório/ambiente separado em M6;
- RPO/RTO medidos e apresentados como observações, não garantias;
- após recovery, reconciliação com Alpaca antes de reativar qualquer campanha.

A máquina, energia e internet domésticas podem ficar indisponíveis. O sistema precisa tolerar janela perdida, registrar `MISSED_WINDOW`, não enviar ordens atrasadas e reconstruir seu estado a partir de backup + reconciliação.

---

## 8. Proibições que não mudam

O contrato completo está em [`AGENTS.md`](../AGENTS.md); as listas não são repetidas
aqui para não divergirem. Do ponto de vista de quem revisa um relatório, basta exigir:

- nenhum segredo em prompt, Git, banco, relatório ou log;
- nenhum caminho `live`, nenhuma ordem enviada sem autorização específica;
- nenhuma mudança de threshold/sizing/custo/universo/benchmark/fill/gate para obter aprovação;
- nenhum resultado negativo apagado ou reescrito;
- nenhuma promessa de lucro, de fidelidade de fill ou de disponibilidade doméstica.

Se o relatório não demonstrar isso, o milestone não é aprovado.

---

## 9. Prompt de auditoria antes de entregar um milestone

> Faça a auditoria final de Mxx sem mudar o escopo. Leia o diff inteiro. Verifique: dados futuros/look-ahead; configuração/segredos; caminho live; limites de risco; idempotência/reconciliação; quotas/licenças; estados `BLOCKED/UNKNOWN`; testes que não rodaram; documentação e hashes. Execute os comandos aplicáveis e reporte saídas reais. Liste limitações e arquivos que eu preciso ler. Não inicie o próximo milestone.

## 10. Última regra

Você não precisa aceitar uma implementação só porque o agente diz que ela está correta. Você precisa ter um relatório que explique o que foi testado, com qual dado, o que passou, o que falhou e o que ainda não é possível provar. **Aprovar o software significa autorizar o próximo passo, não declarar a estratégia lucrativa.**
