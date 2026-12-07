-- Historical replay: one row per Monday and restaurant observed in either window.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_weekly_review_backtest
COMMENT 'Three-store review budget, ranked with four prior weeks and evaluated on the following seven days.'
AS
WITH dates AS (
  SELECT DISTINCT dt FROM gold.mv_daily_store_kpis
),
mondays AS (
  SELECT m.dt AS monday
  FROM dates m JOIN dates d ON d.dt BETWEEN date_add(m.dt, -28) AND date_add(m.dt, 6)
  WHERE dayofweek(m.dt) = 2
  GROUP BY m.dt HAVING count(*) = 35
),
history AS (
  SELECT m.monday, k.location_id, max(k.store_name) AS store_name,
         sum(k.gross_sales) AS sales, sum(k.void_amount) AS voids
  FROM mondays m JOIN gold.mv_daily_store_kpis k
    ON k.dt BETWEEN date_add(m.monday, -28) AND date_add(m.monday, -1)
  GROUP BY m.monday, k.location_id HAVING sum(k.gross_sales) > 0
),
benchmarks AS (
  SELECT monday, percentile(voids / sales, 0.5) AS median_rate
  FROM history GROUP BY monday HAVING count(*) >= 3
),
ranked AS (
  SELECT h.*, b.median_rate,
         row_number() OVER (PARTITION BY h.monday ORDER BY voids DESC, location_id) AS volume_rank,
         row_number() OVER (PARTITION BY h.monday ORDER BY
           greatest(0, voids - b.median_rate * sales) DESC, location_id) AS excess_rank
  FROM history h JOIN benchmarks b USING (monday)
),
outcomes AS (
  SELECT b.monday, k.location_id, max(k.store_name) AS store_name,
         greatest(0, sum(k.void_amount) - b.median_rate * sum(k.gross_sales)) AS observed_excess
  FROM benchmarks b JOIN gold.mv_daily_store_kpis k
    ON k.dt BETWEEN b.monday AND date_add(b.monday, 6)
  GROUP BY b.monday, k.location_id, b.median_rate
)
SELECT coalesce(r.monday, o.monday) AS monday, coalesce(r.location_id, o.location_id) AS location_id,
       coalesce(r.store_name, o.store_name) AS store_name, r.volume_rank, r.excess_rank,
       coalesce(o.observed_excess, 0) AS observed_excess
FROM ranked r FULL OUTER JOIN outcomes o USING (monday, location_id);
