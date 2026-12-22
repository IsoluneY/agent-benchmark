WITH RECURSIVE
walk(snapshot, order_id, plant, day, known, payload) AS (
  SELECT
    c.snapshot,
    o.id,
    o.plant,
    o.day,
    c.known,
    json_object(
      's', json_array(json_array('E', o.sku, o.units, 1)),
      'm', (SELECT sl.level FROM sku_levels sl WHERE sl.sku = o.sku)
    )
  FROM closes c
  JOIN orders o
    ON o.seen <= c.known
   AND o.day < c.until_day

  UNION ALL

  SELECT
    w.snapshot,
    w.order_id,
    w.plant,
    w.day,
    w.known,
    (
      SELECT json_object(
        's', json_group_array(json_array(type, sku, d, total)),
        'm', MIN(CASE WHEN type = 'E' THEN lvl END)
      )
      FROM (
        SELECT
          type,
          sku,
          CASE WHEN type = 'E' THEN d ELSE 0 END AS d,
          SUM(val) AS total,
          MAX(lvl) AS lvl
        FROM (
          /* Carry already-accumulated leaf totals. */
          SELECT
            'L' AS type,
            json_extract(j.value, '$[1]') AS sku,
            0 AS d,
            json_extract(j.value, '$[3]') AS val,
            NULL AS lvl
          FROM json_each(w.payload, '$.s') j
          WHERE json_extract(j.value, '$[0]') = 'L'

          UNION ALL

          /* Carry pending work whose level is above the current minimum level. */
          SELECT
            'E' AS type,
            json_extract(j.value, '$[1]') AS sku,
            json_extract(j.value, '$[2]') AS d,
            json_extract(j.value, '$[3]') AS val,
            sl.level AS lvl
          FROM json_each(w.payload, '$.s') j
          JOIN sku_levels sl
            ON sl.sku = json_extract(j.value, '$[1]')
          WHERE json_extract(j.value, '$[0]') = 'E'
            AND sl.level > json_extract(w.payload, '$.m')

          UNION ALL

          /* Process all pending states at the current minimum level. */
          SELECT
            CASE WHEN h.state = 'released' THEN 'E' ELSE 'L' END AS type,
            CASE WHEN h.state = 'released' THEN l.component ELSE e.sku END AS sku,
            CASE WHEN h.state = 'released'
                 THEN MAX(
                   l.minimum,
                   (e.demand * l.numerator + l.denominator - 1) / l.denominator
                 )
                 ELSE 0
            END AS d,
            CASE WHEN h.state = 'released'
                 THEN e.cnt
                 ELSE e.demand * e.cnt
            END AS val,
            CASE WHEN h.state = 'released' THEN slc.level ELSE NULL END AS lvl
          FROM (
            SELECT
              json_extract(j.value, '$[1]') AS sku,
              json_extract(j.value, '$[2]') AS demand,
              json_extract(j.value, '$[3]') AS cnt,
              (
                SELECT h2.recipe
                FROM headers h2
                CROSS JOIN (
                  SELECT w.plant AS plant, w.day AS day, w.known AS known
                ) ctx
                WHERE h2.parent = json_extract(j.value, '$[1]')
                  AND (h2.scope = ctx.plant OR h2.scope = '*')
                  AND h2.lo <= ctx.day
                  AND ctx.day < h2.hi
                  AND h2.posted <= ctx.known
                ORDER BY
                  CASE WHEN h2.scope = ctx.plant THEN 0 ELSE 1 END,
                  h2.priority DESC,
                  h2.posted DESC,
                  h2.recipe ASC
                LIMIT 1
              ) AS recipe
            FROM json_each(w.payload, '$.s') j
            JOIN sku_levels sl
              ON sl.sku = json_extract(j.value, '$[1]')
            WHERE json_extract(j.value, '$[0]') = 'E'
              AND sl.level = json_extract(w.payload, '$.m')
          ) e
          LEFT JOIN headers h
            ON h.recipe = e.recipe
          LEFT JOIN lines l
            ON l.recipe = h.recipe
           AND h.state = 'released'
          LEFT JOIN sku_levels slc
            ON slc.sku = l.component
           AND h.state = 'released'
          WHERE h.state IS NULL
             OR h.state <> 'released'
             OR l.recipe IS NOT NULL
        ) raw
        GROUP BY type, sku, CASE WHEN type = 'E' THEN d ELSE 0 END
      ) agg
    )
  FROM walk w
  WHERE json_extract(w.payload, '$.m') IS NOT NULL
),
terminal_leaves AS (
  SELECT
    w.snapshot,
    w.order_id,
    w.plant,
    json_extract(le.value, '$[1]') AS sku,
    json_extract(le.value, '$[3]') AS demand
  FROM walk w
  JOIN json_each(w.payload, '$.s') le
    ON json_extract(w.payload, '$.m') IS NULL
   AND json_extract(le.value, '$[0]') = 'L'
),
leaf_totals AS (
  SELECT
    snapshot,
    plant,
    sku,
    SUM(demand) AS required,
    COUNT(DISTINCT order_id) AS origins
  FROM terminal_leaves
  GROUP BY snapshot, plant, sku
),
free_sums AS (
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
  t.snapshot,
  t.plant,
  t.sku,
  t.required,
  COALESCE(f.free, 0) AS free,
  CASE
    WHEN t.required > COALESCE(f.free, 0)
      THEN t.required - COALESCE(f.free, 0)
    ELSE 0
  END AS short,
  t.origins
FROM leaf_totals t
LEFT JOIN free_sums f
  ON f.snapshot = t.snapshot
 AND f.plant = t.plant
 AND f.sku = t.sku;
