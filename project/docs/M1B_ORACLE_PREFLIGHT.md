# M1-B — preflight Oracle Free (nenhum recurso criado)

**Estado:** `NOT_STARTED` — bloqueado até aprovação explícita do proprietário.
Este documento é o único entregável de M1-B. Nenhuma VM, VCN, bucket, IP ou chave foi
criada; nenhum comando OCI foi executado; nenhuma credencial foi lida ou solicitada.

`M1-B` é independente de `M1-A`: se a capacidade gratuita não existir, registrar
`BLOCKED` (B-011) e manter o software já validado. Nunca resolver falta de capacidade com
upgrade, Pay As You Go, trial ou recurso faturável.

## 1. Evidências a coletar na Console (uma linha por item)

| # | Item | Critério de aceite | Evidência exigida | Estado |
|---|---|---|---|---|
| 1 | Tenancy | modo **Always Free**, sem upgrade | captura da página de tenancy | PENDENTE |
| 2 | Região | região **home** da tenancy | captura do seletor de região | PENDENTE |
| 3 | Shape | rótulo literal `Always Free eligible` | captura da lista de shapes com rótulo | PENDENTE |
| 4 | OCPU/RAM | dentro de 1.500 OCPU-h e 9.000 GB-h mensais | captura do resumo da shape | PENDENTE |
| 5 | Block storage | total (boot + volumes) dentro da cota gratuita | captura de storage | PENDENTE |
| 6 | Custo | painel mostra `0.00` / Always Free | captura do resumo de preço | PENDENTE |
| 7 | Rede | VCN/subnet mínima; sem porta de UI/administração exposta | captura de Security List | PENDENTE |
| 8 | SSH | somente da origem do proprietário; chave privada nunca no repositório | captura de regra + confirmação | PENDENTE |
| 9 | Usuário | serviço roda como usuário sem privilégios, nunca `root` | plano escrito | PENDENTE |
| 10 | Timers | nenhuma unit `systemd` habilitada no M1 | `systemctl list-timers` vazio no host | PENDENTE |
| 11 | Segredos | nenhum segredo no host antes de M2a | confirmação do proprietário | PENDENTE |

## 2. Condições de bloqueio

Registrar `M1-B BLOCKED` (sem provisionar e sem alternativa paga) se qualquer condição
ocorrer:

- shape indisponível na região home ou `Out of host capacity`;
- qualquer recurso sem o rótulo `Always Free eligible`;
- Console exibindo preço diferente de zero;
- cota de block storage/Object Storage insuficiente para o mínimo necessário;
- necessidade de expor porta administrativa à Internet para operar.

## 3. Ordem de execução (somente após aprovação)

1. Proprietário aprova os 11 itens acima, um a um.
2. Criar apenas a VM elegível e a rede mínima; não criar bucket no M1 (isso é M6).
3. Instalar Python 3.12 e o pacote; rodar `swingtrade validate-config` e
   `swingtrade calendar-check` como smoke test local (offline).
4. **Não** habilitar timers, serviços ou campanha; não inserir credenciais.
5. Registrar no relatório do milestone: região, shape, OCPU/RAM, storage, custo exibido,
   endereço privado, política de SSH e confirmação de timers desligados.

## 4. O que M1-B não faz

- Não conecta à Alpaca, não lê credenciais, não baixa dados de mercado.
- Não cria `systemd` units nem cron.
- Não configura backup (M6) nem campanha (M7).
- Não promete disponibilidade: a VM Always Free pode ser reclamada por ociosidade.
