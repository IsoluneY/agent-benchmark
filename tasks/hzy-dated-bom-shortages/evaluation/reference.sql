WITH RECURSIVE demand(plant, sku, day, units) AS (
    SELECT plant, sku, effective_day, units FROM orders
    UNION ALL
    SELECT d.plant, r.child, d.day, d.units * r.per_parent
    FROM demand d JOIN recipe r ON r.parent = d.sku
       AND r.since_day <= d.day AND d.day < r.until_day
),
leaf_needs AS (
    SELECT d.plant, d.sku, SUM(d.units) AS required_units
    FROM demand d
    WHERE NOT EXISTS (
        SELECT 1 FROM recipe r WHERE r.parent = d.sku
           AND r.since_day <= d.day AND d.day < r.until_day
    )
    GROUP BY d.plant, d.sku
),
available AS (
    SELECT plant, sku, SUM(units) AS free_units
    FROM stock WHERE status = 'free'
    GROUP BY plant, sku
)
SELECT n.plant, n.sku, n.required_units,
       COALESCE(a.free_units, 0) AS free_units,
       MAX(n.required_units - COALESCE(a.free_units, 0), 0) AS short_units
FROM leaf_needs n
LEFT JOIN available a ON a.plant = n.plant AND a.sku = n.sku;
