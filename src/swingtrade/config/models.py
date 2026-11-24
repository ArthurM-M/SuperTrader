"""Schema Pydantic estrito da configuração V9.

Regras permanentes (nunca válidas): modo live, live_enabled=true, endpoint fora
do host paper fixo, allowlist com outro host, orçamento diferente de zero,
fallback pago, IEX como SIP, segredos no arquivo.

As flags `campaign_enabled` e `strategy_orders_enabled` são booleanos válidos no
schema; a recusa no M0 pertence ao perfil de segurança (`policy.py`), para que o
M7 possa ativá-las sob aprovação sem alterar o schema compartilhado.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from swingtrade.core.execution import PAPER_ENDPOINT, PAPER_HOST_ALLOWLIST
from swingtrade.data.periods import (
    DEV_END,
    DEV_START,
    LOCKBOX_END,
    LOCKBOX_START,
    OOS_END,
    OOS_START,
    WARMUP_START,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _require_flag(value: bool, *, name: str, expected: bool) -> bool:
    """Guardrail booleano declarado uma única vez.

    A mensagem continua sendo `<campo> deve ser true|false`, então o código de
    erro e o texto observados não mudam; apenas a regra deixa de ser repetida
    em cada classe de configuração.
    """
    if value is not expected:
        raise ValueError(f"{name} deve ser {'true' if expected else 'false'}")
    return value


class AppConfig(StrictModel):
    mode: Literal["backtest", "paper"]
    live_enabled: bool
    timezone: str
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    kill_file: str = Field(min_length=1)
    halt_file: str = Field(min_length=1)
    project_root: str
    single_instance_lock: str
    scheduler_timezone: str
    scheduler_idle: bool

    @field_validator("live_enabled")
    @classmethod
    def _live_must_be_false(cls, value: bool) -> bool:
        return _require_flag(value, name="live_enabled", expected=False)

    @field_validator("timezone", "scheduler_timezone")
    @classmethod
    def _new_york_timezone(cls, value: str) -> str:
        if value != "America/New_York":
            raise ValueError("timezone deve ser America/New_York")
        return value


class BrokerConfig(StrictModel):
    provider: Literal["alpaca"]
    paper_only: bool
    fixed_paper_endpoint: str
    trading_host_allowlist: list[str]
    credentials_env_prefix: str

    @field_validator("paper_only")
    @classmethod
    def _paper_only(cls, value: bool) -> bool:
        return _require_flag(value, name="paper_only", expected=True)

    @model_validator(mode="after")
    def _fixed_paper_endpoint(self) -> BrokerConfig:
        if self.fixed_paper_endpoint != PAPER_ENDPOINT:
            raise ValueError("fixed_paper_endpoint deve ser o endpoint paper fixo")
        if self.trading_host_allowlist != list(PAPER_HOST_ALLOWLIST):
            raise ValueError("trading_host_allowlist deve conter somente o host paper")
        return self


class BudgetConfig(StrictModel):
    external_data_spend_usd: float = Field(ge=0)
    cloud_spend_usd: float = Field(ge=0)
    cloud_provider: str
    paid_fallback_allowed: bool

    @model_validator(mode="after")
    def _zero_budget(self) -> BudgetConfig:
        if self.external_data_spend_usd != 0 or self.cloud_spend_usd != 0:
            raise ValueError("orçamento recorrente deve ser zero")
        if self.paid_fallback_allowed is not False:
            raise ValueError("paid_fallback_allowed deve ser false")
        return self


class ProvidersConfig(StrictModel):
    current_daily: str = Field(min_length=1)
    research_daily: str = Field(min_length=1)
    paper_daily_volume: str = Field(min_length=1)
    current_intraday: str = Field(min_length=1)
    historical_intraday: str = Field(min_length=1)
    constituents_pit: str = Field(min_length=1)
    gics_pit: str = Field(min_length=1)
    earnings_future: str = Field(min_length=1)
    earnings_historical_pit: str = Field(min_length=1)
    market_cap_pit: str = Field(min_length=1)
    vix: str = Field(min_length=1)


class QuotaGuardConfig(StrictModel):
    enabled: bool
    require_verified_provider_limits_for_bulk_jobs: bool
    preflight_before_backfill_or_campaign: bool
    monthly_symbol_limit_candidate: int = Field(gt=0)
    monthly_symbol_headroom_fraction: float = Field(gt=0, lt=1)
    requests_per_hour_limit_candidate: int = Field(gt=0)
    requests_per_day_limit_candidate: int = Field(gt=0)
    bandwidth_gb_per_month_limit_candidate: float = Field(gt=0)
    provider_limits_verified: bool
    persist_usage_ledger: bool
    incremental_cache: bool
    no_account_rotation: bool
    on_limit: str = Field(min_length=1)

    @field_validator("no_account_rotation")
    @classmethod
    def _no_rotation(cls, value: bool) -> bool:
        return _require_flag(value, name="no_account_rotation", expected=True)


class DataConfig(StrictModel):
    start_date: date
    warmup_start_date: date
    parquet_dir: str = Field(min_length=1)
    sqlite_db: str = Field(min_length=1)
    formal_research_requires_sip: bool
    paper_runtime_feed: str = Field(min_length=1)
    providers: ProvidersConfig
    max_quote_age_seconds: int = Field(gt=0)
    max_data_retry_attempts: int = Field(ge=0)
    data_ingest_deadline_seconds: int = Field(gt=0)
    respect_provider_quotas: bool
    never_use_paid_fallback: bool
    quota_guard: QuotaGuardConfig

    @model_validator(mode="after")
    def _normative_dates_and_flags(self) -> DataConfig:
        if self.start_date != DEV_START:
            raise ValueError("data.start_date deve ser 2016-01-01")
        if self.warmup_start_date != WARMUP_START:
            raise ValueError("warmup_start_date deve ser 2015-01-01")
        _require_flag(
            self.formal_research_requires_sip,
            name="formal_research_requires_sip",
            expected=True,
        )
        _require_flag(self.respect_provider_quotas, name="respect_provider_quotas", expected=True)
        _require_flag(self.never_use_paid_fallback, name="never_use_paid_fallback", expected=True)
        return self


SECTOR_ETFS: tuple[str, ...] = (
    "XLK",
    "XLF",
    "XLE",
    "XLV",
    "XLY",
    "XLP",
    "XLI",
    "XLB",
    "XLU",
    "XLRE",
    "XLC",
)


class UniverseConfig(StrictModel):
    benchmark: Literal["SPY"]
    sector_etfs: list[str]
    require_fractionable: bool
    min_constituent_bar_coverage: float = Field(ge=0, le=1)
    min_delisted_bar_coverage: float = Field(ge=0, le=1)

    @field_validator("sector_etfs")
    @classmethod
    def _sector_etfs(cls, value: list[str]) -> list[str]:
        if value != list(SECTOR_ETFS):
            raise ValueError("sector_etfs não corresponde à lista normativa")
        return value


class SignalConfig(StrictModel):
    window_short: int = Field(ge=2)
    window_long_mult: int = Field(ge=1)
    entry_s: float
    entry_s_floor: float
    exit_s: float
    stop_delta_s: float = Field(gt=0)
    stop_loss_pct: float = Field(gt=0, lt=1)
    cooldown_sessions: int = Field(ge=0)
    half_life_min: int = Field(ge=1)
    half_life_max: int
    adf_pvalue_max: float = Field(gt=0, lt=1)
    r2_min: float = Field(ge=0, le=1)
    beta_stability_sector_max: float = Field(gt=0)
    beta_stability_spy_max: float = Field(gt=0)
    shock_sigma_mult: float = Field(gt=0)
    time_stop_mult: float = Field(gt=0)
    time_stop_cap_sessions: int = Field(ge=1)

    @model_validator(mode="after")
    def _signal_order(self) -> SignalConfig:
        if not (self.entry_s_floor < self.entry_s < self.exit_s):
            raise ValueError("entrada deve satisfazer floor < entry_s < exit_s")
        if self.half_life_min >= self.half_life_max:
            raise ValueError("half_life_min deve ser menor que half_life_max")
        return self


class FiltersConfig(StrictModel):
    min_price: float = Field(gt=0)
    min_dollar_volume_20d: float = Field(ge=0)
    earnings_blackout_enabled: bool
    earnings_lookback_sessions: int = Field(ge=0)
    earnings_lookahead_mult: float = Field(gt=0)
    vix_threshold_half: float = Field(gt=0)
    vix_threshold_block: float = Field(gt=0)
    vix_multiplier_half: float = Field(ge=0, le=1)
    max_positions_total: int = Field(ge=1)
    max_positions_per_sector: int = Field(ge=1)

    @model_validator(mode="after")
    def _filter_order(self) -> FiltersConfig:
        if self.vix_threshold_half >= self.vix_threshold_block:
            raise ValueError("vix_threshold_half deve ser menor que vix_threshold_block")
        if self.max_positions_per_sector > self.max_positions_total:
            raise ValueError("max_positions_per_sector excede o total")
        return self


class MetaModelConfig(StrictModel):
    min_events_activation: int = Field(ge=1)
    min_effective_events_activation: int = Field(ge=1)
    retrain_frequency_months: int = Field(ge=1)
    objective: Literal["binary"]
    learning_rate: float = Field(gt=0, lt=1)
    max_depth: int = Field(ge=1)
    num_leaves: int = Field(ge=2)
    min_child_samples: int = Field(ge=1)
    n_estimators: int = Field(ge=1)
    early_stopping_rounds: int = Field(ge=1)
    subsample: float = Field(gt=0, le=1)
    subsample_freq: int = Field(ge=0)
    colsample_bytree: float = Field(gt=0, le=1)
    margin_threshold: float = Field(ge=0, le=1)
    seed: int = Field(ge=0)
    deterministic: bool
    num_threads: int = Field(ge=1)
    histogram_mode: Literal["col_wise", "row_wise"]

    @model_validator(mode="after")
    def _effective_events(self) -> MetaModelConfig:
        if self.min_effective_events_activation > self.min_events_activation:
            raise ValueError("min_effective_events_activation excede min_events_activation")
        return self


class RiskConfig(StrictModel):
    initial_cash_usd: float = Field(gt=0)
    quarterly_contribution_usd: float = Field(ge=0)
    use_settled_cash_only: bool
    vol_target_annual: float = Field(gt=0)
    ewma_lambda: float = Field(gt=0, lt=1)
    ewma_initial_returns: int = Field(ge=2)
    max_weight_per_asset: float = Field(gt=0, le=1)
    max_weight_per_sector: float = Field(gt=0, le=1)
    max_gross_exposure: float = Field(gt=0, le=1)
    min_entry_order_usd: float = Field(ge=0)
    daily_loss_limit_pct: float = Field(gt=0, lt=1)
    dd_threshold_half_pct: float = Field(gt=0, lt=1)
    dd_recover_half_pct: float = Field(gt=0, lt=1)
    dd_threshold_halt_pct: float = Field(gt=0, lt=1)
    m_dd_half: float
    halt_min_resume_sessions: int = Field(ge=0)
    halt_rebaseline_peak: bool

    @model_validator(mode="after")
    def _risk_order(self) -> RiskConfig:
        if not (self.dd_recover_half_pct < self.dd_threshold_half_pct < self.dd_threshold_halt_pct):
            raise ValueError("limiares de drawdown fora de ordem")
        if self.m_dd_half not in (0.0, 0.5, 1.0):
            raise ValueError("m_dd_half deve ser 0, 0.5 ou 1")
        if self.max_weight_per_asset > self.max_weight_per_sector:
            raise ValueError("peso por ativo excede o peso por setor")
        return self


class PaperConfig(StrictModel):
    campaign_label: str = Field(min_length=1)
    campaign_enabled: bool
    strategy_orders_enabled: bool
    require_validated_liquidity_data: bool
    allow_iex_volume_as_sip_proxy: bool
    allow_exploratory_composite_volume: bool
    record_decisions_without_orders: bool
    collect_api_metrics: bool
    collect_execution_events: bool
    record_empty_cycles: bool
    daily_report: bool
    no_catch_up_orders: bool

    @field_validator("require_validated_liquidity_data")
    @classmethod
    def _require_liquidity(cls, value: bool) -> bool:
        return _require_flag(value, name="require_validated_liquidity_data", expected=True)

    @field_validator("allow_iex_volume_as_sip_proxy")
    @classmethod
    def _iex_not_sip(cls, value: bool) -> bool:
        return _require_flag(value, name="allow_iex_volume_as_sip_proxy", expected=False)

    @field_validator("no_catch_up_orders")
    @classmethod
    def _no_catch_up(cls, value: bool) -> bool:
        return _require_flag(value, name="no_catch_up_orders", expected=True)


class BackupConfig(StrictModel):
    provider: str
    enabled: bool
    bucket_name: str
    max_storage_gb: float = Field(gt=0)
    retention_days: int = Field(ge=1)
    include_secrets: bool
    include_raw_market_data: bool
    require_successful_backup_for_campaign: bool
    require_restore_test_before_campaign: bool
    on_failure: str

    @field_validator("include_secrets")
    @classmethod
    def _no_secrets_in_backup(cls, value: bool) -> bool:
        return _require_flag(value, name="include_secrets", expected=False)


class ExecutionConfig(StrictModel):
    buy_ask_factor: float = Field(gt=0)
    sell_bid_factor: float = Field(gt=0)
    qty_decimal_places: int = Field(ge=0, le=10)
    signal_offset_min: int = Field(gt=0)
    pipeline_offset_min: int = Field(gt=0)
    order_offset_min: int = Field(gt=0)
    emergency_exit_offset_min: int = Field(gt=0)
    buy_cancel_after_close_min: int = Field(ge=0)
    max_spread_pct: float = Field(gt=0, lt=1)
    max_midpoint_deviation_from_signal_pct: float = Field(gt=0, lt=1)
    fractional_limit_integration_test_required: bool
    no_silent_market_fallback: bool

    @model_validator(mode="after")
    def _offset_order(self) -> ExecutionConfig:
        if not (
            self.signal_offset_min
            > self.pipeline_offset_min
            > self.order_offset_min
            > self.emergency_exit_offset_min
        ):
            raise ValueError("offsets de execução fora de ordem")
        if self.no_silent_market_fallback is not True:
            raise ValueError("no_silent_market_fallback deve ser true")
        return self


class RiskFreeConfig(StrictModel):
    series: str
    conversion: Literal["discount_to_bey"]
    bill_days: int = Field(gt=0)
    accrual: Literal["effective_annual_compounding_actual_365"]
    max_stale_sessions: int = Field(ge=0)
    availability_lag_sessions: int = Field(ge=0)


class BenchmarkConfig(StrictModel):
    risk_matched_spy_vol_lookback_sessions: int = Field(ge=1)
    risk_matched_spy_vol_target_annual: float = Field(gt=0)
    risk_free: RiskFreeConfig
    strategy_vol_benchmark_lookback_sessions: int = Field(ge=1)
    risk_matched_spy_cash_return_source: str
    risk_matched_spy_rebalancing_costs_included: bool


class PeriodsConfig(StrictModel):
    dev_start: date
    dev_end: date
    oos_start: date
    oos_end: date
    lockbox_start: date
    lockbox_end: date

    @model_validator(mode="after")
    def _normative_periods(self) -> PeriodsConfig:
        expected = (
            DEV_START,
            DEV_END,
            OOS_START,
            OOS_END,
            LOCKBOX_START,
            LOCKBOX_END,
        )
        actual = (
            self.dev_start,
            self.dev_end,
            self.oos_start,
            self.oos_end,
            self.lockbox_start,
            self.lockbox_end,
        )
        if actual != expected:
            raise ValueError("períodos não correspondem à SPEC/VALIDATION_SPEC")
        return self


class QuoteTradeConfig(StrictModel):
    participation_cap: float = Field(gt=0, le=1)


class BarProxyConfig(StrictModel):
    participation_cap: float = Field(gt=0, le=1)
    half_spread_bps: float = Field(ge=0)
    require_trade_through: bool
    cost_base_bps_per_side: float = Field(ge=0)
    cost_stress_bps_per_side: float = Field(ge=0)

    @model_validator(mode="after")
    def _bar_proxy_rules(self) -> BarProxyConfig:
        if self.require_trade_through is not True:
            raise ValueError("BAR_PROXY exige trade-through estrito")
        if self.cost_stress_bps_per_side < self.cost_base_bps_per_side:
            raise ValueError("custo de estresse menor que o custo-base")
        return self


class VariantOverride(StrictModel):
    entry_s: float | None = None
    exit_s: float | None = None
    stop_delta_s: float | None = None
    window_short: int | None = None


class SensitivityConfig(StrictModel):
    variants: dict[str, VariantOverride]

    @model_validator(mode="after")
    def _variants(self) -> SensitivityConfig:
        expected = {f"S{i}" for i in range(9)}
        if set(self.variants) != expected:
            raise ValueError("variantes de sensibilidade devem ser S0..S8")
        if self.variants["S0"].model_dump(exclude_none=True) != {}:
            raise ValueError("S0 deve ser a baseline sem overrides")
        for name in sorted(expected - {"S0"}):
            if self.variants[name].model_dump(exclude_none=True) == {}:
                raise ValueError(f"{name} deve conter ao menos um override")
        return self


class BacktestConfig(StrictModel):
    cost_base_bps_per_side: float = Field(ge=0)
    cost_stress_bps_per_side: float = Field(ge=0)
    train_months: int = Field(ge=1)
    test_months: int = Field(ge=1)
    periods: PeriodsConfig
    enforce_period_guard: bool
    embargo_sessions: int = Field(ge=0)
    bootstrap_block_len: int = Field(gt=0)
    bootstrap_block_lens: list[int] = Field(min_length=1)
    bootstrap_resamples: int = Field(gt=0)
    bootstrap_seed: int = Field(ge=0)
    dividend_withholding_pct: float = Field(ge=0, le=1)
    required_fidelity_for_gate1_pass: Literal["QUOTE_TRADE"]
    allow_bar_proxy_for_gate1_pass: bool
    allow_bar_proxy_for_pass_exploratory: bool
    quote_trade: QuoteTradeConfig
    bar_proxy: BarProxyConfig
    sensitivity: SensitivityConfig

    @model_validator(mode="after")
    def _backtest_rules(self) -> BacktestConfig:
        if self.cost_stress_bps_per_side < self.cost_base_bps_per_side:
            raise ValueError("custo de estresse menor que o custo-base")
        if self.enforce_period_guard is not True:
            raise ValueError("enforce_period_guard deve ser true")
        if self.allow_bar_proxy_for_gate1_pass is not False:
            raise ValueError("BAR_PROXY não pode aprovar PASS pleno")
        if self.bootstrap_block_len not in self.bootstrap_block_lens:
            raise ValueError("bloco primário deve estar na lista de blocos")
        if len(set(self.bootstrap_block_lens)) != len(self.bootstrap_block_lens):
            raise ValueError("blocos de bootstrap duplicados")
        return self


class OuPlaceboConfig(StrictModel):
    registered: bool
    official_gate_enabled: bool
    seed: int = Field(ge=0)
    repetitions_per_null_scenario: int = Field(gt=0)
    series_length_sessions: int = Field(gt=0)
    score_last_valid_decision_only: bool
    null_scenarios: list[Literal["gaussian_random_walk", "random_walk_student_t5"]]
    false_acceptance_definition: str = Field(min_length=1)
    confidence_method: Literal["clopper_pearson_one_sided_95"]
    max_false_acceptance_rate: float = Field(gt=0, lt=1)
    max_false_acceptances_per_scenario: int = Field(ge=0)
    positive_ou_half_lives_sessions: list[int]
    positive_control_min_power: float | None = Field(default=None, ge=0, le=1)
    require_positive_control_threshold_approval: bool
    report_full_path_session_rate_as_secondary: bool

    @model_validator(mode="after")
    def _protocol(self) -> OuPlaceboConfig:
        if self.repetitions_per_null_scenario != 1000:
            raise ValueError("protocolo exige 1000 trajetórias por cenário")
        if self.series_length_sessions != 252:
            raise ValueError("protocolo exige 252 sessões por trajetória")
        if self.max_false_acceptance_rate != 0.05:
            raise ValueError("taxa máxima de falso aceite deve ser 0.05")
        if self.max_false_acceptances_per_scenario != 38:
            raise ValueError("limite binomial deve ser 38/1000")
        if self.positive_ou_half_lives_sessions != [3, 7, 15]:
            raise ValueError("controles positivos devem ser 3, 7 e 15 sessões")
        if set(self.null_scenarios) != {"gaussian_random_walk", "random_walk_student_t5"}:
            raise ValueError("cenários nulos normativos ausentes")
        if self.score_last_valid_decision_only is not True:
            raise ValueError("apenas a última decisão válida deve ser pontuada")
        if self.require_positive_control_threshold_approval is not True:
            raise ValueError("aprovação do poder dos controles positivos é obrigatória")
        return self


class GapStressConfig(StrictModel):
    shocks_pct: list[float]
    scope: list[Literal["single_position", "sector_correlated", "all_positions"]]
    report_nav_impact_before_costs: bool
    report_nav_impact_after_costs: bool
    alert_single_position_nav_impact_pct: float = Field(gt=0, lt=1)
    diagnostic_only: bool

    @model_validator(mode="after")
    def _gap_shocks(self) -> GapStressConfig:
        if self.shocks_pct != [0.10, 0.20, 0.30]:
            raise ValueError("choques de gap devem ser 10%, 20% e 30%")
        if self.scope != ["single_position", "sector_correlated", "all_positions"]:
            raise ValueError("escopos de gap normativos ausentes")
        if self.diagnostic_only is not True:
            raise ValueError("stress de gap é diagnóstico")
        return self


class ValidationConfig(StrictModel):
    ou_placebo: OuPlaceboConfig
    gap_stress: GapStressConfig


class BootstrapStabilityConfig(StrictModel):
    primary_block: int = Field(gt=0)
    secondary_blocks: list[int] = Field(min_length=1)
    min_secondary_pass: int = Field(ge=0)

    @model_validator(mode="after")
    def _bootstrap_stability(self) -> BootstrapStabilityConfig:
        if self.min_secondary_pass > len(self.secondary_blocks):
            raise ValueError("min_secondary_pass excede os blocos disponíveis")
        return self


class SelectionPlaceboConfig(StrictModel):
    permutations: int = Field(gt=0)
    max_p: float = Field(gt=0, lt=1)
    required_for: Literal["PASS"]


class LockboxRuleConfig(StrictModel):
    pass_: Literal["sign_coherence"] = Field(alias="pass")
    pass_exploratory: Literal["not_accessed"]

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class ExploratoryPassConfig(StrictModel):
    allowed_data_quality: list[Literal["EXPLORATORY", "FORMAL"]]
    allowed_fidelity: list[Literal["BAR_PROXY", "QUOTE_TRADE"]]
    paper_campaign_requires_human_approval: bool

    @model_validator(mode="after")
    def _exploratory_rules(self) -> ExploratoryPassConfig:
        if not self.allowed_data_quality or not self.allowed_fidelity:
            raise ValueError("listas de qualidade/fidelidade não podem ser vazias")
        if self.paper_campaign_requires_human_approval is not True:
            raise ValueError("campanha paper exige aprovação humana")
        return self


class G1Config(StrictModel):
    min_trades: int = Field(ge=1)
    min_unique_entry_dates: int = Field(ge=1)
    min_complete_oos_half_year_blocks: int = Field(ge=1)
    min_sharpe: float
    max_drawdown: float = Field(gt=0, le=1)
    min_positive_blocks_frac: float = Field(ge=0, le=1)
    lower_bound_confidence_one_sided: float = Field(gt=0, lt=1)
    bootstrap_stability: BootstrapStabilityConfig
    require_risk_matched_spy_outperformance: bool
    min_sensitivity_pass_count: int = Field(ge=0)
    sensitivity_variants_total: int = Field(ge=1)
    min_dsr: float = Field(ge=0, le=1)
    dsr_trials_source: str = Field(min_length=1)
    stress_mean_contribution_positive: bool
    stress_total_oos_return_positive: bool
    selection_placebo: SelectionPlaceboConfig
    require_data_quality: Literal["FORMAL"]
    require_fidelity: Literal["QUOTE_TRADE"]
    lockbox: LockboxRuleConfig
    exploratory_pass: ExploratoryPassConfig

    @model_validator(mode="after")
    def _sensitivity(self) -> G1Config:
        if self.sensitivity_variants_total != 9:
            raise ValueError("gate exige 9 variantes de sensibilidade")
        if self.min_sensitivity_pass_count > self.sensitivity_variants_total:
            raise ValueError("passes de sensibilidade excedem o total")
        return self


class G2Config(StrictModel):
    min_months: int = Field(ge=0)
    min_trades: int = Field(ge=0)
    min_on_time_rate: float = Field(ge=0, le=1)
    max_unresolved_reconciliation_errors: int = Field(ge=0)
    promotes_to_real_capital: bool

    @field_validator("promotes_to_real_capital")
    @classmethod
    def _never_real_capital(cls, value: bool) -> bool:
        if value is not False:
            raise ValueError("G2 nunca promove a capital real")
        return value


class G3Config(StrictModel):
    active: bool

    @field_validator("active")
    @classmethod
    def _g3_inactive(cls, value: bool) -> bool:
        if value is not False:
            raise ValueError("G3 deve permanecer inativo")
        return value


class GatesConfig(StrictModel):
    g1: G1Config
    g2: G2Config
    g3: G3Config


class Config(StrictModel):
    app: AppConfig
    broker: BrokerConfig
    budget: BudgetConfig
    data: DataConfig
    universe: UniverseConfig
    signal: SignalConfig
    filters: FiltersConfig
    meta_model: MetaModelConfig
    risk: RiskConfig
    paper: PaperConfig
    backup: BackupConfig
    execution: ExecutionConfig
    benchmark: BenchmarkConfig
    backtest: BacktestConfig
    validation: ValidationConfig
    gates: GatesConfig
