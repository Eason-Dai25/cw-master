# Which lunch forecast should the canteen choose?

This is a fictional class exercise. All figures and marking rules below were created for this example.

The manager needs a service that predicts how many lunches to prepare. Compare two services using **all three days**. The first month has a £60 budget, including a one-off setup fee. Each later month has a £50 budget. A service must meet both limits. Among affordable services prefer lower mean absolute error (MAE).

| Day | Lunches served | A forecast | B forecast |
| --- | ---: | ---: | ---: |
| Mon | 100 | 99 | 98 |
| Tue | 120 | 121 | 121 |
| Wed | 110 | 109 | 110 |

| Plan | Monthly fee | One-off setup |
| --- | ---: | ---: |
| A | £48 | £15 |
| B | £49 | £10 |

In an English memo, compare the forecasts, explain which service to buy, and identify a limitation of the evidence. Report MAE in lunches per day to one decimal place. Divide the sum of absolute errors by the number of days, including exact forecasts.

Submit exactly three files. Include the memo in `memo.txt`, a spreadsheet with formulas in `analysis.xlsx`, and a Python program in `forecast.py`. The program accepts one nonempty list of daily absolute errors as command-line arguments and prints their arithmetic mean. Inputs are nonnegative integers.

## Practice rubric · 10 points

Each row has two independent one-point checks. Award a point only when evidence is present in the submitted files.

| Area | First point | Second point |
| --- | --- | --- |
| Accuracy | Correct A MAE in the memo | Correct B MAE in the memo |
| Cost | Both first-month totals correct in the memo | Both recurring fees correct in the memo |
| Decision | Choose a feasible plan and justify it with both limits | Explain a concrete limitation of these observations |
| Python | Correct on both strictly positive test lists | Correct on both lists containing zero |
| Workbook | Show daily errors and both MAEs with formulas | Compute both first-month totals with formulas |

The four test lists are `[1,1,1]`, `[2,1,0]`, `[0,0,0]` and `[1,3,5]`. Check file completeness separately. Do not deduct twice for an absent workbook.
