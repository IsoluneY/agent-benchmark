WITH RECURSIVE
tree(snapshot, known, until_day, need_expiry, order_id, plant, sku, day, demand) AS (
    SELECT
        c.snapshot,
        c.known,
        c.until_day,
        c.need_expiry,
        o.id,
        o.plant,
        o.sku,
        o.day,
        o.units
    FROM closes AS c
    JOIN orders AS o
      ON o.seen <= c.known
     AND o.day < c.until_day

    UNION ALL

    SELECT
        t.snapshot,
        t.known,
        t.until_day,
        t.need_expiry,
        t.order_id,
        t.plant,
        l.component,
        t.day,
        MAX(
            l.minimum,
            (t.demand * l.numerator + l.denominator - 1) / l.denominator
        )
    FROM tree AS t
    JOIN headers AS h
      ON h.recipe = (
          SELECT h2.recipe
          FROM headers AS h2
          WHERE h2.parent = t.sku
            AND (h2.scope = t.plant OR h2.scope = '*')
            AND h2.lo <= t.day
            AND t.day < h2.hi
            AND h2.posted <= t.known
          ORDER BY
              CASE WHEN h2.scope = '*' THEN 1 ELSE 0 END,
              h2.priority DESC,
              h2.posted DESC,
              h2.recipe ASC
          LIMIT 1
      )
    JOIN lines AS l
      ON l.recipe = h.recipe
    WHERE h.state = 'released'
),
leaves AS (
    SELECT t.*
    FROM tree AS t
    LEFT JOIN headers AS h
      ON h.recipe = (
          SELECT h2.recipe
          FROM headers AS h2
          WHERE h2.parent = t.sku
            AND (h2.scope = t.plant OR h2.scope = '*')
            AND h2.lo <= t.day
            AND t.day < h2.hi
            AND h2.posted <= t.known
          ORDER BY
              CASE WHEN h2.scope = '*' THEN 1 ELSE 0 END,
              h2.priority DESC,
              h2.posted DESC,
              h2.recipe ASC
          LIMIT 1
      )
    WHERE h.recipe IS NULL OR h.state <> 'released'
),
demand AS (
    SELECT
        snapshot,
        plant,
        sku,
        SUM(demand) AS required,
        COUNT(DISTINCT order_id) AS origins
    FROM leaves
    GROUP BY snapshot, plant, sku
),
free_by_lot AS (
    SELECT
        c.snapshot,
        b.plant,
        b.sku,
        SUM(b.units) AS free
    FROM closes AS c
    JOIN balances AS b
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
    CASE
        WHEN d.required > COALESCE(f.free, 0)
        THEN d.required - COALESCE(f.free, 0)
        ELSE 0
    END AS short,
    d.origins
FROM demand AS d
LEFT JOIN free_by_lot AS f
  ON f.snapshot = d.snapshot
 AND f.plant = d.plant
 AND f.sku = d.sku;
