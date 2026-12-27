# Zippto Night Owl: answers to the 12 questions

Tables `raw`, `o`, `m`, `store_cost` and `u` are built in `queries.sql` (DuckDB).

| # | Question | Answer | Query |
|---|---|---|---|
| 1 | Delivered orders, 16 weeks | **316,981** | `SELECT count(*) FROM o` |
| 2 | Net GMV by city since launch | 1. Bengaluru ₹32,123,771.74<br>2. Mumbai ₹29,164,027.49<br>3. Gurugram ₹17,017,372.66<br>4. Hyderabad ₹16,815,852.52 | `SELECT city_clean, sum(gmv-refund) FROM o WHERE since_launch GROUP BY 1 ORDER BY 2 DESC` |
| 3 | Night share of orders | **16.89%** (29,343 of 173,726) | `SELECT 100.0*count(*) FILTER (band='night')/count(*) FROM o WHERE since_launch` |
| 4 | AOV (GMV) | Night **₹475.08**, day **₹575.30** | `SELECT band, avg(gmv) FROM o WHERE since_launch GROUP BY 1` |
| 5 | On-time % | Night **80.31%**, day **66.58%** | `SELECT band, 100*avg((delivered_minutes<=promised_minutes)::INT) FROM o WHERE since_launch GROUP BY 1` |
| 6 | Contribution margin per order | Night **−₹21.52**, day **₹97.17** | `SELECT band, (sum(cm) - CASE WHEN band='night' THEN (SELECT sum(cost) FROM store_cost) ELSE 0 END)/count(*) FROM m GROUP BY 1` |
| 7 | Worst city per night order | **Hyderabad, −₹52.14** (Gurugram −₹50.66, Mumbai −₹9.41, Bengaluru −₹1.77) | `SELECT city, (sum(cm)-any_value(s.cost))/count(*) FROM m JOIN store_cost s USING (city) WHERE band='night' GROUP BY 1 ORDER BY 2` |
| 8 | Night repeat rate | **85.72%** (7,687 of 8,968) | `SELECT 100.0*count(*) FILTER (n>=2)/count(*) FROM (SELECT customer_id, count(*) n FROM o WHERE since_launch AND band='night' GROUP BY 1)` |
| 9 | Refund rate | Night **2.72%**, day **1.81%** | `SELECT band, 100*sum(refund)/sum(gmv) FROM o WHERE since_launch GROUP BY 1` |
| 10 | Duplicate rows removed | **3,702** (3,477 delivered, 123 refund, 102 cancelled) | `SELECT count(*) - count(DISTINCT (order_id, status)) FROM raw` |
| 11 | Raw rows in UTC | **102,224** | `SELECT count(*) FROM raw WHERE created_at LIKE '%Z'` |
| 12 | Night orders per assigned user | Free delivery **0.7467**, control **0.6501**, lift **+14.85%** (difference 0.097, 95% CI 0.067 to 0.126) | `SELECT avg(n) FILTER (grp='free_delivery') free, avg(n) FILTER (grp='control') control, 100*(avg(n) FILTER (grp='free_delivery')/avg(n) FILTER (grp='control')-1) lift_pct FROM u` |

## Choices behind the numbers
- A duplicate is a repeated (`order_id`, `status`). Copies agree on all business fields after city and time cleaning.
- `legacy_pos` rows (ending in `Z`) are UTC and get +5:30. `app` rows are IST.
- Refunds are assigned to the original order's time. They are stamped 6 hours later, which would move night refunds into the day.
- Q6 and Q7 follow the cost sheet's net revenue formula, which does not deduct refunds. Deducting the full refund gives night −₹34.44 and day ₹86.76.
- All 896 store-nights (16 stores × 56 nights) had at least one order, so there were no empty ones to add.
