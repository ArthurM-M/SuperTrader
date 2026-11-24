"""Carregamento YAML estrito e compartilhado.

Dois consumidores: o carregador de `config.yaml` e o estado consultável do
projeto (`project_state.yaml`). Ambos precisam falhar fechado em chave
duplicada, arquivo ausente, YAML inválido e raiz que não seja um mapa.

Este módulo não lê ambiente, não abre rede e não valida schema: apenas
converte texto em `dict` de forma determinística.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode
from yaml.resolver import BaseResolver

from swingtrade.config.errors import ConfigFileError, DuplicateKeyError


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader que recusa chaves duplicadas em qualquer mapa."""


def _construct_mapping(
    loader: UniqueKeyLoader,
    node: MappingNode,
    deep: bool = False,
) -> dict[str, Any]:
    loader.flatten_mapping(node)
    mapping: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "chaves devem ser strings",
                key_node.start_mark,
            )
        if key in mapping:
            raise DuplicateKeyError(
                f"chave duplicada no YAML: {key}",
                path=f"line {key_node.start_mark.line + 1}",
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def load_unique_mapping_text(text: str, *, source: str) -> dict[str, Any]:
    """Interpreta YAML estrito e exige raiz mapeada."""
    try:
        loaded = yaml.load(text, Loader=UniqueKeyLoader)
    except DuplicateKeyError:
        raise
    except yaml.YAMLError as exc:
        raise ConfigFileError("YAML inválido", path=source) from exc

    if not isinstance(loaded, dict):
        raise ConfigFileError("raiz do YAML deve ser um mapa", path=source)
    return loaded


def load_unique_mapping(path: str | Path) -> dict[str, Any]:
    """Lê o arquivo e devolve o mapa validado estruturalmente."""
    resolved = Path(path)
    if not resolved.is_file():
        raise ConfigFileError("arquivo não encontrado", path=str(resolved))
    try:
        text = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigFileError("não foi possível ler o arquivo", path=str(resolved)) from exc
    return load_unique_mapping_text(text, source=str(resolved))
