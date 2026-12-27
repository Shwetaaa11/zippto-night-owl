SELECT night,avg(gmv) AS aov FROM orders
WHERE post GROUP BY night ORDER BY night DESC;
