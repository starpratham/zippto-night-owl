-- Cleaning pipeline (DuckDB). Input: table raw (orders.csv read as text).
CREATE OR REPLACE TABLE typed AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  -- legacy_pos stamps UTC (trailing Z); app stamps IST
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  status, CAST(gmv AS DOUBLE) gmv, CAST(discount AS DOUBLE) discount,
  CAST(delivery_fee AS DOUBLE) delivery_fee, NULLIF(promo_code,'') promo_code,
  CAST(promised_minutes AS INT) promised_minutes,
  TRY_CAST(NULLIF(delivered_minutes,'') AS DOUBLE) delivered_minutes,
  lower(is_test)='true' AS is_test
FROM raw;

-- Duplicates: identical on every field once city and time zone are normalised
CREATE OR REPLACE TABLE dedup AS SELECT DISTINCT * FROM typed;
CREATE OR REPLACE TABLE clean_rows AS
  SELECT * FROM dedup WHERE NOT is_test AND customer_id <> 'C_TEST_QA';

-- Refunds are separate negative rows "<order_id>-R": attach each to its order
CREATE OR REPLACE TABLE refunds AS
  SELECT regexp_replace(order_id,'-R$','') AS order_id, -SUM(gmv) AS refunded_gmv
  FROM clean_rows WHERE status='REFUNDED' GROUP BY 1;

-- One row per delivered order
CREATE OR REPLACE TABLE orders AS
WITH d AS (
  SELECT c.*, COALESCE(r.refunded_gmv,0) refunded_gmv,
         hour(ts_ist) AS hr, hour(ts_ist) < 4 AS is_night,
         ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
         CAST(ts_ist AS DATE) AS order_date,
         date_diff('day', DATE '2026-08-03', CAST(ts_ist AS DATE))//7 + 1 AS week,
         delivered_minutes <= promised_minutes AS on_time
  FROM clean_rows c LEFT JOIN refunds r USING(order_id)
  WHERE status='DELIVERED'),
sn AS (  -- cost of every night-enabled store-night since launch
  SELECT (SELECT count(*) FROM stores WHERE lower(night_enabled)='true')
       * (SELECT date_diff('day', DATE '2026-09-28', max(order_date))+1 FROM d)
       * (SELECT night_store_cost_per_store_per_night_inr FROM costs) AS total_store_cost),
per AS (SELECT store_id, order_date, count(*) n FROM d WHERE is_night AND since_launch GROUP BY 1,2),
idle AS (  -- cost of store-nights with no orders, spread over all night orders
  SELECT (total_store_cost - (SELECT count(*) FROM per)*(SELECT night_store_cost_per_store_per_night_inr FROM costs))
       / (SELECT sum(n) FROM per) AS idle_per_order FROM sn)
SELECT d.*, e.experiment_group,
  k.gross_margin_on_goods*(d.gmv-d.discount) + d.delivery_fee AS net_revenue,
  CAST(rc.rider_cost_per_order AS DOUBLE) AS rider_cost,
  k.packaging_cost_per_order AS packaging_cost,
  CASE WHEN per.n IS NULL THEN 0 ELSE k.night_store_cost_per_store_per_night_inr/per.n + idle.idle_per_order END AS store_cost
FROM d CROSS JOIN costs k CROSS JOIN idle
JOIN rider_cost rc ON CAST(rc.hour AS INT)=d.hr
LEFT JOIN per ON d.is_night AND d.since_launch AND per.store_id=d.store_id AND per.order_date=d.order_date
LEFT JOIN experiment e USING(customer_id);
ALTER TABLE orders ADD COLUMN contribution DOUBLE;
UPDATE orders SET contribution = net_revenue - rider_cost - packaging_cost - store_cost;
