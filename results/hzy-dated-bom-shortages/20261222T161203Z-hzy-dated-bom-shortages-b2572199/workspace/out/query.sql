WITH RECURSIVE
expansion(plant, effective_day, sku, qty) AS (
    SELECT plant, effective_day, sku, units
    FROM orders
    UNION ALL
    SELECT e.plant, e.effective_day, r.child, e.qty * r.per_parent
    FROM expansion AS e
    JOIN recipe AS r
      ON r.parent = e.sku
     AND r.since_day <= e.effective_day
     AND e.effective_day < r.until_day
),
leaf_required AS (
    SELECT e.plant AS plant,
           e.sku AS sku,
           SUM(e.qty) AS required_units
    FROM expansion AS e
    WHERE NOT EXISTS (
        SELECT 1
        FROM recipe AS r
        WHERE r.parent = e.sku
          AND r.since_day <= e.effective_day
          AND e.effective_day < r.until_day
    )
    GROUP BY e.plant, e.sku
),
free_stock AS (
    SELECT plant, sku, SUM(units) AS free_units
    FROM stock
    WHERE status = 'free'
    GROUP BY plant, sku
)
SELECT lr.plant AS plant,
       lr.sku AS sku,
       lr.required_units AS required_units,
       COALESCE(fs.free_units, 0) AS free_units,
       MAX(lr.required_units - COALESCE(fs.free_units, 0), 0) AS short_units
FROM leaf_required AS lr
LEFT JOIN free_stock AS fs
  ON fs.plant = lr.plant
 AND fs.sku = lr.sku
ORDER BY lr.plant, lr.sku;
