# AGENTS.md — contrato normativo V9

## Fontes de verdade

`config.yaml` contém os valores numéricos; `SPEC.md` governa hipótese, dados, matemática, risco e execução; `VALIDATION_SPEC.md` é a fonte para métricas/inferência/gates; `IMPLEMENTATION_PLAN.md` define milestones/aceites. `docs/decisions.md` registra decisões e bloqueios; `docs/DATA_SOURCE_AUDIT.md` registra evidências de fontes; `ORACLE_FREE_RUNBOOK.md` descreve hospedagem. Se houver conflito normativo, pare, mostre os trechos e peça decisão em vez de escolher silenciosamente.

## Objetivo

Sistema de paper trading agendado com pesquisa quantitativa e persistência de evidências operacionais. Paper pode ser autorizado antes de G1 `PASS` para observar a operação, mas nunca prova rentabilidade nem autoriza capital real.

## Fluxo

- Um milestone por tarefa. Inspecione código/Git/dependências, planeje e liste testes; espere aprovação. Teste primeiro, implemente somente escopo autorizado, revise diff, reporte `PASS/FAIL/BLOCKED` e pare.
- Não declare comando/teste como executado sem executá-lo. Sem dado, licença, credencial ou acesso comprovado: `BLOCKED`/`INCONCLUSIVE`.
- SQLite é canônico para estado, campanhas, eventos e experimentos. Parquet guarda séries/snapshots; CSV é exportação.

## Ordem de integração

- M2a: Alpaca Paper read-only, após aprovação do plano e inserção de credenciais pelo proprietário diretamente no host.
- M2b: uma ordem Paper controlada/cancelamento, com autorização independente.
- M2c: fontes de dados gratuitas auditadas; ledger/preflight de quotas deve bloquear backfill sem limites verificados e preservar margem de 10%; não confundir com os testes da conta.
- M3/M4: matemática, backtest e avaliação; M5/M6/M7: integração operacional, recuperação e campanha conforme `IMPLEMENTATION_PLAN.md`.

## Segurança obrigatória

- Somente `backtest` e `paper`. `live` é rejeitado; não existe adaptador/caminho de ordem real. Cliente Alpaca paper usa `paper=True` e host fixo.
- Campanha e ordens paper começam desabilitadas; integração read-only, teste de ordem e campanha contínua exigem aprovações humanas distintas. Unit tests nunca usam rede/credenciais.
- Hospedagem somente Oracle Cloud recursos explicitamente Always Free; orçamento recorrente de cloud/dados/runtime USD 0. Sem upgrade, trial, fallback pago ou serviço faturável. Se não houver capacidade gratuita, pare.
- Chaves Alpaca paper e tokens de provedores de dados aprovados (por exemplo, Tiingo/Finnhub após M2c) devem ser configurados diretamente no servidor, fora do repositório, com permissão restrita; nunca entram em chat/Cline, prompts, config, logs, exportações ou Git. Chave do provedor do Cline é separada e pode custar.
- Sem runtime de IA na V9. Não instalar cliente nem realizar chamadas IA.
- Não prometer recuperação Oracle em prazo fixo; medir RPO/RTO em drills reais. Campanha depende de backup/restore e reconciliação aprovados.
- O placebo OU oficial fica bloqueado até D-021 ser aprovado pelo proprietário; 1.000 séries/cenário, limite superior exato unilateral ≤5%, e controles positivos com critério de poder pré-registrado.
- `risk.max_weight_per_asset=0.25` permanece congelado; gap stress informa perda potencial, não é um stop nem um limite garantido.
- Não contornar `HALT`, `KILL`, reconciliação, estados de ordem desconhecidos, limites de risco ou política de caixa. Timeout não equivale a rejeição.

## Regras quantitativas e científicas

- Não alterar fórmula, threshold, fill, custo, universo, benchmark ou gate para melhorar resultados. Toda hipótese/trial deve ser registrada antes de ler OOS/lockbox.
- Nunca usar dado futuro; testar invariância ao truncamento. Não chamar IEX de SIP. Não classificar `FORMAL` sem evidência de cobertura, PIT e licença.
- Régua congelada passa equivalência. ADF equivale ao `statsmodels.adfuller` pinado em T=50/60/70; caso contrário, aceite bloqueado.
- `BAR_PROXY` é exploratório: eventos pós-submissão, trade-through estrito, participação limitada, fills parciais e cancelamento do restante. Nunca aprova `PASS` pleno.
- Lockbox no `config.yaml` (2025-07-01..2026-10-23) exige freeze e auditoria de contaminação; se consultado antes do freeze, marque contaminado.
- Preservar os cinco status G1: `PASS`, `PASS_EXPLORATORY`, `NOT_PROVEN`, `FAIL`, `INCONCLUSIVE`. UI apenas exibe resultados do motor.
- Scheduler respeita `America/New_York`, DST/early closes, é idempotente e não executa ordens perdidas retroativamente. Registrar também ciclos sem sinal/ordem.

## Relatório de milestone

Arquivos alterados; comandos/saídas reais; aceites; fonte/cobertura/lacunas; Git status/commit; hashes código/config/dados; credenciais apenas como presente/ausente; decisões; limitações e itens não executados. Pare e aguarde autorização.

- Oracle Always Free não garante disponibilidade contínua: instâncias ociosas podem ser reclamadas. Não gere carga artificial; exija backup externo gratuito, teste de restauração e reconciliação após recovery antes de reativar campanha.
