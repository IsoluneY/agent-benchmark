WITH RECURSIVE
eligible_orders AS (
  SELECT c.snapshot, c.known, c.until_day, c.need_expiry,
         o.id AS order_id, o.plant, o.sku, o.day, o.units
  FROM closes AS c
  JOIN orders AS o
    ON o.seen <= c.known
   AND o.day < c.until_day
),
dates AS (
  SELECT DISTINCT snapshot, known, plant, day
  FROM eligible_orders
),
header_candidates AS (
  SELECT d.snapshot, d.plant, d.day, h.parent, h.recipe,
         ROW_NUMBER() OVER (
           PARTITION BY d.snapshot, d.plant, d.day, h.parent
           ORDER BY CASE WHEN h.scope = d.plant THEN 1 ELSE 0 END DESC,
                    h.priority DESC,
                    h.posted DESC,
                    h.recipe ASC
         ) AS rn
  FROM dates AS d
  JOIN headers AS h
    ON (h.scope = d.plant OR h.scope = '*')
   AND h.lo <= d.day AND d.day < h.hi
   AND h.posted <= d.known
),
chosen AS (
  SELECT snapshot, plant, day, parent, recipe
  FROM header_candidates
  WHERE rn = 1
),
nodes(snapshot, plant, order_id, day, sku, qty) AS (
  SELECT snapshot, plant, order_id, day, sku, units
  FROM eligible_orders
  UNION ALL
  SELECT n.snapshot, n.plant, n.order_id, n.day, l.component,
         MAX(l.minimum,
             (n.qty * l.numerator + l.denominator - 1) / l.denominator)
  FROM nodes AS n
  JOIN chosen AS ch
    ON ch.snapshot = n.snapshot
   AND ch.plant = n.plant
   AND ch.day = n.day
   AND ch.parent = n.sku
  JOIN headers AS h
    ON h.recipe = ch.recipe
   AND h.state = 'released'
  JOIN lines AS l
    ON l.recipe = h.recipe
),
leaf_nodes AS (
  SELECT n.snapshot, n.plant, n.order_id, n.sku, n.qty
  FROM nodes AS n
  LEFT JOIN chosen AS ch
    ON ch.snapshot = n.snapshot
   AND ch.plant = n.plant
   AND ch.day = n.day
   AND ch.parent = n.sku
  LEFT JOIN headers AS h
    ON h.recipe = ch.recipe
  WHERE ch.recipe IS NULL OR h.state = 'opaque'
),
free_balances AS (
  SELECT c.snapshot, b.plant, b.sku, SUM(b.units) AS free_units
  FROM closes AS c
  JOIN balances AS b
    ON b.posted <= c.known
   AND b.expiry >= c.need_expiry
   AND b.phase = 'free'
  GROUP BY c.snapshot, b.plant, b.sku
)
SELECT ln.snapshot,
       ln.plant,
       ln.sku,
       SUM(ln.qty) AS required,
       COALESCE(fb.free_units, 0) AS free,
       CASE WHEN SUM(ln.qty) > COALESCE(fb.free_units, 0)
            THEN SUM(ln.qty) - COALESCE(fb.free_units, 0)
            ELSE 0 END AS short,
       COUNT(DISTINCT ln.order_id) AS origins
FROM leaf_nodes AS ln
LEFT JOIN free_balances AS fb
  ON fb.snapshot = ln.snapshot
 AND fb.plant = ln.plant
 AND fb.sku = ln.sku
GROUP BY ln.snapshot, ln.plant, ln.sku, fb.free_units;
