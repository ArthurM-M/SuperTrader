"""Adaptador Alpaca Paper estritamente read-only (M2a).

O `__init__` não importa o SDK: módulos de diagnóstico como
`swingtrade.status` importam apenas `swingtrade.broker.credentials` e não
devem arrastar dependência de rede. O cliente concreto vive em
`swingtrade.broker.client`.
"""
