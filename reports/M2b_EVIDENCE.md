# M2b — evidências da ordem Paper controlada e cancelamento

Aceite: **PASS** (2026-11-30, D-044). O proprietário aprovou explicitamente a ordem e
seu cancelamento, revisou o estado no dashboard Paper da Alpaca e os eventos do ledger,
e aceitou formalmente M2b. A evidência confirma uma ordem isolada; não habilita estratégia,
campanha contínua ou capital real.

## Evidência operacional sanitizada

Ordem aprovada: referência `M2B-ORDER-002`; AAPL `buy`, quantidade `0.3`, limite
`USD 354`, `limit/day`, notional máximo `USD 106.20`. O `client_order_id` foi
`3eccea2a-4069-4be0-bf70-6a74d6ee1a2c`; o ID interno da Alpaca foi
`bc97f324-de76-411b-990f-68ba0cf9cba9`.

O comando retornou `status=OK`, submissão `pending_new` e cancelamento `canceled`.
O dashboard mostrou a ordem `canceled`, tipo `limit`, TIF `day`, quantidade `0.3`,
preço limite `354`, sem extended hours e quantidade preenchida `0.00` (preço médio `-`).
Criada/submetida em `2026-11-30T20:16:10.415285766Z`.

Preflight de quote: feed `IEX`; bid `356.18`; ask `356.23`; timestamp
`2026-11-30T20:16:10.164836+00:00`; idade `0.163910` s (limite configurado: 5 s).
O limite de compra estava abaixo do ask. IEX é um feed parcial e a quote é um snapshot:
não representa NBBO, não garante execução nem impede movimento de preço entre a consulta
e o envio.

### Transições persistidas no ledger

| Timestamp UTC | Evento | Estado |
|---|---|---|
| 2026-11-30T20:16:09.240549Z | `M2B_ORDER_CREATED` | `CREATED` |
| 2026-11-30T20:16:10.320685Z | `M2B_ORDER_QUOTE_VALIDATED` | `QUOTE_VALIDATED` |
| 2026-11-30T20:16:10.325668Z | `M2B_ORDER_SUBMITTING` | `SUBMITTING` |
| 2026-11-30T20:16:10.477174Z | `M2B_ORDER_PENDING_NEW` | `PENDING_NEW` |
| 2026-11-30T20:16:10.643754Z | `M2B_ORDER_CANCEL_REQUESTED` | `CANCEL_REQUESTED` |
| 2026-11-30T20:16:10.955445Z | `M2B_ORDER_CANCELED` | `CANCELED` |

O ID interno mostrado no dashboard difere do `client_order_id`; ambos foram reconciliados
como a mesma ordem. O evento final do ledger registra o estado `CANCELED`; o zero
preenchido foi confirmado no dashboard.

## Aceite × evidência

| ID | Critério | Evidência | Resultado |
|---|---|---|---|
| M2B-01 | Plano exibe símbolo, lado, quantidade, limite, notional, `client_order_id`, validade `day` e critérios de parada | Saída do CLI `PLAN_ONLY`: `time_in_force=day`; quote preflight exige quote recente, sessão regular aberta e limite abaixo do ask | PASS |
| M2B-02 | Mercado regular aberto e quote latest IEX válida/fresca | Execução retornou quote IEX de 0.163910 s, bid/ask válidos; chamada foi aceita | PASS |
| M2B-03 | Compra fracionária `limit/day` aceita, sem fallback `market` | API reportou `pending_new` para qty `0.3`, limit `354`, TIF `day` | PASS |
| M2B-04 | Cancelamento solicitado e terminal confirmado | CLI `cancellation.status=canceled`; dashboard e ledger `CANCELED` | PASS |
| M2B-05 | Nenhuma unidade preenchida | Dashboard: filled quantity `0.00`, average fill price `-` | PASS |
| M2B-06 | Intenção/transições persistidas e reconciliáveis | Seis eventos do ledger acima, ligados ao `client_order_id` | PASS |
| M2B-07 | Guardrails e comportamento offline cobertos | Host `uv run pytest -m m2b`: 85 passed; workspace `uv run pytest -m "safety or meta or m2b"`: 273 passed após atualizar estado e evidência | PASS |

## Comandos e verificações

No homeserver, o usuário confirmou `git pull --ff-only` para `634200f`, executou
`uv run pytest -m m2b` (85 passed), consultou `paper-order-test --help`, executou o plano
sem `--execute` (`PLAN_ONLY`) e depois a ordem aprovada (`OK`). A execução bem-sucedida
confirma que as credenciais estavam disponíveis ao processo; nenhum valor foi registrado
neste relatório.

No workspace, antes da atualização documental/de estado, `uv run pytest -m "safety or meta or m2b"`
passou com 273 testes e `uv run swingtrade verify-milestone` retornou status `OK` para o
estado pré-aceite. Depois da atualização:

- `uv run pytest -m "safety or meta or m2b"`: 273 passed.
- `uv run swingtrade verify-milestone`: status `OK`, `last_completed=M2b`.
- `uv run ruff check tests/test_status.py`: all checks passed.
- `git diff --check`: sem erros.
- Código base: commit `634200f89fd24cda567cf38e9ed47519c2a61f76`.
- `config.yaml` SHA-256: `a0fb1b2a3c7684ac6a2a14a19960c4422375ee191c18fcf8c1b2e8181bb21e99`.
- Credenciais: presentes durante a execução Paper; nunca incluídas em chat, Git, ledger ou
  relatório. Nenhum dataset histórico foi usado; a evidência de mercado é somente a quote
  IEX registrada acima.

Após o aceite, estado documental: M2b `PASS`, `last_completed: M2b`, `next: M2c`;
B-005 resolvido por D-044. Alterações do registro de aceite ainda não commitadas. Nenhum
teste em lote/backfill, campanha, timer, ordem da estratégia ou caminho live foi executado
ou habilitado. O sucesso desta ordem não é evidência de rentabilidade nem autorização para
capital real.

Arquivos alterados para registrar o aceite: `project_state.yaml`, `docs/decisions.md`,
`docs/IMPLEMENTATION_PLAN.md`, `docs/CHANGELOG.md`, `tests/test_status.py` e este relatório.
