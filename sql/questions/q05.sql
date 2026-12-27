SELECT night,100.0*avg(on_time::INT) AS on_time_pct FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
