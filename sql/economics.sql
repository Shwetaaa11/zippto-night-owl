-- Fixed expense belongs to the calendar, even in the absence of orders.
CREATE TABLE calendar AS
WITH volume AS (SELECT store_id,dt,count(*) AS n FROM delivered WHERE night AND post GROUP BY ALL)
SELECT s.store_id,s.city,t::date AS dt,coalesce(n,0) AS n,
       night_store_cost_per_store_per_night_inr AS expense
FROM stores s CROSS JOIN costs
CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) dates(t)
LEFT JOIN volume v ON s.store_id=v.store_id AND v.dt=t::date
WHERE s.night_enabled;
CREATE TABLE orders AS
SELECT d.*, gmv-refunded AS net_gmv, gross_margin_on_goods*(gmv-discount)+delivery_fee AS revenue,
       rider_cost_per_order AS rider, packaging_cost_per_order AS pack,
       revenue-rider-pack AS variable_cm,
       coalesce(c.expense/nullif(c.n,0),0) AS fixed,
       variable_cm-fixed AS cm,
       cm-gross_margin_on_goods*refunded AS refund_adjusted_cm
FROM delivered d LEFT JOIN rates b ON d.hr=b.hour CROSS JOIN costs
LEFT JOIN calendar c ON d.store_id=c.store_id AND d.dt=c.dt AND d.night;
-- Empty nights are shown separately. For filtered P&Ls split across 4 hours and 2 arms.
CREATE VIEW empty_costs AS
SELECT store_id,city,dt,1+floor(date_diff('day',DATE '2026-09-28',dt)/7)::INT AS wk,
       hr, true AS night,arm,expense/8 AS fixed
FROM calendar CROSS JOIN range(4) h(hr)
CROSS JOIN (VALUES ('free_delivery'),('control')) a(arm) WHERE n=0;
CREATE VIEW pnl AS
SELECT store_id,city,dt,wk,hr,night,arm,gmv,refunded,discount,delivery_fee,revenue,rider,pack,
       variable_cm,fixed,cm,on_time::INT AS timely,(on_time IS NOT NULL)::INT AS timed,1 AS n,0 AS idle
FROM orders WHERE post
UNION ALL
SELECT store_id,city,dt,wk,hr,night,arm,0,0,0,0,0,0,0,0,fixed,-fixed,0,0,0,fixed FROM empty_costs;
CREATE VIEW users AS
SELECT a.customer_id,a.experiment_group AS arm,c.city,c.signup_date,
       count(o.order_id) FILTER(WHERE NOT post) AS pre,
       count(o.order_id) FILTER(WHERE post AND NOT night) AS day_n,
       count(o.order_id) FILTER(WHERE post AND night) AS nights,
       coalesce(sum(gmv) FILTER(WHERE post AND night),0) AS basket,
       coalesce(sum(variable_cm) FILTER(WHERE post AND night),0) AS night_var,
       coalesce(sum(cm) FILTER(WHERE post AND night),0) AS night_cm,
       coalesce(sum(variable_cm) FILTER(WHERE post),0) AS total_var
FROM assignments a JOIN customers c USING(customer_id)
LEFT JOIN orders o USING(customer_id) GROUP BY ALL;
