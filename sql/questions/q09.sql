SELECT night,100.0*sum(refunded)/sum(gmv) AS refund_pct FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
