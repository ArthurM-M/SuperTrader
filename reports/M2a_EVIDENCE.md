# M2a — evidências do Alpaca Paper read-only

Aceite: **PASS** (2026-11-29, D-043). Escopo: validar conta/credenciais/host/API e leitura
read-only de conta, relógio/mercado, posições, ordens abertas e feed configurado. Nenhuma
ordem enviada. A chamada real é manual no host; a suíte offline cobre guardrails,
credenciais e sanitização.

## Saída real do host (`swingtrade paper-account`, sanitizada)

```json
{"account": {"account_blocked": false, "buying_power": "400000", "cash": "100000", "currency": "USD", "multiplier": "4", "pattern_day_trader": null, "portfolio_value": "100000", "shorting_enabled": true, "status": "ACTIVE", "trade_suspended_by_user": false, "trading_blocked": false}, "broker": {"endpoint": "https://paper-api.alpaca.markets", "host": "paper-api.alpaca.markets", "paper": true, "provider": "alpaca"}, "checked_at": "2026-11-29T06:02:42.282666+00:00", "clock": {"is_open": false, "next_close": "2026-11-30T16:00:00-05:00", "next_open": "2026-11-30T09:30:00-05:00", "timestamp": "2026-11-29T01:02:41.892530-05:00"}, "clock_age_seconds": 0.390136, "credentials": {"ALPACA_PAPER_KEY_ID": "present", "ALPACA_PAPER_SECRET_KEY": "present"}, "feed": {"feed": "IEX", "is_sip": false, "note": "IEX != SIP (D-015)"}, "milestone": "M2a", "open_orders": {"count": 0, "items": [], "limit": 50}, "order_mutation": false, "positions": {"count": 0, "items": []}, "read_only": true, "read_only_methods": ["get_account", "get_clock", "get_all_positions", "get_orders"], "status": "OK"}
```

## Aceite × evidência

| Critério | Evidência | Resultado |
|---|---|---|
| Chaves ausentes falham antes da rede | teste `test_cli_paper_account_without_credentials_fails_before_network` (sob bloqueio de rede) | PASS |
| Conta é Paper | `broker.paper=true`, `endpoint/host` paper, `account.status=ACTIVE` | PASS |
| Host não-paper impossível | endpoint fixo + `paper=True` + `_require_paper_base_url` | PASS |
| Credenciais só presente/ausente | `credentials.* = present` (sem valores) | PASS |
| Sem dados sensíveis | saída sem `id`/`account_number`; teste garante ausência de sentinela | PASS |
| Relógio/frescor registrados | `clock.*`, `clock_age_seconds≈0,39` | PASS |
| Feed rotulado | `feed=IEX`, `is_sip=false`, `IEX != SIP (D-015)` | PASS |
| Nenhuma ordem | `order_mutation=false`; `open_orders.count=0`; só métodos de leitura | PASS |
| Resultado read-only exportado | JSON determinístico e sanitizado | PASS |

## Hashes e verificação

- Commit do cliente: `24c254a`.
- `config.yaml` SHA-256: `a0fb1b2a3c7684ac6a2a14a19960c4422375ee191c18fcf8c1b2e8181bb21e99` (capital de referência alterado por D-042).
- Suíte offline: 367 passed; `ruff`, `ruff format --check`, `mypy` limpos.
- Credenciais: `ALPACA_PAPER_KEY_ID=present`; `ALPACA_PAPER_SECRET_KEY=present` (nenhum valor exposto).

## Observações e limitações

- A conta Paper é margem 4x e `shorting_enabled=true` (padrão Alpaca); a estratégia não deve
  usar margem — `max_gross_exposure=1.00` e `use_settled_cash_only=true` permanecem válidos.
- O smoke test read-only é manual (não automatizado); os testes unitários continuam offline.
- `B-012` (saldo) resolvido por D-042. `M2b` permanece bloqueado por `B-005`.
- Cotas/licenças/limites de IEX (`B-004`) seguem para o M2c; `B-013`/`B-014` também.
- Nenhuma ordem, campanha, timer ou caminho `live` foi habilitado.
