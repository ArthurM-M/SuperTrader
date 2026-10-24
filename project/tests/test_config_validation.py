from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from swingtrade.config import load_config, validate_schema
from swingtrade.config.errors import (
    ConfigFileError,
    ConfigValidationError,
    DuplicateKeyError,
)


def _remove_app(m: dict[str, Any]) -> None:
    del m["app"]


def _extra_top(m: dict[str, Any]) -> None:
    m["extra"] = {}


def _extra_nested(m: dict[str, Any]) -> None:
    m["app"]["extra"] = 1


def _wrong_type(m: dict[str, Any]) -> None:
    m["signal"]["window_short"] = "sixty"


def _out_of_range(m: dict[str, Any]) -> None:
    m["risk"]["max_weight_per_asset"] = 2.0


def _missing_nested(m: dict[str, Any]) -> None:
    del m["risk"]["min_entry_order_usd"]


def _live_mode(m: dict[str, Any]) -> None:
    m["app"]["mode"] = "live"


def _live_enabled(m: dict[str, Any]) -> None:
    m["app"]["live_enabled"] = True


def _non_paper_endpoint(m: dict[str, Any]) -> None:
    m["broker"]["fixed_paper_endpoint"] = "https://api.alpaca.markets"


def _allowlist_extra(m: dict[str, Any]) -> None:
    m["broker"]["trading_host_allowlist"] = ["paper-api.alpaca.markets", "api.alpaca.markets"]


def _paper_only_false(m: dict[str, Any]) -> None:
    m["broker"]["paper_only"] = False


def _bad_timezone(m: dict[str, Any]) -> None:
    m["app"]["timezone"] = "UTC"


def _budget_nonzero(m: dict[str, Any]) -> None:
    m["budget"]["external_data_spend_usd"] = 1.0


def _no_catch_up_false(m: dict[str, Any]) -> None:
    m["paper"]["no_catch_up_orders"] = False


def _iex_as_sip(m: dict[str, Any]) -> None:
    m["paper"]["allow_iex_volume_as_sip_proxy"] = True


def _periods_changed(m: dict[str, Any]) -> None:
    m["backtest"]["periods"]["lockbox_end"] = "2026-10-24"


def _half_life_order(m: dict[str, Any]) -> None:
    m["signal"]["half_life_min"] = 20


def _offset_order(m: dict[str, Any]) -> None:
    m["execution"]["order_offset_min"] = 50


def _sector_changed(m: dict[str, Any]) -> None:
    m["universe"]["sector_etfs"] = ["XLK"]


def _missing_variant(m: dict[str, Any]) -> None:
    del m["backtest"]["sensitivity"]["variants"]["S8"]


def _s0_nonempty(m: dict[str, Any]) -> None:
    m["backtest"]["sensitivity"]["variants"]["S0"] = {"entry_s": -1.0}


def _g3_active(m: dict[str, Any]) -> None:
    m["gates"]["g3"]["active"] = True


def _g2_promotes(m: dict[str, Any]) -> None:
    m["gates"]["g2"]["promotes_to_real_capital"] = True


def _bar_proxy_pass(m: dict[str, Any]) -> None:
    m["backtest"]["allow_bar_proxy_for_gate1_pass"] = True


def _start_date_changed(m: dict[str, Any]) -> None:
    m["data"]["start_date"] = "2015-01-01"


def _vix_order(m: dict[str, Any]) -> None:
    m["filters"]["vix_threshold_half"] = 41.0
    m["filters"]["vix_threshold_block"] = 40.0


def _risk_dd_order(m: dict[str, Any]) -> None:
    m["risk"]["dd_threshold_half_pct"] = 0.30
    m["risk"]["dd_threshold_halt_pct"] = 0.20


INVALID_MUTATIONS: list[tuple[str, Callable[[dict[str, Any]], None]]] = [
    ("missing_top", _remove_app),
    ("extra_top", _extra_top),
    ("extra_nested", _extra_nested),
    ("wrong_type", _wrong_type),
    ("out_of_range", _out_of_range),
    ("missing_nested", _missing_nested),
    ("live_mode", _live_mode),
    ("live_enabled", _live_enabled),
    ("non_paper_endpoint", _non_paper_endpoint),
    ("allowlist_extra", _allowlist_extra),
    ("paper_only_false", _paper_only_false),
    ("bad_timezone", _bad_timezone),
    ("budget_nonzero", _budget_nonzero),
    ("no_catch_up_false", _no_catch_up_false),
    ("iex_as_sip", _iex_as_sip),
    ("periods_changed", _periods_changed),
    ("half_life_order", _half_life_order),
    ("offset_order", _offset_order),
    ("sector_changed", _sector_changed),
    ("missing_variant", _missing_variant),
    ("s0_nonempty", _s0_nonempty),
    ("g3_active", _g3_active),
    ("g2_promotes", _g2_promotes),
    ("bar_proxy_pass", _bar_proxy_pass),
    ("start_date_changed", _start_date_changed),
    ("vix_order", _vix_order),
    ("risk_dd_order", _risk_dd_order),
]


def test_current_config_is_valid(config_path: Path) -> None:
    loaded = load_config(config_path)
    assert loaded.config.app.mode == "paper"


@pytest.mark.parametrize(
    ("name", "mutate"), INVALID_MUTATIONS, ids=[item[0] for item in INVALID_MUTATIONS]
)
def test_invalid_configurations_fail(
    name: str,
    mutate: Callable[[dict[str, Any]], None],
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    mutate(valid_mapping)
    path = write_config(valid_mapping, f"{name}.yaml")
    with pytest.raises(ConfigValidationError) as exc_info:
        validate_schema(path)
    assert exc_info.value.code == "CONFIG_INVALID"


def test_duplicate_yaml_key_fails(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.yaml"
    path.write_text("app: {}\napp: {}\n", encoding="utf-8")
    with pytest.raises(DuplicateKeyError) as exc_info:
        validate_schema(path)
    assert exc_info.value.code == "CONFIG_DUPLICATE_KEY"


def test_invalid_yaml_fails(tmp_path: Path) -> None:
    path = tmp_path / "broken.yaml"
    path.write_text("app: [\n", encoding="utf-8")
    with pytest.raises(ConfigFileError) as exc_info:
        validate_schema(path)
    assert exc_info.value.code == "CONFIG_FILE_ERROR"


def test_root_must_be_mapping(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ConfigFileError):
        validate_schema(path)


def test_missing_file_fails(tmp_path: Path) -> None:
    with pytest.raises(ConfigFileError):
        validate_schema(tmp_path / "missing.yaml")
