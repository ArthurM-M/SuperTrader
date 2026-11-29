# M1-B — evidências da qualificação do host (Debian Trixie)

Aceite: **PASS** (2026-11-29, D-041). Escopo: qualificação do computador doméstico
Debian Trixie **sem** serviços, timers ou credenciais. Evidência manual; testes
automatizados não comprovam hardware/conectividade (`test_gap_reason`).

## Itens (runbook §8.1)

| ID | Item | Resultado | Evidência |
|---|---|---|---|
| M1B-01 | Sistema | PASS | Debian GNU/Linux 13 (trixie), kernel 6.12.118+deb13-amd64 |
| M1B-02 | Recursos/disco | PASS | 4 vCPU; ~7,5 GiB RAM; 396 G livres em ext4 |
| M1B-03 | Python | PASS | 3.12.16 isolado via `uv`; Python do sistema (3.13.5) intocado |
| M1B-04 | Persistência | PASS | reboot real: marcador/config/DB/venv preservados |
| M1B-05 | Relógio/rede | PASS | NTP sincronizado; HTTPS paper-api (401 sem credencial) e pypi (200) |
| M1B-06 | Conta de serviço | PASS | usuário local sem privilégio de execução (não-root) |
| M1B-07 | Acesso | PASS* | 22/9090 não acessíveis de fora (IPv4+IPv6); sem port forward; DMZ off; firewall IPv6 bloqueia; UPnP ligado (risco residual) |
| M1B-08 | Serviços/timers | PASS | nenhum unit/timer `swingtrade` |
| M1B-09 | Segredos | PASS | sem variáveis de credencial e sem diretório de segredos do projeto |
| M1B-10 | Backup externo | PASS | destino = computador separado do host, já disponível, sem custo recorrente; smoke test cópia/hash sem dados sensíveis |
| M1B-11 | Custo | PASS | host próprio; sem serviço pago/cloud |

## Persistência (reboot)

`uptime -s` posterior ao marcador gravado antes do reboot; marcador preservado;
`config.yaml` com mesmo SHA-256; SQLite `integrity_check=ok` e `user_version=2`;
`.venv` com Python 3.12.16; testes offline passando após o reboot.

## Comandos e testes no host

`init-db` (schema v2), `doctor`, `calendar-check`, `status`, `next-milestone`,
`verify-milestone` → OK; `pytest -m "safety or meta or config"` → 242 passed;
suíte completa → 346 passed.

## Hashes e versões

- Python: 3.12.16 (`uv`); `polars` 1.44.2; `pydantic` 2.14.1; `pytest` 8.4.2.
- `config.yaml` SHA-256: `5430f460b4701044a3b7dbd5b24cc2f4859143e6f093e8fdb23e16cc83d2a4d1` (inalterado).
- Calendário (schedule) SHA-256: `0c92b4d938cd74a689105100aead4454f62f8f7e07107f01ed60750e45564d71`.
- SQLite: `PRAGMA user_version = 2`, `integrity_check=ok`.

## Credenciais

`ALPACA_PAPER_KEY_ID=absent`; `ALPACA_PAPER_SECRET_KEY=absent`; nenhum token de dados.

## Limitações / não executados

- Backup operacional, retenção/capacidade, restore isolado real e RPO/RTO observados: **M6**.
- UPnP ligado no roteador e firewall local (`ufw`) inativo: hardening em **M6**.
- Backup na mesma residência/LAN de outro host não protege contra incêndio/roubo/queda simultânea.
- Não conecta à API autenticada, não envia ordens, não habilita timers/serviços, não insere credenciais.
