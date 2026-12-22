WITH RECURSIVE
base AS (
  SELECT c.snapshot     AS snapshot,
         c.known        AS known,
         c.need_expiry  AS need_expiry,
         o.id           AS order_id,
         o.plant        AS plant,
         o.day          AS day,
         o.sku          AS node,
         o.units        AS demand
  FROM closes AS c
  JOIN orders AS o
    ON o.seen <= c.known
   AND o.day < c.until_day
),
contexts AS (
  SELECT DISTINCT plant, day, known
  FROM base
),
ranked_headers AS (
  SELECT c.plant AS plant,
         c.day AS day,
         c.known AS known,
         h.parent AS parent,
         h.recipe AS recipe,
         h.state AS state,
         ROW_NUMBER() OVER (
           PARTITION BY c.plant, c.day, c.known, h.parent
           ORDER BY
             CASE WHEN h.scope = c.plant THEN 0 ELSE 1 END,
             h.priority DESC,
             h.posted DESC,
             h.recipe ASC
         ) AS rn
  FROM contexts AS c
  JOIN headers AS h
    ON (h.scope = c.plant OR h.scope = '*')
   AND h.lo <= c.day
   AND c.day < h.hi
   AND h.posted <= c.known
),
best_header AS (
  SELECT plant, day, known, parent, recipe, state
  FROM ranked_headers
  WHERE rn = 1
),
expand(snapshot, known, need_expiry, order_id, plant, day, node, demand) AS (
  SELECT snapshot, known, need_expiry, order_id, plant, day, node, demand
  FROM base

  UNION ALL

  SELECT e.snapshot,
         e.known,
         e.need_expiry,
         e.order_id,
         e.plant,
         e.day,
         l.component,
         CASE
           WHEN ((e.demand * l.numerator) + l.denominator - 1) / l.denominator < l.minimum
             THEN l.minimum
           ELSE ((e.demand * l.numerator) + l.denominator - 1) / l.denominator
         END
  FROM expand AS e
  JOIN best_header AS h
    ON h.plant = e.plant
   AND h.day = e.day
   AND h.known = e.known
   AND h.parent = e.node
   AND h.state = 'released'
  JOIN lines AS l
    ON l.recipe = h.recipe
),
leaves AS (
  SELECT e.snapshot AS snapshot,
         e.plant AS plant,
         e.node AS sku,
         e.order_id AS order_id,
         e.demand AS demand
  FROM expand AS e
  LEFT JOIN best_header AS h
    ON h.plant = e.plant
   AND h.day = e.day
   AND h.known = e.known
   AND h.parent = e.node
  WHERE h.recipe IS NULL OR h.state <> 'released'
),
agg AS (
  SELECT snapshot,
         plant,
         sku,
         SUM(demand) AS required,
         COUNT(DISTINCT order_id) AS origins
  FROM leaves
  GROUP BY snapshot, plant, sku
),
with_free AS (
  SELECT a.snapshot AS snapshot,
         a.plant AS plant,
         a.sku AS sku,
         a.required AS required,
         a.origins AS origins,
         COALESCE((
           SELECT SUM(b.units)
           FROM balances AS b
           WHERE b.plant = a.plant
             AND b.sku = a.sku
             AND b.expiry >= c.need_expiry
             AND b.posted <= c.known
             AND b.phase = 'free'
         ), 0) AS free
  FROM agg AS a
  JOIN closes AS c
    ON c.snapshot = a.snapshot
)
SELECT snapshot,
       plant,
       sku,
       required,
       free,
       CASE WHEN required > free THEN required - free ELSE 0 END AS short,
       origins
FROM with_free
ORDER BY snapshot, plant, sku;
