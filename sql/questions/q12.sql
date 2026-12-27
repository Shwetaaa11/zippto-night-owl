WITH counts AS (
 SELECT a.experiment_group AS arm, count(o.order_id)*1.0/count(DISTINCT a.customer_id) AS rate
 FROM assignments a LEFT JOIN orders o ON a.customer_id=o.customer_id AND o.post AND o.night
 GROUP BY 1)
SELECT f.rate AS free_delivery,c.rate AS control,100*(f.rate/c.rate-1) AS lift_pct
FROM counts f CROSS JOIN counts c WHERE f.arm='free_delivery' AND c.arm='control';
