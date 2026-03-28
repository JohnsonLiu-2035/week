# Backtest Strategy Notes (563300.XSHG) 2026.03.28

## 1) Strategy Goal

Build a JoinQuant backtest strategy for `563300.XSHG` with a fixed weekday timing rule, then compare strategy performance vs buy-and-hold on the same ETF.

## 2) Backtest Setup

- Initial capital: `10000 CNY`
- Return mode: `compounding` (rolling reinvestment)
- Symbol: `563300.XSHG`
- Backtest period: `2025-03-06` to `2026-03-03`
- Data frequency: `minute level`
- Execution time: `14:50`

## 3) Trading Rules

- Every Tuesday at `14:50`: `sell all` (target position = 0)
- Every Thursday at `14:50`: use current available cash to `buy as much as possible` (near full position)
- Position style: all-in / all-out based on current account state

## 4) Holiday / Non-trading Day Logic

- If Tuesday or Thursday is a non-trading day (holiday / market closed), the action for that day is skipped.
- No delay, no make-up order.
- Strategy resumes on the next valid Tuesday or Thursday event.

## 5) Cost and Slippage

- Slippage: `0`
- Commission: fixed `0.15 CNY per order`

## 6) Benchmark / Control Group

- Benchmark is buy-and-hold on `563300.XSHG`.
- Compare strategy result against this benchmark over the same period.

## 7) Required Final Outputs

At backtest end, report:

- Strategy final return
- Benchmark final return
- Relative comparison (strategy - benchmark)
- Conclusion: whether excess return exists

## 8) Implementation Reminder (JoinQuant)

- Use minute scheduling and run at `14:50`.
- Add weekday check in the execution function.
- Keep explicit guard logic so non-trading days naturally skip execution.
- Use deterministic logging for Tuesday/Thursday actions and final summary output.
