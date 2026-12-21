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

| File | What it is | Thesis |
|---|---|---|
| `04_sq4_survey.ipynb` | The notebook (in `evaluation/`) that reads `inputs/sq4_survey.csv` and writes all the files below | SQ4 survey results, Section 4.5 |
| `sq4_q1_experience_counts.csv` | Q1, how long the respondents have been investing: count and share per answer | SQ4 survey results, Section 4.5 |
| `sq4_q2_frequency_counts.csv` | Q2, how often the respondents look at or change their investments: count and share per answer | SQ4 survey results, Section 4.5 |
| `sq4_likert_summary.csv` | Q3 to Q10: n, mean, median, and the share who agreed (answer 5 to 7) with a 95% Wilson interval | SQ4 survey results, Section 4.5 |
| `sq4_paired_report_minus_results.csv` | Mean difference (report minus results screen) for Q4−Q3, Q6−Q5 and Q8−Q7, and how many rated the report higher, equal or lower | SQ4 survey results, Section 4.5 |
| `sq4_likert_stacked.png` | Stacked bars with the share of each answer (1 to 7) for Q3 to Q10 | SQ4 survey results, Section 4.5 |
| `sq4_likert_distribution.csv` | Number of answers in each of the 7 categories for Q3 to Q10, the numbers behind the stacked bars | SQ4 survey results, Section 4.5 |
| `sq4_by_experience_means.csv` | Mean answer to Q3 to Q10 for each Q1 group (how long investing), with group size | SQ4 survey results, Section 4.5 |
| `sq4_by_experience_agreed.csv` | Number who agreed (answer 5 or higher) as "k of n" for Q3 to Q10, for each Q1 group | SQ4 survey results, Section 4.5 |
| `sq4_by_experience_paired.csv` | Mean paired difference (report minus results screen) for each Q1 group | SQ4 survey results, Section 4.5 |
| `sq4_by_experience_scores.csv` | Mean results screen score (Q3, Q5, Q7), mean report score (Q4, Q6, Q8) and the gap, for each Q1 group | SQ4 survey results, Section 4.5 |
| `sq4_by_frequency_means.csv` | Mean answer to Q3 to Q10 for each Q2 group (how often looking), with group size | SQ4 survey results, Section 4.5 |
| `sq4_by_frequency_agreed.csv` | Number who agreed (answer 5 or higher) as "k of n" for Q3 to Q10, for each Q2 group | SQ4 survey results, Section 4.5 |
| `sq4_by_frequency_paired.csv` | Mean paired difference (report minus results screen) for each Q2 group | SQ4 survey results, Section 4.5 |
| `sq4_by_frequency_scores.csv` | Mean results screen score, mean report score and the gap, for each Q2 group | SQ4 survey results, Section 4.5 |
| `sq4_by_group_scores.png` | Two panels (Q1 and Q2 groups): results screen score and report score as bars, with group sizes | SQ4 survey results, Section 4.5 |
| `sq4_by_group_crosstab_q1_q2.csv` | Number of respondents in each combination of Q1 and Q2 | SQ4 survey results, Section 4.5 |

## Other

| File | What it is | Thesis |
|---|---|---|
| `.gitkeep` | Empty file that keeps this folder in git | not used in the thesis |
