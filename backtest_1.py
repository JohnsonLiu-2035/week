from datetime import date

from jqdata import *


def initialize(context):
    # Core parameters
    g.security = "563300.XSHG"
    g.start_date = date(2025, 3, 6)
    g.end_date = date(2026, 3, 3)
    g.expected_starting_cash = 10000.0
    g.fixed_commission = 0.15
    g.result_logged = False

    # Buy-and-hold / strategy 14:50 anchors
    g.bh_start_price = None
    g.bh_end_price_1450 = None
    g.strategy_end_value_1450 = None

    # Calendar anchors for final reporting
    trade_days = get_trade_days(start_date=g.start_date, end_date=g.end_date)
    if len(trade_days) > 0:
        g.first_trade_day = trade_days[0].date() if hasattr(trade_days[0], "date") else trade_days[0]
        g.last_trade_day = trade_days[-1].date() if hasattr(trade_days[-1], "date") else trade_days[-1]
    else:
        g.first_trade_day = None
        g.last_trade_day = None

    # Backtest settings
    set_benchmark(g.security)
    set_option("use_real_price", True)
    set_slippage(FixedSlippage(0))
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0,
            open_commission=0,
            close_commission=0,
            close_today_commission=0,
            min_commission=g.fixed_commission,
        ),
        type="fund",
    )

    log.set_level("order", "error")
    run_daily(execute_strategy, time="14:50", reference_security=g.security)
    run_daily(report_result_if_finished, time="after_close", reference_security=g.security)

    if abs(context.portfolio.starting_cash - g.expected_starting_cash) > 1e-6:
        log.info(
            "[INFO] Starting cash is %.2f, expected %.2f. Please set initial capital in UI if needed."
            % (context.portfolio.starting_cash, g.expected_starting_cash)
        )


def _is_trade_day(current_date):
    return len(get_trade_days(start_date=current_date, end_date=current_date)) > 0


def _get_last_minute_close(security):
    df = attribute_history(security, 1, "1m", ["close"], skip_paused=True)
    if df is None or df.empty:
        return None
    return float(df["close"].iloc[-1])


def _get_position_amount(context, security):
    position = context.portfolio.positions.get(security)
    if position is None:
        return 0
    return position.total_amount


def execute_strategy(context):
    current_date = context.current_dt.date()

    # Only execute inside configured period
    if current_date < g.start_date or current_date > g.end_date:
        return

    # Guard explicitly for non-trading days
    if not _is_trade_day(current_date):
        log.info("[SKIP] %s is not a trading day." % current_date)
        return

    current_data = get_current_data()
    if current_data[g.security].paused:
        log.info("[SKIP] %s %s is paused." % (current_date, g.security))
        return

    # In minute backtest at 14:50, use previous minute close as the common price anchor
    minute_price = _get_last_minute_close(g.security)
    if minute_price is None:
        log.info("[SKIP] %s minute price unavailable." % current_date)
        return

    # Buy-and-hold start anchor: first executable 14:50 minute price
    if g.bh_start_price is None:
        g.bh_start_price = minute_price
        log.info("[INFO] Benchmark start anchor price set to %.4f." % g.bh_start_price)

    weekday = current_date.weekday()  # Monday=0, Tuesday=1, Thursday=3
    position_amount = _get_position_amount(context, g.security)

    if weekday == 1:
        # Tuesday: sell all
        if position_amount > 0:
            order_target_value(g.security, 0)
            log.info("[SELL] %s 14:50 -> sold all position." % current_date)
        else:
            log.info("[SELL-SKIP] %s 14:50 -> no position to sell." % current_date)

    elif weekday == 3:
        # Thursday: if flat, buy with available cash only
        if position_amount == 0:
            available_cash = float(context.portfolio.available_cash)
            buy_value = max(available_cash - g.fixed_commission, 0)
            if buy_value > 0:
                order_value(g.security, buy_value)
                log.info("[BUY] %s 14:50 -> buy value %.2f." % (current_date, buy_value))
            else:
                log.info("[BUY-SKIP] %s 14:50 -> insufficient cash." % current_date)
        else:
            log.info("[BUY-SKIP] %s 14:50 -> already holding, skip buy." % current_date)

    # Capture final comparison anchors at exactly the same 14:50 point
    if current_date == g.last_trade_day:
        g.bh_end_price_1450 = minute_price
        g.strategy_end_value_1450 = float(context.portfolio.total_value)
        log.info(
            "[INFO] Final 14:50 anchors captured: strategy_value=%.2f, benchmark_price=%.4f"
            % (g.strategy_end_value_1450, g.bh_end_price_1450)
        )


def _calc_benchmark_return_1450():
    if g.bh_start_price is None or g.bh_start_price <= 0:
        return None
    if g.bh_end_price_1450 is None:
        return None
    return g.bh_end_price_1450 / g.bh_start_price - 1


def report_result_if_finished(context):
    if g.result_logged:
        return
    if g.last_trade_day is None:
        return

    current_date = context.current_dt.date()
    if current_date < g.last_trade_day:
        return

    # Use 14:50 captured strategy value instead of after_close total_value
    if g.strategy_end_value_1450 is None:
        log.info("Benchmark/strategy 14:50 anchor unavailable, cannot finalize summary.")
        g.result_logged = True
        return

    strategy_return = g.strategy_end_value_1450 / context.portfolio.starting_cash - 1
    benchmark_return = _calc_benchmark_return_1450()

    log.info("========== Backtest Summary (anchored at 14:50) ==========")
    log.info("Strategy final return: %.2f%%" % (strategy_return * 100))

    if benchmark_return is None:
        log.info("Benchmark final return: N/A (14:50 anchor unavailable)")
        log.info("Excess return: N/A")
    else:
        excess_return = strategy_return - benchmark_return
        log.info("Benchmark final return: %.2f%%" % (benchmark_return * 100))
        log.info("Excess return (strategy - benchmark): %.2f%%" % (excess_return * 100))
        if excess_return > 0:
            log.info("Conclusion: strategy has positive excess return.")
        elif excess_return < 0:
            log.info("Conclusion: strategy has negative excess return.")
        else:
            log.info("Conclusion: strategy equals benchmark return.")

    g.result_logged = True
