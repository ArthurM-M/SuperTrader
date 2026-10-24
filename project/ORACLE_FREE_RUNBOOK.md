# Runbook — Oracle Cloud Always Free (V9)

Este documento prepara a implantação futura. O pacote já contém M0 e M1-A (PIT, Parquet,
calendário e scheduler), mas nenhum serviço/timer foi criado. O preflight obrigatório de
M1-B está em [`docs/M1B_ORACLE_PREFLIGHT.md`](docs/M1B_ORACLE_PREFLIGHT.md): nenhum
recurso Oracle pode ser criado antes da aprovação do proprietário sobre região, rede,
elegibilidade Always Free e custo exibido na Console. M1 pode preparar o host e M2a/M2b
validar a Alpaca sem timers. Concluir M0–M6 e todos os aceites antes de M7; só M7 pode
autorizar a ativação de timers de campanha. Criar unidades `systemd` `oneshot` + timers
timezone-aware, inicialmente desabilitados; habilitação de campanha é M7. Não manter loop
de polling de mercado o dia todo.

## 1. Custo e recursos

- Provisionar somente recursos que a Console marque explicitamente como **Always Free eligible**, na região home da tenancy.
- A documentação oficial consultada descreve 1.500 OCPU-horas e 9.000 GB-horas mensais para A1 (equivalente a 2 OCPUs/12 GB para uso no mês), além de até duas instâncias Micro elegíveis; a combinação disponível depende da tenancy, região e volumes. A Console da sua conta e o rótulo `Always Free eligible` são a verificação final. Isso não garante capacidade disponível.
- Não habilitar Pay As You Go, não criar recursos pagos, não escolher formas com cobrança e não resolver `out of host capacity` via provisionamento pago.
- Conferir quotas, volumes, snapshots, IPs e outros recursos; se a Console mostrar preço, pare.
- Referências oficiais para revalidar antes do deploy: [recursos Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm); [FAQ do Modo Gratuito da Oracle Brasil](https://www.oracle.com/br/cloud/free/faq/). A política de reclamation de instâncias ociosas e as cotas de Object Storage estão na mesma documentação Always Free.

## 2. Usuário e rede

- Rodar a aplicação com usuário Linux sem privilégios, nunca como `root`.
- SSH por chave pessoal protegida; restringir IP/firewall quando possível. Chave privada SSH nunca vai ao Cline ou repositório.
- Não expor Streamlit/porta de administração à Internet. Usar `127.0.0.1` com túnel SSH ou rede autorizada.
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
8. Se M2c aprovar Tiingo EOD Composite para paper exploratório, inserir `TIINGO_API_TOKEN` no mesmo arquivo protegido, sem incluí-lo na configuração ou nos logs. Se M2c aprovar Finnhub para agenda futura e comprovar que a cota usada é gratuita, adicionar `FINNHUB_API_KEY` ao arquivo protegido. `FRED_API_KEY` só é necessário se o adaptador FRED escolhido usar endpoint autenticado; se não, não solicitar. Se uma fonte não for aprovada, não adicionar nem solicitar seu token.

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

## 6. Reclaim de instância e backup durável

A Oracle documenta que instâncias Always Free ociosas podem ser reclamadas: a instância pode ser considerada ociosa quando, durante sete dias, o percentil 95 de CPU fica abaixo de 20%, a utilização de rede fica abaixo de 20% e, para A1, memória fica abaixo de 20%. Revalidar os critérios no documento oficial antes do deploy. Um workload swing trade que roda poucos minutos por sessão pode não manter utilização suficiente. **Não gere carga artificial para evitar reclaim e não trate a VM como disponibilidade garantida.** A conta OCI também pode estar sujeita a condições de suspensão por inatividade. Confirme avisos na Console e monitore a VM.

- Criar um bucket privado em Object Storage na região home somente se a Console confirmar elegibilidade Always Free. A documentação Oracle indica quota gratuita limitada (normalmente 20 GB combinados em uma conta só Always Free e até 50.000 requisições/mês; conferir os limites atuais da conta).
- Ativar `backup.enabled` somente depois de aprovar nome do bucket, limite/retention e acesso; usar Instance Principal com política mínima quando viável. Nunca embutir chave OCI no repositório ou Cline. Antes de liberar campanha, testar que a instância consegue gravar, listar e ler objetos apenas no bucket autorizado.
- Fazer backup consistente via API de backup do SQLite/checkpoint, configuração não secreta, ledger/eventos, relatórios, hashes e manifesto; usar compactação, criptografia e nomes versionados. Não incluir segredos. Dados de mercado brutos/derivados só entram no backup se a auditoria confirmar permissão e couberem na quota. Se a cache Parquet não puder ser restaurada por licença/cota, reconstruí-la apenas por ingestão permitida e manter `shadow` até os dados passarem pelo preflight.
- Aplicar retenção limitada e limite de armazenamento em configuração; falha de upload, espaço ou verificação deve bloquear novas ordens da estratégia, emitir alerta e preservar o estado local. O modo `shadow` pode registrar o incidente sem novas ordens.
- Antes de ativar a campanha, restaurar um backup em diretório/ambiente separado, verificar hashes, ledger e reconciliação de conta. Se Parquet estiver incluído, verificar seus hashes; se não estiver, reconstruir a cache com fonte autorizada e repetir o preflight antes de liberar sinais/ordens. Repetir periodicamente. Um backup local no boot volume sozinho não é proteção suficiente contra perda/reclaim da VM.
- **Medir, não prometer:** em cada restore drill, registrar `backup_created_at`, último evento confirmado no backup, `restore_started_at`, `restore_completed_at`, hashes esperados/obtidos, tamanho restaurado, itens ausentes e resultado da reconciliação. Calcular RPO observado (diferença entre o instante da falha simulada e o último estado consistente) e RTO observado (tempo da restauração até estado reconciliado). A V9 não fixa promessa de 15 minutos, pois a criação da VM depende de capacidade e serviços externos.
- **Falha de recuperação:** manter timers/campanha desligados, marcar `RECOVERY_BLOCKED`, não enviar ordens novas e reconciliar conta Alpaca antes de decidir se uma posição ou ordem ficou aberta. Nunca reexecutar uma janela passada.
- Se a VM ficar indisponível, a janela ausente vira `MISSED_WINDOW`, sem envio retroativo. Após recriar/recuperar a instância, conferir o último backup, recuperar estado e reconciliar conta Alpaca antes de reativar qualquer timer.

## 7. Checklist

- [ ] Região home e recursos marcados Always Free.
- [ ] Nenhum upgrade/recurso faturável.
- [ ] Usuário sem privilégios, SSH e portas mínimas.
- [ ] `config.yaml` validado, modo `paper`, `live_enabled=false`.
- [ ] Campanha/ordens desabilitadas até aprovação.
- [ ] Persistência, permissões, backup e restore testados; RPO/RTO observados registrados; reconciliação pós-restore aprovada.
- [ ] Chaves paper inseridas diretamente no servidor após M2a; nunca no prompt.
- [ ] Smoke test read-only aprovado; ordem controlada aprovada separadamente.
- [ ] Scheduler DST/early close/missed-window/restart testados.
- [ ] Feed IEX rotulado e fonte/cobertura auditadas.
- [ ] Relatório de prontidão aprovado; campanha autorizada explicitamente.
