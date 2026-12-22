WITH RECURSIVE
r(snapshot, known, until_day, need_expiry, lvl, pending, leaves) AS (
  SELECT
    c.snapshot,
    c.known,
    c.until_day,
    c.need_expiry,
    (SELECT MIN(level) FROM sku_levels),
    COALESCE((
      SELECT json_group_object(json_array(o.plant, o.day, o.id, o.sku, o.units), 1)
      FROM orders o
      WHERE o.seen <= c.known AND o.day < c.until_day
    ), '{}'),
    '{}'
  FROM closes c

  UNION ALL

  SELECT
    r.snapshot,
    r.known,
    r.until_day,
    r.need_expiry,
    (SELECT MIN(level) FROM sku_levels WHERE level > r.lvl),
    COALESCE((
      SELECT json_group_object(k, w)
      FROM (
        SELECT k, SUM(weight) AS w
        FROM (
          SELECT je.key AS k, CAST(je.value AS INTEGER) AS weight
          FROM json_each(r.pending) je
          JOIN sku_levels sl ON sl.sku = json_extract(je.key, '$[3]')
          WHERE sl.level > r.lvl

          UNION ALL

          SELECT
            json_array(
              json_extract(je.key, '$[0]'),
              json_extract(je.key, '$[1]'),
              json_extract(je.key, '$[2]'),
              l.component,
              MAX(
                l.minimum,
                (CAST(json_extract(je.key, '$[4]') AS INTEGER) * l.numerator + l.denominator - 1) / l.denominator
              )
            ) AS k,
            CAST(je.value AS INTEGER) AS weight
          FROM json_each(r.pending) je
          JOIN sku_levels sl ON sl.sku = json_extract(je.key, '$[3]')
          JOIN headers h ON h.recipe = (
            SELECT h2.recipe
            FROM headers h2
            WHERE h2.parent = json_extract(je.key, '$[3]')
              AND (h2.scope = json_extract(je.key, '$[0]') OR h2.scope = '*')
              AND h2.lo <= CAST(json_extract(je.key, '$[1]') AS INTEGER)
              AND CAST(json_extract(je.key, '$[1]') AS INTEGER) < h2.hi
              AND h2.posted <= r.known
            ORDER BY
              CASE WHEN h2.scope = '*' THEN 1 ELSE 0 END,
              h2.priority DESC,
              h2.posted DESC,
              h2.recipe COLLATE BINARY ASC
            LIMIT 1
          )
          JOIN lines l ON l.recipe = h.recipe
          WHERE sl.level = r.lvl AND h.state = 'released'
        )
        GROUP BY k
      )
    ), '{}'),
    COALESCE((
      SELECT json_group_object(k, d)
      FROM (
        SELECT k, SUM(demand) AS d
        FROM (
          SELECT le.key AS k, CAST(le.value AS INTEGER) AS demand
          FROM json_each(r.leaves) le

          UNION ALL

          SELECT
            json_array(
              json_extract(je.key, '$[0]'),
              json_extract(je.key, '$[3]'),
              json_extract(je.key, '$[2]')
            ) AS k,
            CAST(json_extract(je.key, '$[4]') AS INTEGER) * CAST(je.value AS INTEGER) AS demand
          FROM json_each(r.pending) je
          JOIN sku_levels sl ON sl.sku = json_extract(je.key, '$[3]')
          LEFT JOIN headers h ON h.recipe = (
            SELECT h2.recipe
            FROM headers h2
            WHERE h2.parent = json_extract(je.key, '$[3]')
              AND (h2.scope = json_extract(je.key, '$[0]') OR h2.scope = '*')
              AND h2.lo <= CAST(json_extract(je.key, '$[1]') AS INTEGER)
              AND CAST(json_extract(je.key, '$[1]') AS INTEGER) < h2.hi
              AND h2.posted <= r.known
            ORDER BY
              CASE WHEN h2.scope = '*' THEN 1 ELSE 0 END,
              h2.priority DESC,
              h2.posted DESC,
              h2.recipe COLLATE BINARY ASC
            LIMIT 1
          )
          WHERE sl.level = r.lvl AND (h.recipe IS NULL OR h.state <> 'released')
        )
        GROUP BY k
      )
    ), '{}')
  FROM r
  WHERE r.lvl IS NOT NULL
),
leaf_rows AS (
  SELECT
    r.snapshot,
    CAST(json_extract(je.key, '$[0]') AS TEXT) AS plant,
    CAST(json_extract(je.key, '$[1]') AS TEXT) AS sku,
    CAST(json_extract(je.key, '$[2]') AS TEXT) AS order_id,
    CAST(je.value AS INTEGER) AS demand
  FROM r
  CROSS JOIN json_each(r.leaves) je
  WHERE r.lvl IS NULL
),
aggregated AS (
  SELECT
    snapshot,
    plant,
    sku,
    SUM(demand) AS required,
    COUNT(DISTINCT order_id) AS origins
  FROM leaf_rows
  GROUP BY snapshot, plant, sku
)
SELECT
  a.snapshot AS snapshot,
  a.plant AS plant,
  a.sku AS sku,
  a.required AS required,
  COALESCE((
    SELECT SUM(b.units)
    FROM balances b
    JOIN closes c ON c.snapshot = a.snapshot
    WHERE b.plant = a.plant
      AND b.sku = a.sku
      AND b.expiry >= c.need_expiry
      AND b.posted <= c.known
      AND b.phase = 'free'
  ), 0) AS free,
  MAX(0, a.required - COALESCE((
    SELECT SUM(b.units)
    FROM balances b
    JOIN closes c ON c.snapshot = a.snapshot
    WHERE b.plant = a.plant
      AND b.sku = a.sku
      AND b.expiry >= c.need_expiry
      AND b.posted <= c.known
      AND b.phase = 'free'
  ), 0)) AS short,
  a.origins AS origins
FROM aggregated a
