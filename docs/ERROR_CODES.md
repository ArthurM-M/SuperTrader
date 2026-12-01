# ERROR_CODES — catálogo compacto de erros

Fonte de verdade legível por máquina: [`src/swingtrade/error_catalog.py`](../src/swingtrade/error_catalog.py)
(`swingtrade error-codes`). Este arquivo é o resumo humano; não repete a lista de
~140 códigos, apenas a semântica por família e as regras.

```bash
swingtrade error-codes                      # JSON por família
swingtrade error-codes --code LOOKAHEAD_VIOLATION   # um código
```

## Campos por família

`significado`, `módulo`, `ação recomendada`, `kind`
(`technical` = falha técnica, `human_block` = exige decisão humana,
`guardrail` = estado esperado/bloqueio permanente), `rerun_after_fix`,
`requires_decision_change`.

## Famílias

| Família | Significado | Ação | rerun | decisão |
|---|---|---|---|---|
| `config` | `config.yaml` inválido/inseguro | corrigir arquivo e revalidar | sim | não |
| `security` | guardrail paper ou lock violado | não contornar; corrigir controles | não | não |
| `broker` | adaptador Alpaca Paper falhou, cotação IEX inválida/antiga ou ordem controlada ambígua | conferir credenciais/endpoint/cotação/estado; não contornar | sim | credenciais/ordem: humano |
| `provider` | cota, limite ou uso de provedor externo bloqueou a operação | confirmar evidência oficial; nunca girar contas ou contornar cota | sim | fornecedor/limite bloqueado: humano; uso/limite inválido ou excedido: técnico |
| `periods` | janela/lockbox recusou acesso | respeitar `run_type`/freeze | não | lockbox: sim |
| `pit` | PIT, identidade ou ação corporativa inconsistente | corrigir dado/versão; nunca dado futuro | não | look-ahead: sim |
| `calendar` | artefato NYSE ausente/adulterado | regenerar/verificar artefato | sim | vintage: humano |
| `scheduler` | claim/tentativa/desfecho recusado | inspecionar `schedule_transitions` | não | não |
| `storage` | SQLite/Parquet/manifesto/CSV recusou | verificar hashes; nunca sobrescrever | não | corrupção: investigar |
| `cli` | pré-condição local ausente | corrigir caminho e repetir | sim | não |
| `state` | `project_state.yaml` incompleto/ambíguo | corrigir o estado declarado | sim | não |
| `catalog` | código desconhecido | cadastrar ou reutilizar código | sim | não |

## Regras

1. **Um código por situação.** Não criar variante para o mesmo problema; reutilize
   o código existente (`test_error_catalog::test_catalog_codes_are_unique_across_families`).
2. **Código desconhecido é erro de catálogo** (`ERROR_CODE_UNKNOWN`), nunca
   suposição do agente.
3. **Cobertura é testada**: `test_error_catalog::test_every_raised_code_is_catalogued`
   varre `src/swingtrade` e falha se um `raise` usar código fora do catálogo.
4. **Exceção pontual** ao padrão da família fica em `_OVERRIDES`, com motivo.
5. Nenhuma mensagem de erro ecoa valor secreto (`config/secrets.py`, `core/redaction.py`).
