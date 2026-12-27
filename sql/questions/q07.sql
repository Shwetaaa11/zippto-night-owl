WITH costs_by_city AS (SELECT city,sum(expense) AS spend FROM calendar GROUP BY city)
SELECT city,(sum(variable_cm)-max(spend))/count(*) AS cm_per_night_order
FROM orders JOIN costs_by_city USING(city)
WHERE post AND night GROUP BY city ORDER BY 2 LIMIT 1;
