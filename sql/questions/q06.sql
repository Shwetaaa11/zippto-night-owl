SELECT night,(sum(variable_cm)-CASE WHEN night THEN
 (SELECT sum(expense) FROM calendar) ELSE 0 END)/count(*) AS cm_per_order
FROM orders WHERE post GROUP BY night ORDER BY night DESC;
