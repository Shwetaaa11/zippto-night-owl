# Verified answers | Zippto v1.1

Step 0. Run [cleaning](../sql/cleaning.sql) then [economics](../sql/economics.sql) in one DuckDB session from the project root. The orders table contains cleaned deliveries.

## 1. How many **delivered orders** are there after cleaning (all 16 weeks)?

**316,981** (orders) · 03 Aug - 22 Nov 2026 IST

Unique non-test DELIVERED IDs. Base for both periods.

Python 316,981 · PASS

```sql
SELECT count(*) AS delivered FROM orders;
```

## 2. What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.

**Bengaluru 32,123,771.74 / Mumbai 29,164,027.49 / Gurugram 17,017,372.66 / Hyderabad 16,815,852.52** (INR) · 28 Sep - 22 Nov 2026 IST

Sum of gross less linked refunds, descending. Bengaluru leads by net value.

Python Bengaluru 32,123,771.74 / Mumbai 29,164,027.49 / Gurugram 17,017,372.66 / Hyderabad 16,815,852.52 · PASS

```sql
SELECT city,sum(gmv-refunded) AS net_gmv FROM orders
WHERE post GROUP BY city ORDER BY net_gmv DESC;
```

## 3. What **share of orders** since launch are night orders (%)?

**16.890%** (%) · 28 Sep - 22 Nov 2026 IST

100 × night orders / deliveries. Share of delivered volume, not of customers.

Python 16.890% · PASS

```sql
SELECT 100.0*avg(night::INT) AS night_pct FROM orders WHERE post;
```

## 4. What is the **average order value** (GMV) of night orders and of day orders since launch?

**Night 475.08 / Day 575.30** (INR/order) · 28 Sep - 22 Nov 2026 IST

Gross GMV / deliveries. Gross baskets before discounts.

Python Night 475.08 / Day 575.30 · PASS

```sql
SELECT night,avg(gmv) AS aov FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
```

## 5. What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?

**Night 80.312% / Day 66.584%** (%) · 28 Sep - 22 Nov 2026 IST

100 × on time (including equality) / timed deliveries. Promise length may differ by order.

Python Night 80.312% / Day 66.584% · PASS

```sql
SELECT night,100.0*avg(on_time::INT) AS on_time_pct FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
```

## 6. What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

**Night -21.52 / Day 97.17** (INR/order) · 28 Sep - 22 Nov 2026 IST

(Goods margin + fees - rider - pack - calendar expense) / deliveries. Night / day with 22% refund reversal -24.36 / 94.88. Full reversal -34.44 / 86.76.

Python Night -21.52 / Day 97.17 · PASS

```sql
SELECT night,(sum(variable_cm)-CASE WHEN night THEN
 (SELECT sum(expense) FROM calendar) ELSE 0 END)/count(*) AS cm_per_order
FROM orders WHERE post GROUP BY night ORDER BY night DESC;
```

## 7. Which **city** has the most negative contribution margin per night order?

**Hyderabad -52.14** (INR/order) · 28 Sep - 22 Nov 2026 IST

Lowest city night CM / night deliveries. Hyderabad has the lowest unit result.

Python Hyderabad -52.14 · PASS

```sql
WITH costs_by_city AS (SELECT city,sum(expense) AS spend FROM calendar GROUP BY city)
SELECT city,(sum(variable_cm)-max(spend))/count(*) AS cm_per_night_order
FROM orders JOIN costs_by_city USING(city)
WHERE post AND night GROUP BY city ORDER BY 2 LIMIT 1;
```

## 8. What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?

**85.716%** (%) · 28 Sep - 22 Nov 2026 IST

100 × repeat night buyers / night buyers. Conditional on ever buying at night.

Python 85.716% · PASS

```sql
WITH buyers AS (SELECT customer_id,count(*) AS n FROM orders
 WHERE post AND night GROUP BY customer_id)
SELECT 100.0*avg((n>=2)::INT) AS repeat_pct FROM buyers;
```

## 9. What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?

**Night 2.719% / Day 1.810%** (%) · 28 Sep - 22 Nov 2026 IST

100 × linked refund value / gross GMV. Value loss, not refund incidence.

Python Night 2.719% / Day 1.810% · PASS

```sql
SELECT night,100.0*sum(refunded)/sum(gmv) AS refund_pct FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
```

## 10. How many **duplicate order rows** did you remove?

**3,702** (rows) · Raw file

All extra event IDs before exclusions. All excess rows including tests, cancellations and refunds. Delivered non-test only would remove 3,461.

Python 3,702 · PASS

```sql
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;
```

## 11. How many **raw rows** have timestamps stamped in UTC?

**102,224** (rows) · Raw file

All Z stamps before deduplication. Raw ingestion count including repeats.

Python 102,224 · PASS

```sql
SELECT count(*) AS utc_rows FROM raw WHERE ends_with(created_at,'Z');
```

## 12. Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?

**Free 0.746706 / Control 0.650129 / Lift +14.855%** (orders/user and %) · 28 Sep - 22 Nov 2026 IST

Night deliveries / assigned customers, lift vs control. Assignment effect on frequency, including zeros.

Python Free 0.746706 / Control 0.650129 / Lift +14.855% · PASS

```sql
WITH counts AS (
 SELECT a.experiment_group AS arm, count(o.order_id)*1.0/count(DISTINCT a.customer_id) AS rate
 FROM assignments a LEFT JOIN orders o ON a.customer_id=o.customer_id AND o.post AND o.night
 GROUP BY 1)
SELECT f.rate AS free_delivery,c.rate AS control,100*(f.rate/c.rate-1) AS lift_pct
FROM counts f CROSS JOIN counts c WHERE f.arm='free_delivery' AND c.arm='control';
```
