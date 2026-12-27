SELECT count(*) AS utc_rows FROM raw WHERE ends_with(created_at,'Z');
