# results

This folder holds the tables (csv) and figures (png) that the notebooks in `evaluation/` write. This index shows which
file feeds which table or figure in the thesis. To run the notebooks again, see `evaluation/README.md`. The table and
figure numbers refer to the final version of the thesis.

## SQ1: Isolation Forest against a volatility baseline (notebook 01)

| File | What it is | Thesis |
|---|---|---|
| `sq1_lead_times.csv` | Lead time in trading days of each method for each event, for SPY and the portfolio (columns: series, event, method, onset, first flag, lead) | Table 4 |
| `sq1_events_SPY.png` | SPY price around each event, with the days each method flagged | Figure 1 |
| `sq1_flag_and_false_positive_rates.csv` | Flagged days and false positive rate per method, with a 95% interval | Table 5 |
| `sq1_contamination_sensitivity.csv` | The same rates and the lead times with the forest's contamination set to 1%, 2% and 5% | contamination 1% and 5% results |
| `sq1_events_portfolio.png` | Figure 1 for the portfolio (SPY, TLT, GLD) instead of SPY | Appendix A |
| `sq1_onsets.csv` | The onset date of each event, for SPY and the portfolio | not used in the thesis (the onset is also a column in `sq1_lead_times.csv`) |

## SQ2: Backtest of the Value at Risk (notebook 02)

| File | What it is | Thesis |
|---|---|---|
| `sq2_tests_separate_windows.csv` | Exceedances on separate windows with the Kupiec, independence and conditional coverage p-values, for each portfolio, method and horizon (1, 10, 30, 60, 90 days) | Table 6 (30, 60 and 90 days), Table 8 (the 1-day rows) |
| `sq2_exceedance_rates.png` | Share of overlapping forecasts above the VaR, with a block bootstrap range | Figure 2 |
| `sq2_cvar_check.csv` | Average real loss on the exceedance days against the average forecast CVaR | Table 7 |
| `sq2_overlapping_windows.csv` | Exceedance rate on overlapping windows with its range, for each portfolio, method and horizon | Table B1 (Appendix B), and the numbers behind Figure 2 |
| `sq2_all_forecasts.csv` | Every single forecast: date, VaR, CVaR, real loss and whether it was exceeded | not used in the thesis |
| `sq2_over_time_SPY.png` | VaR forecasts and real losses over time, SPY | not used in the thesis |
| `sq2_over_time_SPY-TLT_60-40.png` | The same for the SPY/TLT 60/40 portfolio | not used in the thesis |
| `sq2_over_time_5_assets.png` | The same for the 5 asset portfolio | not used in the thesis |

## SQ3: FinBERT against human labels (notebook 03)

| File | What it is | Thesis |
|---|---|---|
| `sq3_accuracy_macro_f1.csv` | Accuracy and macro F1 with 95% intervals, and the majority class baseline. The published values (Araci, 2019) are in `SQ3_PUBLISHED` in `config.py`, not in this folder | Table 9 (our values) |
| `sq3_per_class.csv` | Precision, recall, F1 and number of headlines for each class | Table 10 |
| `sq3_confusion_matrix.csv` | Human label in rows, FinBERT class in columns | Table 11 |
| `sq3_errors_per_category.csv` | Rows, correct and accuracy with a 95% interval for each asset category (small categories combined) | Table 12 |
| `sq3_rater_agreement.csv` | Cohen's kappa and raw agreement of the two raters on the first 100 headlines | kappa |
| `sq3_robustness_first_100.csv` | FinBERT accuracy and macro F1 on the first 100 headlines, against each rater | robustness numbers |
| `sq3_errors_per_ticker.csv` | Accuracy for the 5 tickers with most headlines | not used in the thesis |
| `sq3_errors_positive_as_neutral.csv` | Per category group: human positive headlines and how many FinBERT called neutral | the numbers about positive headlines that FinBERT called neutral, in the text of Section 4.4 |
| `sq3_sample_per_category.csv` | Number of sampled headlines per category | not used in the thesis |

## SQ4: report quality

Results will be added after the study.

## Other

| File | What it is | Thesis |
|---|---|---|
| `.gitkeep` | Empty file that keeps this folder in git | not used in the thesis |
