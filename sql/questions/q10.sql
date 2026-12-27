SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;
