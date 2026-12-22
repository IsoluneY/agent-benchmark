WITH RECURSIVE
tree(snapshot, order_id, plant, day, known, need_expiry, sku, demand) AS (
  SELECT
    c.snapshot,
    o.id,
    o.plant,
    o.day,
    c.known,
    c.need_expiry,
    o.sku,
    o.units
  FROM closes AS c
  JOIN orders AS o
    ON o.seen <= c.known
   AND o.day < c.until_day

  UNION ALL

  SELECT
    n.snapshot,
    n.order_id,
    n.plant,
    n.day,
    n.known,
    n.need_expiry,
    l.component,
    MAX(
      l.minimum,
      (n.demand * l.numerator + l.denominator - 1) / l.denominator
    )
  FROM tree AS n
  JOIN headers AS h
    ON h.parent = n.sku
   AND (h.scope = n.plant OR h.scope = '*')
   AND h.lo <= n.day
   AND n.day < h.hi
   AND h.posted <= n.known
   AND NOT EXISTS (
     SELECT 1
     FROM headers AS h2
     WHERE h2.parent = n.sku
       AND (h2.scope = n.plant OR h2.scope = '*')
       AND h2.lo <= n.day
       AND n.day < h2.hi
       AND h2.posted <= n.known
       AND (
         (h2.scope = n.plant AND h.scope <> n.plant)
         OR (
           (h2.scope = n.plant) = (h.scope = n.plant)
           AND (
             h2.priority > h.priority
             OR (
               h2.priority = h.priority
               AND h2.posted > h.posted
             )
             OR (
               h2.priority = h.priority
               AND h2.posted = h.posted
               AND h2.recipe < h.recipe
             )
           )
         )
       )
   )
  JOIN lines AS l
    ON l.recipe = h.recipe
  WHERE h.state = 'released'
),
leaves AS (
  SELECT t.*
  FROM tree AS t
  WHERE NOT EXISTS (
    SELECT 1
    FROM headers AS h
    WHERE h.parent = t.sku
      AND (h.scope = t.plant OR h.scope = '*')
      AND h.lo <= t.day
      AND t.day < h.hi
      AND h.posted <= t.known
      AND h.state = 'released'
      AND NOT EXISTS (
        SELECT 1
        FROM headers AS h2
        WHERE h2.parent = t.sku
          AND (h2.scope = t.plant OR h2.scope = '*')
          AND h2.lo <= t.day
          AND t.day < h2.hi
          AND h2.posted <= t.known
          AND (
            (h2.scope = t.plant AND h.scope <> t.plant)
            OR (
              (h2.scope = t.plant) = (h.scope = t.plant)
              AND (
                h2.priority > h.priority
                OR (
                  h2.priority = h.priority
                  AND h2.posted > h.posted
                )
                OR (
                  h2.priority = h.priority
                  AND h2.posted = h.posted
                  AND h2.recipe < h.recipe
                )
              )
            )
          )
      )
  )
),
req AS (
  SELECT
    snapshot,
    plant,
    sku,
    SUM(demand) AS required,
    COUNT(DISTINCT order_id) AS origins
  FROM leaves
  GROUP BY snapshot, plant, sku
),
free_agg AS (
  SELECT
    r.snapshot,
    r.plant,
    r.sku,
    COALESCE(SUM(b.units), 0) AS free
  FROM req AS r
  JOIN closes AS c
    ON c.snapshot = r.snapshot
  LEFT JOIN balances AS b
    ON b.plant = r.plant
   AND b.sku = r.sku
   AND b.expiry >= c.need_expiry
   AND b.posted <= c.known
   AND b.phase = 'free'
  GROUP BY r.snapshot, r.plant, r.sku
)
SELECT
  r.snapshot,
  r.plant,
  r.sku,
  r.required,
  f.free,
  MAX(0, r.required - f.free) AS short,
  r.origins
FROM req AS r
JOIN free_agg AS f
  ON f.snapshot = r.snapshot
 AND f.plant = r.plant
 AND f.sku = r.sku;
