WITH buyers AS (SELECT customer_id,count(*) AS n FROM orders
 WHERE post AND night GROUP BY customer_id)
SELECT 100.0*avg((n>=2)::INT) AS repeat_pct FROM buyers;
