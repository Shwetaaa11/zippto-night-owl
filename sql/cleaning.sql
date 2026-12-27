-- Run from project root. Use wall-clock IST for every subsequent calendar operation.
SET TimeZone='Asia/Kolkata';
CREATE TABLE raw AS SELECT row_number() over () AS line_no, *
FROM read_csv('data/raw/orders.csv',header=true,types={
 'created_at':'VARCHAR','gmv':'DECIMAL(14,2)',
 'discount':'DECIMAL(14,2)','delivery_fee':'DECIMAL(14,2)'});
CREATE TABLE stores AS FROM read_csv_auto('data/raw/stores.csv');
CREATE TABLE customers AS FROM read_csv_auto('data/raw/customers.csv');
CREATE TABLE riders AS FROM read_csv_auto('data/raw/riders.csv');
CREATE TABLE assignments AS FROM read_csv_auto('data/raw/experiment_assignment.csv');
CREATE TABLE rates AS FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');
CREATE TABLE costs AS FROM read_json_auto('data/raw/cost_sheet.json');

CREATE MACRO local_time(t) AS CASE
 WHEN regexp_full_match(t,'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z')
 THEN timezone('Asia/Kolkata',try_cast(t AS TIMESTAMPTZ))
 WHEN regexp_full_match(t,'[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}')
 THEN try_cast(t AS TIMESTAMP) END;
CREATE MACRO night_at(t) AS hour(t)<4;
CREATE MACRO launched(t) AS t>=TIMESTAMP '2026-09-28 00:00:00';
CREATE TABLE normalized AS
SELECT o.* EXCLUDE(city,created_at,source_system), s.city, local_time(o.created_at) AS ist
FROM raw o LEFT JOIN stores s USING(store_id);
CREATE TABLE events AS
SELECT * EXCLUDE(line_no) FROM normalized
QUALIFY row_number() OVER(PARTITION BY order_id ORDER BY line_no)=1;
CREATE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refunded, count(*) AS n_refunds
FROM events WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;
CREATE TABLE delivered AS
SELECT e.*, coalesce(r.refunded,0) AS refunded, a.experiment_group AS arm,
       ist::date AS dt, hour(ist) AS hr, night_at(ist) AS night, launched(ist) AS post,
       1+floor(date_diff('day',DATE '2026-09-28',ist::date)/7)::INT AS wk,
       delivered_minutes<=promised_minutes AS on_time
FROM events e LEFT JOIN refunds r USING(order_id) LEFT JOIN assignments a USING(customer_id)
WHERE status='DELIVERED' AND NOT is_test;
