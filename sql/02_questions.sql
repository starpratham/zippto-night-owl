-- Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM orders;
-- Q2 Net GMV by city since launch
SELECT city, round(sum(gmv-refunded_gmv),2) AS net_gmv, rank() OVER (ORDER BY sum(gmv-refunded_gmv) DESC) AS rnk
FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;
-- Q3 Night share of orders since launch
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4 AOV night vs day
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5 On-time % night vs day
SELECT is_night, round(100.0*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6 Contribution margin per order night vs day
SELECT is_night, round(avg(contribution),2) AS cm_per_order FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q7 Night contribution margin per order by city (most negative first)
SELECT city, round(avg(contribution),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8 Night repeat rate
SELECT round(100.0*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1);
-- Q9 Refund rate night vs day
SELECT is_night, round(100.0*sum(refunded_gmv)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10 Duplicate rows removed
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12 Night orders per assigned user by experiment group
WITH g AS (
  SELECT e.experiment_group, count(DISTINCT e.customer_id) users, count(o.order_id) night_orders
  FROM experiment e LEFT JOIN orders o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1)
SELECT *, round(night_orders*1.0/users,4) AS per_user,
  round(100*((night_orders*1.0/users) / max(CASE WHEN experiment_group='control' THEN night_orders*1.0/users END) OVER () - 1),2) AS lift_pct
FROM g ORDER BY 1;
