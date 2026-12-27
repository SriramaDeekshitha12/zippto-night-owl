-- Zippto Night Owl (DuckDB). Run from the folder holding the CSVs.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true, types={'created_at':'VARCHAR'});

-- One row per (order_id, status). Duplicates agree on every business field once
-- city and timezone are normalised, so which copy survives does not matter.
CREATE OR REPLACE TABLE dedup AS
SELECT *,
  CASE WHEN lower(trim(city)) IN ('mumbai','bombay') THEN 'Mumbai'
       WHEN lower(trim(city)) IN ('bengaluru','bangalore','blr') THEN 'Bengaluru'
       WHEN lower(trim(city)) IN ('gurugram','gurgaon') THEN 'Gurugram'
       WHEN lower(trim(city)) IN ('hyderabad','hyd') THEN 'Hyderabad' END AS city_clean,
  replace(replace(created_at,'T',' '),'Z','')::TIMESTAMP
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ist
FROM raw
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;

CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;

-- Delivered, non-test orders. Refunds take the ORIGINAL order's time and city.
CREATE OR REPLACE TABLE o AS
SELECT d.*, coalesce(r.refund,0) AS refund,
       ist >= TIMESTAMP '2026-09-28' AS since_launch,
       CASE WHEN hour(ist) < 4 THEN 'night' ELSE 'day' END AS band
FROM dedup d LEFT JOIN refunds r USING (order_id)
WHERE d.status='DELIVERED' AND NOT d.is_test;

-- Q1
SELECT count(*) AS delivered_orders FROM o;
-- Q2
SELECT city_clean, round(sum(gmv-refund),2) AS net_gmv FROM o WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3
SELECT round(100.0*count(*) FILTER (band='night')/count(*),3) AS night_share_pct, count(*) FILTER (band='night') AS night, count(*) AS total FROM o WHERE since_launch;
-- Q4, Q5, Q9
SELECT band, count(*) AS orders, round(avg(gmv),2) AS aov,
       round(100*avg((delivered_minutes<=promised_minutes)::INT),3) AS on_time_pct,
       round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct
FROM o WHERE since_launch GROUP BY 1 ORDER BY 1;

-- Q6, Q7: night store cost = every night-enabled store x every night since launch
CREATE OR REPLACE TABLE nights AS
SELECT unnest(generate_series(TIMESTAMP '2026-09-28', (SELECT date_trunc('day',max(ist)) FROM o), INTERVAL 1 DAY)) AS night;
CREATE OR REPLACE TABLE store_cost AS
SELECT s.city, count(*)*2300.0 AS cost FROM read_csv('stores.csv') s CROSS JOIN nights
WHERE s.night_enabled GROUP BY 1;
CREATE OR REPLACE TABLE m AS
SELECT o.city_clean AS city, band, refund,
       0.22*(gmv-discount) + delivery_fee - c.rider_cost_per_order - 7.0 AS cm
FROM o JOIN read_csv('cost_rider_by_hour.csv') c ON c.hour = hour(o.ist) WHERE since_launch;

-- Q6 (second column: sensitivity with the full refund deducted)
SELECT band,
  round((sum(cm) - CASE WHEN band='night' THEN (SELECT sum(cost) FROM store_cost) ELSE 0 END)/count(*),3) AS cm_per_order,
  round((sum(cm-refund) - CASE WHEN band='night' THEN (SELECT sum(cost) FROM store_cost) ELSE 0 END)/count(*),3) AS cm_after_refunds
FROM m GROUP BY band ORDER BY band;
-- Q7
SELECT city, count(*) AS night_orders, round((sum(cm)-any_value(s.cost))/count(*),3) AS night_cm_per_order
FROM m JOIN store_cost s USING (city) WHERE band='night' GROUP BY city ORDER BY 3;

-- Q8
WITH c AS (SELECT customer_id, count(*) AS n FROM o WHERE since_launch AND band='night' GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),3) AS repeat_pct FROM c;
-- Q10
SELECT status, count(*) AS duplicates_removed FROM (
  SELECT status, row_number() OVER (PARTITION BY order_id, status) AS rn FROM raw) WHERE rn>1 GROUP BY ROLLUP(status) ORDER BY status NULLS LAST;
-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';

-- Q12: every assigned user is in the denominator, including those with no night order
CREATE OR REPLACE TABLE u AS
SELECT e.customer_id, e.experiment_group AS grp, count(o.order_id) AS n
FROM read_csv('experiment_assignment.csv') e
LEFT JOIN o ON o.customer_id=e.customer_id AND o.since_launch AND o.band='night'
GROUP BY 1,2;
SELECT grp, count(*) AS users, sum(n) AS night_orders, avg(n) AS per_user, var_samp(n) AS var FROM u GROUP BY 1 ORDER BY 1;
