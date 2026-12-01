# Runbook — servidor doméstico Debian Trixie (V9)

Este documento mantém o caminho histórico `ORACLE_FREE_RUNBOOK.md` para não quebrar
referências do aceite M1 anterior; o runbook vigente é para o computador doméstico do
proprietário com Debian Trixie. M0 e M1-A estão aceitos, mas nenhum serviço/timer foi
criado. M1-B qualifica o host sem credenciais, serviços ou timers. M2a/M2b usam o host
após aprovações específicas. Concluir M0–M6 e todos os aceites antes de M7; só M7 pode
autorizar timers de campanha. Criar unidades `systemd oneshot` + timers timezone-aware,
inicialmente desabilitados. Não manter loop de polling de mercado o dia todo.

## 1. Hospedagem e custos

- O host previsto é o computador doméstico existente com Debian Trixie; não provisionar OCI nem outro serviço de nuvem.
- Não comprar hardware, contratar armazenamento/serviços nem iniciar trials nesta versão. Dados e serviços externos pagos ou fallback pago são proibidos.
- O proprietário considera desprezíveis os custos incrementais domésticos de energia e internet; eles não são quantificados no orçamento. Isso não significa custo físico literalmente zero.
- Se não houver espaço ou destino independente de backup já disponível sem gasto recorrente aprovado, parar em `BLOCKED`; não substituir o requisito por backup no mesmo host.

## 2. Usuário, acesso e rede

- Rodar a aplicação com usuário Linux sem privilégios, nunca como `root`.
- Administração somente pela LAN ou por mecanismo de acesso privado previamente aprovado. Não encaminhar portas no roteador nem expor SSH, Streamlit ou porta administrativa à Internet.
- Se SSH for usado na LAN, autenticar por chave pessoal protegida; a chave privada nunca vai ao Cline ou repositório.
- Testes no host são iniciados e controlados pelo proprietário; o agente não recebe acesso direto. Ver [`VIBECODING_GUIDE.md`](VIBECODING_GUIDE.md) §7.
- Serviços de campanha e UI devem escutar somente em `127.0.0.1` ou interface privada autorizada. Alertas externos são opcionais e ficam desativados por padrão.
- M2a/M2b precisam de conectividade de saída para os endpoints autorizados; não exigem porta de entrada pública.
- Alertas externos são opcionais e ficam desativados por padrão.

## 3. Credenciais Alpaca paper

1. No dashboard, selecione explicitamente a conta **Paper** e crie/consulte as chaves dessa conta.
2. Confirme saldo paper consistente com `risk.initial_cash_usd: 900.0`. Se diferente, escolha ajustar conta ou config e registre antes da campanha. Não resetar depois de iniciar: o reset pode apagar histórico paper e quebrar comparabilidade.
3. Não armazenar segredos em `config.yaml`, `.env` versionado, código, logs, SQLite, Parquet ou relatórios.
4. Depois de aprovar M2a, inserir chaves diretamente no servidor em `/etc/swingtrade/paper.env`, por exemplo:

   ```dotenv
   ALPACA_PAPER_KEY_ID=valor_inserido_localmente
   ALPACA_PAPER_SECRET_KEY=valor_inserido_localmente
   ```

   Os valores acima são placeholders. Definir dono/grupo do serviço e permissão `0640` ou `0600` quando o arquivo pertence ao usuário de serviço. Não colar as chaves no chat/Cline.
5. Adaptador deve usar host fixo `https://paper-api.alpaca.markets` e `paper=True`; nenhuma base URL configurável. Não depender do formato da chave para detectar live: o caminho live não existe.
6. M2a é read-only. Submeter/cancelar uma ordem é outra aprovação (M2b), com tipo, lado, quantidade, limite, cancelamento e critério de sucesso revisados antes.
7. Em suspeita de exposição, revogar/rotacionar chaves no dashboard e registrar incidente sem revelar segredo.
8. Se M2c aprovar Tiingo EOD Composite para paper exploratório, inserir `TIINGO_API_TOKEN` no mesmo arquivo protegido, sem incluí-lo na configuração ou nos logs. Se M2c aprovar Finnhub para agenda futura e comprovar que a cota usada é gratuita, adicionar `FINNHUB_API_KEY` ao arquivo protegido. `FRED_API_KEY` está aprovada para uso interno `EXPLORATORY` (D-045) e fica no mesmo arquivo protegido; a chave não vai para config, logs, banco ou relatórios. Se uma fonte não for aprovada, não adicionar nem solicitar seu token.

## 4. Scheduler/janelas

- Usar `America/New_York` e calendário da bolsa para DST, feriados e early close; não fixar offsets UTC.
- Preferir timers `systemd`/agendador para disparar tarefas curtas `oneshot`; se houver dispatcher único, ele dorme sem polling. Fora das janelas, não consultar mercado nem recalcular sinais.
- Ingerir dados D−1, atualizar contexto, calcular sinais próximo ao fechamento, executar ordens autorizadas e reconciliar após fechamento. Minutos são os de `config.yaml`/`SPEC.md`.
- Cada etapa tem chave idempotente por sessão; restart não duplica rotina. Janela perdida gera `MISSED_WINDOW`, sem ordens catch-up.
- Estados pendentes/desconhecidos exigem reconciliação adicional. Stops não ficam residentes na corretora na hipótese atual; gaps são um risco explícito.

## 5. Dados e métricas

- Alpaca Paper Only usa feed IEX segundo a documentação da Alpaca. Não tratar IEX como SIP; salvar feed, origem e timestamp junto a cada observação.
- Paper não replica integralmente impacto, fila de limit orders, slippage de latência ou dividendos. Resultados são simulação, não estimativa garantida de live.
- SQLite guarda estado/eventos/campanhas/trials; Parquet guarda séries e snapshots; CSV é exportação. Backup só conta após restore testado.
- Registrar ciclos vazios, rotinas perdidas, dados stale, erros/retries, fills parciais, cancelamentos, estado desconhecido, posição residual, NAV/drawdown/benchmark e hashes.

## 6. Disponibilidade doméstica e backup durável

- Falta de energia, queda da internet, reinício ou falha do computador podem interromper o serviço. Não há alta disponibilidade nem promessa de janela atendida; registrar `MISSED_WINDOW` e nunca executar catch-up.
- Antes de M7, escolher e aprovar um destino de backup já disponível, separado fisicamente do host e sem gasto recorrente novo (por exemplo, mídia externa ou outro host já existente). Nuvem não é pressuposta nem aprovada por esta decisão.
- Fazer backup consistente via API de backup do SQLite/checkpoint, configuração não secreta, ledger/eventos, relatórios, hashes e manifesto; usar compactação, criptografia e nomes versionados. Não incluir segredos. Dados de mercado brutos/derivados só entram se a auditoria confirmar permissão.
- Aplicar retenção limitada e limite de armazenamento; falha de cópia, espaço ou verificação deve bloquear novas ordens da estratégia, emitir alerta e preservar o estado local. O modo `shadow` pode registrar o incidente sem novas ordens.
- Restaurar em diretório/ambiente separado, verificar hashes, ledger e reconciliação de conta. Se Parquet não estiver incluído, reconstruir cache apenas por ingestão permitida e repetir o preflight. Backup no próprio host ou em disco interno do mesmo computador não protege contra falha/perda do host.
- **Medir, não prometer:** em cada restore drill, registrar `backup_created_at`, último evento confirmado no backup, `restore_started_at`, `restore_completed_at`, hashes esperados/obtidos, tamanho restaurado, itens ausentes e resultado da reconciliação. Calcular RPO observado (diferença entre o instante da falha simulada e o último estado consistente) e RTO observado (tempo da restauração até estado reconciliado). A V9 não fixa prazo de recuperação: substituição do computador, energia, internet e serviços externos podem atrasar o retorno.
- **Falha de recuperação:** manter timers/campanha desligados, marcar `RECOVERY_BLOCKED`, não enviar ordens novas e reconciliar conta Alpaca antes de decidir se uma posição ou ordem ficou aberta. Nunca reexecutar uma janela passada.
- Após recuperação do host, conferir o último backup, recuperar estado e reconciliar conta Alpaca antes de reativar qualquer timer.

## 7. Checklist

- [ ] Debian Trixie e Python 3.12 isolado verificados no host.
- [ ] Recursos/disco, relógio, reinício e conectividade de saída verificados.
- [ ] Sem serviço/timer do projeto habilitado; nenhuma credencial antes de M2a.
- [ ] Acesso administrativo restrito à LAN ou mecanismo privado aprovado; nenhuma porta pública encaminhada.
- [ ] Destino de backup externo ao host existe e não exige gasto recorrente novo.
- [ ] Usuário sem privilégios, SSH e portas mínimas.
- [ ] `config.yaml` validado, modo `paper`, `live_enabled=false`.
- [ ] Campanha/ordens desabilitadas até aprovação.
- [ ] Persistência, permissões, backup e restore testados; RPO/RTO observados registrados; reconciliação pós-restore aprovada.
- [ ] Chaves paper inseridas diretamente no servidor após M2a; nunca no prompt.
- [ ] Smoke test read-only aprovado; ordem controlada aprovada separadamente.
- [ ] Scheduler DST/early close/missed-window/restart testados.
- [ ] Feed IEX rotulado e fonte/cobertura auditadas.
- [ ] Relatório de prontidão aprovado; campanha autorizada explicitamente.

## 8. Preflight M1-B (qualificação do host existente)

**Estado:** `NOT_STARTED` — bloqueado até evidências e aprovação do proprietário (B-017). A mudança de plano não comprova que o computador foi inspecionado/configurado: nenhum teste neste host, credencial, serviço ou timer foi executado por esta alteração documental. M1-B é independente de M1-A; se algum requisito do host ou backup externo não puder ser comprovado sem custo recorrente novo, manter `BLOCKED`.

### 8.1 Evidências a coletar no host

| # | Item | Critério de aceite | Evidência exigida | Estado |
|---|---|---|---|---|
| 1 | Sistema | Debian Trixie; registrar versão exata | saída sanitizada de `/etc/os-release` | PENDENTE |
| 2 | Recursos/disco | CPU, RAM e espaço disponível suficientes para o escopo; sem limiar inventado | inventário local e espaço dos volumes usados | PENDENTE |
| 3 | Python | runtime 3.12 isolado, sem substituir Python do sistema | versão do executável de ambiente | PENDENTE |
| 4 | Persistência | inicialização/reinício não perde o diretório de dados esperado | checklist de restart e verificação offline | PENDENTE |
| 5 | Relógio/rede | relógio sincronizado e saída HTTPS funcional para endpoints autorizados | estado local de sincronização e teste aprovado/sanitizado | PENDENTE |
| 6 | Conta do serviço | usuário sem privilégios, sem shell/admin desnecessário | plano/permissões revisados localmente | PENDENTE |
| 7 | Acesso | administração somente LAN/acesso privado; sem encaminhamento público | revisão do firewall/roteador sem dados sensíveis | PENDENTE |
| 8 | Serviços/timers | nenhum serviço ou timer `swingtrade` habilitado | inspeção das units do projeto | PENDENTE |
| 9 | Segredos | nenhum segredo no host antes de M2a | confirmação do proprietário | PENDENTE |
| 10 | Backup | destino já disponível, separado do host, com espaço e sem gasto recorrente novo | teste de cópia/restauração sem dados sensíveis | PENDENTE |
| 11 | Custo | custos incrementais de energia/internet considerados desprezíveis pelo proprietário; nenhum serviço cobrado | confirmação do proprietário e configuração sem cloud spend | PENDENTE |

### 8.2 Condições de bloqueio

Registrar `M1-B BLOCKED` se: sistema/Python exigidos não forem verificáveis sem substituir Python do sistema; recursos ou persistência forem insuficientes; não houver conectividade de saída necessária; acesso administrativo exigir porta pública; ou não houver destino de backup externo já disponível sem gasto recorrente novo. Não resolver bloqueios comprando hardware ou contratando serviço.

### 8.3 Ordem de execução (somente após aprovação)

1. Obter aprovação do proprietário para o plano de inspeção do host e do backup; não alterar firmware/roteador nem instalar serviços pagos.
2. Coletar as evidências locais da tabela, sanitizando saídas e removendo nomes de usuário, IPs e dados privados desnecessários.
3. Executar `swingtrade doctor`, `swingtrade calendar-check` e `pytest -m "safety or meta"`; verificar ambiente Python 3.12 e persistência sem rede/ordens.
4. **Não** habilitar timers, serviços ou campanha; não inserir credenciais.
5. Registrar Debian, hardware/espaço relevante, Python, persistência, relógio/rede, política de acesso, destino externo e confirmação de serviços/timers desligados.

### 8.4 O que M1-B não faz

Não conecta à Alpaca, não lê credenciais, não baixa dados de mercado; não cria `systemd` units nem cron; não configura o backup operacional nem os drills de restore (M6); não autoriza campanha (M7); não promete disponibilidade de energia, internet ou host.
