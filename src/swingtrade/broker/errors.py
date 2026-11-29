"""Erro controlado do adaptador paper.

Nenhuma mensagem carrega chave, cabeçalho de autenticação ou identificador.
"""

from __future__ import annotations


class BrokerError(Exception):
    """Falha do adaptador paper com código estável do catálogo de erros."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")
