WITH RECURSIVE
eligible_orders AS (
  SELECT
    c.snapshot,
    c.known,
    c.need_expiry,
    o.id AS order_id,
    o.plant,
    o.day,
    o.sku,
    o.units
  FROM closes c
  JOIN orders o
    ON o.seen <= c.known
   AND o.day < c.until_day
),
header_candidates AS (
  SELECT
    ctx.snapshot,
    ctx.known,
    ctx.plant,
    ctx.day,
    h.parent,
    h.recipe,
    h.state,
    ROW_NUMBER() OVER (
      PARTITION BY ctx.snapshot, ctx.plant, ctx.day, h.parent
      ORDER BY
        CASE WHEN h.scope = ctx.plant THEN 0 ELSE 1 END,
        h.priority DESC,
        h.posted DESC,
        h.recipe ASC
    ) AS rn
  FROM (
    SELECT DISTINCT snapshot, known, plant, day
    FROM eligible_orders
  ) AS ctx
  JOIN headers h
    ON (h.scope = ctx.plant OR h.scope = '*')
   AND h.lo <= ctx.day
   AND ctx.day < h.hi
   AND h.posted <= ctx.known
),
selected_header AS (
  SELECT snapshot, plant, day, parent, recipe, state
  FROM header_candidates
  WHERE rn = 1
),
expanded AS (
  SELECT
    e.snapshot,
    e.plant,
    e.day,
    e.need_expiry,
    e.order_id,
    e.sku AS node_sku,
    e.units AS demand
  FROM eligible_orders e

  UNION ALL

  SELECT
    n.snapshot,
    n.plant,
    n.day,
    n.need_expiry,
    n.order_id,
    l.component AS node_sku,
    MAX(
      l.minimum,
      (n.demand * l.numerator) / l.denominator
        + CASE
            WHEN (n.demand * l.numerator) % l.denominator <> 0 THEN 1
            ELSE 0
          END
    ) AS demand
  FROM expanded n
  JOIN selected_header s
    ON s.snapshot = n.snapshot
   AND s.plant = n.plant
   AND s.day = n.day
   AND s.parent = n.node_sku
   AND s.state = 'released'
  JOIN lines l
    ON l.recipe = s.recipe
),
leaf_demands AS (
  SELECT
    n.snapshot,
    n.plant,
    n.order_id,
    n.node_sku AS sku,
    n.demand
  FROM expanded n
  LEFT JOIN selected_header s
    ON s.snapshot = n.snapshot
   AND s.plant = n.plant
   AND s.day = n.day
   AND s.parent = n.node_sku
  WHERE s.recipe IS NULL
     OR s.state = 'opaque'
),
demand_totals AS (
  SELECT
    snapshot,
    plant,
    sku,
    SUM(demand) AS required,
    COUNT(DISTINCT order_id) AS origins
  FROM leaf_demands
  GROUP BY snapshot, plant, sku
),
free_balances AS (
  SELECT
    c.snapshot,
    b.plant,
    b.sku,
    SUM(b.units) AS free
  FROM closes c
  JOIN balances b
    ON b.expiry >= c.need_expiry
   AND b.posted <= c.known
   AND b.phase = 'free'
  GROUP BY c.snapshot, b.plant, b.sku
)
SELECT
  d.snapshot,
  d.plant,
  d.sku,
  d.required,
  COALESCE(f.free, 0) AS free,
  MAX(d.required - COALESCE(f.free, 0), 0) AS short,
  d.origins
FROM demand_totals d
LEFT JOIN free_balances f
  ON f.snapshot = d.snapshot
 AND f.plant = d.plant
 AND f.sku = d.sku;
