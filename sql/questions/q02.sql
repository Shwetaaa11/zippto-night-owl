SELECT city,sum(gmv-refunded) AS net_gmv FROM orders
WHERE post GROUP BY city ORDER BY net_gmv DESC;
