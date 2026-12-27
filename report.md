# Zippto Night Owl: report
Live dashboard: [paste your Streamlit link] | Code: [paste your GitHub link]

## M1. Data quality
| Issue | Rows affected | Fix |
|---|---|---|
| Duplicate (order_id, status) rows, some copied across both source systems | 3,702 | Keep one; copies agree after city and time cleaning |
| City spellings (13 variants) | 102,359 raw rows | Map to 4 cities |
| UTC and IST mixed | 102,224 UTC raw rows | Add 5:30 to rows ending in Z |
| Test orders | 917 raw (900 after de-duplication) | Exclude |
| Refunds as negative rows | 10,005 after de-duplication | Link by order_id without -R; use original order's time |
| Cancelled orders | 8,661 (non-test, de-duplicated) | Exclude |

Row counts: 340,249 raw → 336,547 de-duplicated → less 900 test, 8,661 cancelled, 10,005 refund rows → 316,981 delivered orders.

## M2. Unit economics (since launch)
Margin per order = 22% x (GMV - discount) + delivery fee - rider cost - packaging ₹7 - night store cost (₹2,300 per store-night).

| Hour band | Orders | Bengaluru | Gurugram | Hyderabad | Mumbai | All |
|---|---|---|---|---|---|---|
| 00-04 | 29,343 | -1.77 | -50.65 | -52.14 | -9.41 | -21.52 |
| 06-22 | 129,727 | 97.91 | 98.46 | 97.78 | 97.91 | 97.98 |
| 22-24 | 14,656 | 88.85 | 90.26 | 91.37 | 90.41 | 90.02 |

No delivered orders fall in 04-06. Night orders are not margin-positive: ₹48.71 before store cost, store cost ₹70.23, result -₹21.52. Deducting refunds too gives -₹34.44.

Build-up per order:

| Step (₹ per order) | Night | Day |
|---|---|---|
| GMV | 475.08 | 575.30 |
| less discount | 10.84 | 11.73 |
| 22% margin on goods | 102.13 | 123.99 |
| plus delivery fee | 11.58 | 15.00 |
| less rider cost | 58.00 | 34.81 |
| less packaging | 7.00 | 7.00 |
| less night store cost | 70.23 | 0.00 |
| Contribution margin | -21.52 | 97.17 |

## M4. Experiment: free night delivery
Unit: assigned customer (21,098 free, 20,902 control), 8 weeks from 28 September.

Randomisation checks: sample ratio p = 0.34; pre-launch orders per user 3.408 vs 3.414 (p = 0.83); pre-launch GMV p = 0.53; city mix p = 0.49. No imbalance found.

| Metric | Free | Control | Difference (95% CI) | p |
|---|---|---|---|---|
| Night conversion (share of users) | 21.53% | 21.18% | +0.35 pts (-0.43 to 1.14) | 0.38 |
| Night orders per user | 0.747 | 0.650 | +0.097 (0.067 to 0.126), +14.85% | <0.001 |
| Night AOV ₹ | 475.54 | 474.54 | +0.99 (-4.21 to 6.19) | 0.71 |
| Day orders per user | 3.454 | 3.421 | +0.033 (-0.026 to 0.091) | 0.28 |
| Night margin per order, before store cost ₹ | 37.26 | 61.99 | -24.73 (-25.87 to -23.59) | <0.001 |
| Night margin per order, after store cost ₹ | -32.91 | -8.31 | -24.60 (-26.17 to -23.03) | <0.001 |
| Night margin per user, before store cost ₹ | 27.82 | 40.30 | -12.48 (-14.16 to -10.80) | <0.001 |
| Total margin per user, all orders ₹ | 311.97 | 326.13 | -14.16 (-20.39 to -7.93) | <0.001 |

Novelty effect, weekly lift in night orders per user (weeks 9 to 16): 36.6%, 27.2%, 12.1%, 14.4%, 10.2%, 12.5%, 7.5%, 0.0%. The lift fades; the 8-week average overstates the lasting effect.

Could it be wrong? Both groups share stores and riders, so one group may affect the other. Only 8 weeks are observed, and the final week's interval (about ±7.5 points) does not rule out a small lasting lift. Several metrics were tested; the main ones remain significant under a strict correction.

## M5. Dashboard
Filters: city, hour band, week, experiment group. Drill-down: city, store, orders.

## Bonus
Do night users order more by day? No clear difference: 3.439 day orders per night user vs 3.437 for others since launch; before launch 3.45 vs 3.40. This comparison is descriptive; the experiment's day-order result above is the causal test.

Forecast: about 3,570 night orders a week for the next 4 weeks (weekday average of the last 4 weeks; backtest MAPE 5.7%). It ignores holidays and any fee or store change.

## M7. AI judgment
Where AI helped: Claude (an AI assistant) wrote the cleaning SQL, margin model, experiment tests, dashboard and drafts.

How it was checked: the delivered and night order counts matched between a pandas profile and the SQL; duplicate copies were tested for conflicting values; UTC handling was confirmed from paired copies that differ by exactly 5:30; refunds were confirmed to link to delivered, non-test orders.

One place it was wrong: its first duplicate check matched on customer, store, raw time and amount, and found only 2,155 of 3,702 duplicates. It missed copies stored once in UTC and once in IST. Matching on order_id and status fixed this.

## M3. The 12 questions and queries
