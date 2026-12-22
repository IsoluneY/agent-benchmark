WITH RECURSIVE rec(snapshot, known, until_day, need_expiry, step, frontier, leaves) AS (
  SELECT
    c.snapshot,
    c.known,
    c.until_day,
    c.need_expiry,
    0,
    (
      SELECT json_object(
        'm', MIN(r.lvl),
        's', json_group_array(json_object(
          'plant', r.plant,
          'oid', r.oid,
          'day', r.day,
          'sku', r.sku,
          'demand', r.demand,
          'mult', 1,
          'lvl', r.lvl
        ))
      )
      FROM (
        SELECT
          o.plant AS plant,
          o.id AS oid,
          o.day AS day,
          o.sku AS sku,
          o.units AS demand,
          sl.level AS lvl
        FROM orders o
        JOIN sku_levels sl ON sl.sku = o.sku
        WHERE o.seen <= c.known
          AND o.day < c.until_day
      ) r
    ),
    NULL
  FROM closes c
  UNION ALL
  SELECT
    it.snapshot,
    it.known,
    it.until_day,
    it.need_expiry,
    it.step + 1,
    (
      SELECT json_object(
        'm', MIN(q.lvl),
        's', json_group_array(json_object(
          'plant', q.plant,
          'oid', q.oid,
          'day', q.day,
          'sku', q.sku,
          'demand', q.demand,
          'mult', q.mult,
          'lvl', q.lvl
        ))
      )
      FROM (
        SELECT plant, oid, day, sku, demand, lvl, SUM(mult) AS mult
        FROM (
          SELECT
            j.value->>'plant' AS plant,
            j.value->>'oid' AS oid,
            CAST(j.value->>'day' AS INTEGER) AS day,
            j.value->>'sku' AS sku,
            CAST(j.value->>'demand' AS INTEGER) AS demand,
            CAST(j.value->>'lvl' AS INTEGER) AS lvl,
            CAST(j.value->>'mult' AS INTEGER) AS mult
          FROM json_each(it.frontier, '$.s') j
          WHERE CAST(j.value->>'lvl' AS INTEGER) > CAST(it.frontier->>'$.m' AS INTEGER)
          UNION ALL
          SELECT
            r.plant AS plant,
            r.oid AS oid,
            r.day AS day,
            l.component AS sku,
            MAX(l.minimum, ((r.demand * l.numerator - 1) / l.denominator) + 1) AS demand,
            sl.level AS lvl,
            r.mult AS mult
          FROM (
            SELECT
              hh.plant, hh.oid, hh.day, hh.sku, hh.demand, hh.mult,
              hh.recipe, hh.state
            FROM (
              SELECT
                j.key AS k,
                j.value->>'plant' AS plant,
                j.value->>'oid' AS oid,
                CAST(j.value->>'day' AS INTEGER) AS day,
                j.value->>'sku' AS sku,
                CAST(j.value->>'demand' AS INTEGER) AS demand,
                CAST(j.value->>'mult' AS INTEGER) AS mult,
                CAST(j.value->>'lvl' AS INTEGER) AS lvl,
                h.recipe AS recipe,
                h.state AS state,
                ROW_NUMBER() OVER (
                  PARTITION BY j.key
                  ORDER BY
                    CASE WHEN h.scope = (j.value->>'plant') THEN 0 ELSE 1 END,
                    h.priority DESC,
                    h.posted DESC,
                    h.recipe ASC
                ) AS rn
              FROM json_each(it.frontier, '$.s') j
              LEFT JOIN headers h
                ON h.parent = (j.value->>'sku')
               AND h.posted <= it.known
               AND h.lo <= CAST(j.value->>'day' AS INTEGER)
               AND CAST(j.value->>'day' AS INTEGER) < h.hi
               AND (h.scope = (j.value->>'plant') OR h.scope = '*')
              WHERE CAST(j.value->>'lvl' AS INTEGER) = CAST(it.frontier->>'$.m' AS INTEGER)
            ) hh
            WHERE hh.rn = 1
          ) r
          JOIN lines l ON l.recipe = r.recipe
          JOIN sku_levels sl ON sl.sku = l.component
          WHERE r.state = 'released'
        )
        GROUP BY plant, oid, day, sku, demand, lvl
      ) q
    ),
    (
      SELECT json_group_array(json_object(
        'plant', t.plant,
        'oid', t.oid,
        'day', t.day,
        'sku', t.sku,
        'demand', t.demand,
        'mult', t.mult,
        'lvl', t.lvl
      ))
      FROM (
        SELECT
          hh.plant, hh.oid, hh.day, hh.sku, hh.demand, hh.mult, hh.lvl
        FROM (
          SELECT
            j.key AS k,
            j.value->>'plant' AS plant,
            j.value->>'oid' AS oid,
            CAST(j.value->>'day' AS INTEGER) AS day,
            j.value->>'sku' AS sku,
            CAST(j.value->>'demand' AS INTEGER) AS demand,
            CAST(j.value->>'mult' AS INTEGER) AS mult,
            CAST(j.value->>'lvl' AS INTEGER) AS lvl,
            h.state AS state,
            ROW_NUMBER() OVER (
              PARTITION BY j.key
              ORDER BY
                CASE WHEN h.scope = (j.value->>'plant') THEN 0 ELSE 1 END,
                h.priority DESC,
                h.posted DESC,
                h.recipe ASC
            ) AS rn
          FROM json_each(it.frontier, '$.s') j
          LEFT JOIN headers h
            ON h.parent = (j.value->>'sku')
           AND h.posted <= it.known
           AND h.lo <= CAST(j.value->>'day' AS INTEGER)
           AND CAST(j.value->>'day' AS INTEGER) < h.hi
           AND (h.scope = (j.value->>'plant') OR h.scope = '*')
          WHERE CAST(j.value->>'lvl' AS INTEGER) = CAST(it.frontier->>'$.m' AS INTEGER)
        ) hh
        WHERE hh.rn = 1
          AND (hh.state IS NULL OR hh.state <> 'released')
      ) t
    )
  FROM rec it
  WHERE json_array_length(it.frontier, '$.s') > 0
),
leaf_states AS (
  SELECT
    r.snapshot,
    j.value->>'plant' AS plant,
    j.value->>'oid' AS oid,
    j.value->>'sku' AS sku,
    CAST(j.value->>'demand' AS INTEGER) AS demand,
    CAST(j.value->>'mult' AS INTEGER) AS mult
  FROM rec r, json_each(r.leaves) j
  WHERE r.leaves IS NOT NULL
    AND json_array_length(r.leaves) > 0
),
requirements AS (
  SELECT
    snapshot,
    plant,
    sku,
    SUM(demand * mult) AS required,
    COUNT(DISTINCT oid) AS origins
  FROM leaf_states
  GROUP BY snapshot, plant, sku
),
free_by_key AS (
  SELECT
    c.snapshot,
    b.plant,
    b.sku,
    SUM(b.units) AS free
  FROM closes c
  JOIN balances b
    ON b.posted <= c.known
   AND b.expiry >= c.need_expiry
   AND b.phase = 'free'
  GROUP BY c.snapshot, b.plant, b.sku
)
SELECT
  rq.snapshot,
  rq.plant,
  rq.sku,
  rq.required,
  COALESCE(fb.free, 0) AS free,
  CASE WHEN rq.required > COALESCE(fb.free, 0)
       THEN rq.required - COALESCE(fb.free, 0)
       ELSE 0 END AS short,
  rq.origins
FROM requirements rq
LEFT JOIN free_by_key fb
  ON fb.snapshot = rq.snapshot
 AND fb.plant = rq.plant
 AND fb.sku = rq.sku
