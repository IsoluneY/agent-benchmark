WITH RECURSIVE
eligible AS (
  SELECT c.snapshot, c.known, c.until_day, c.need_expiry,
         o.id, o.plant, o.sku, o.day, o.units
  FROM closes c
  JOIN orders o
    ON o.seen <= c.known
   AND o.day < c.until_day
),
day_ctx AS (
  SELECT DISTINCT snapshot, plant, day FROM eligible
),
hdr_candidates AS (
  SELECT dc.snapshot, dc.plant, dc.day, h.parent, h.recipe, h.state,
         h.priority, h.posted,
         CASE WHEN h.scope = dc.plant THEN 0 ELSE 1 END AS scope_rank
  FROM day_ctx dc
  JOIN closes c ON c.snapshot = dc.snapshot
  JOIN headers h
    ON (h.scope = dc.plant OR h.scope = '*')
   AND h.lo <= dc.day AND dc.day < h.hi
   AND h.posted <= c.known
),
selected_headers AS (
  SELECT snapshot, plant, day, parent, recipe, state
  FROM (
    SELECT hc.*,
           ROW_NUMBER() OVER (
             PARTITION BY snapshot, plant, day, parent
             ORDER BY scope_rank ASC, priority DESC, posted DESC, recipe ASC
           ) AS rn
    FROM hdr_candidates hc
  )
  WHERE rn = 1
),
root_groups AS (
  SELECT e.snapshot, e.plant, e.day, e.sku AS root_sku, e.units,
         COUNT(*) AS oc, sl.level AS lvl
  FROM eligible e
  JOIN sku_levels sl ON sl.sku = e.sku
  GROUP BY e.snapshot, e.plant, e.day, e.sku, e.units, sl.level
),
roots_json AS (
  SELECT COALESCE(json_group_array(json_object(
     's', snapshot, 'p', plant, 'd', day, 'r', root_sku,
     'u', units, 'k', root_sku, 'q', units, 'l', lvl,
     'c', 1, 'o', oc
  )), '[]') AS j
  FROM root_groups
),
rec(iter, cur_json, pending_json) AS (
  SELECT 0, '[]', j FROM roots_json
  UNION ALL
  SELECT r.iter + 1,
         (SELECT COALESCE(json_group_array(json(e.value)), '[]')
          FROM json_each(r.pending_json) e
          WHERE json_extract(e.value,'$.l') =
                (SELECT MIN(json_extract(e2.value,'$.l')) FROM json_each(r.pending_json) e2)
         ),
         (
          SELECT COALESCE(json_group_array(json_object(
             's', s, 'p', p, 'd', d, 'r', r, 'u', u,
             'k', k, 'q', q, 'l', l, 'c', c, 'o', o
          )), '[]')
          FROM (
            SELECT s,p,d,r,u,k,q,l, SUM(c) AS c, MAX(o) AS o
            FROM (
              SELECT
                json_extract(e.value,'$.s') AS s,
                json_extract(e.value,'$.p') AS p,
                json_extract(e.value,'$.d') AS d,
                json_extract(e.value,'$.r') AS r,
                json_extract(e.value,'$.u') AS u,
                json_extract(e.value,'$.k') AS k,
                json_extract(e.value,'$.q') AS q,
                json_extract(e.value,'$.l') AS l,
                json_extract(e.value,'$.c') AS c,
                json_extract(e.value,'$.o') AS o
              FROM json_each(r.pending_json) e
              WHERE json_extract(e.value,'$.l') >
                    (SELECT MIN(json_extract(e2.value,'$.l')) FROM json_each(r.pending_json) e2)
              UNION ALL
              SELECT
                json_extract(e.value,'$.s') AS s,
                json_extract(e.value,'$.p') AS p,
                json_extract(e.value,'$.d') AS d,
                json_extract(e.value,'$.r') AS r,
                json_extract(e.value,'$.u') AS u,
                ln.component AS k,
                MAX(ln.minimum,
                    (json_extract(e.value,'$.q') * ln.numerator + ln.denominator - 1)
                    / ln.denominator) AS q,
                sl.level AS l,
                json_extract(e.value,'$.c') AS c,
                json_extract(e.value,'$.o') AS o
              FROM json_each(r.pending_json) e
              JOIN selected_headers sh
                ON sh.snapshot = json_extract(e.value,'$.s')
               AND sh.plant = json_extract(e.value,'$.p')
               AND sh.day = json_extract(e.value,'$.d')
               AND sh.parent = json_extract(e.value,'$.k')
              JOIN lines ln ON ln.recipe = sh.recipe
              JOIN sku_levels sl ON sl.sku = ln.component
              WHERE json_extract(e.value,'$.l') =
                    (SELECT MIN(json_extract(e2.value,'$.l')) FROM json_each(r.pending_json) e2)
                AND sh.state = 'released'
            )
            GROUP BY s,p,d,r,u,k,q,l
          )
         )
  FROM rec r
  WHERE json_array_length(r.pending_json) > 0
),
all_states AS (
  SELECT
    json_extract(e.value,'$.s') AS snapshot,
    json_extract(e.value,'$.p') AS plant,
    json_extract(e.value,'$.d') AS day,
    json_extract(e.value,'$.r') AS root_sku,
    json_extract(e.value,'$.u') AS units,
    json_extract(e.value,'$.k') AS sku,
    json_extract(e.value,'$.q') AS demand,
    json_extract(e.value,'$.c') AS pc,
    json_extract(e.value,'$.o') AS oc
  FROM rec r, json_each(r.cur_json) e
  WHERE r.cur_json <> '[]'
),
leaf AS (
  SELECT st.snapshot, st.plant, st.sku, st.day, st.root_sku, st.units,
         st.demand, st.pc, st.oc
  FROM all_states st
  LEFT JOIN selected_headers sh
    ON sh.snapshot = st.snapshot
   AND sh.plant = st.plant
   AND sh.day = st.day
   AND sh.parent = st.sku
  WHERE sh.recipe IS NULL OR sh.state <> 'released'
),
leaf_grouped AS (
  SELECT snapshot, plant, day, root_sku, units, sku,
         SUM(pc * demand * oc) AS req,
         MAX(oc) AS org
  FROM leaf
  GROUP BY snapshot, plant, day, root_sku, units, sku
),
leaf_totals AS (
  SELECT snapshot, plant, sku,
         SUM(req) AS required,
         SUM(org) AS origins
  FROM leaf_grouped
  GROUP BY snapshot, plant, sku
),
free_bal AS (
  SELECT c.snapshot, b.plant, b.sku, SUM(b.units) AS free
  FROM closes c
  JOIN balances b
    ON b.posted <= c.known
   AND b.expiry >= c.need_expiry
   AND b.phase = 'free'
  GROUP BY c.snapshot, b.plant, b.sku
)
SELECT lt.snapshot, lt.plant, lt.sku,
       lt.required,
       COALESCE(fb.free, 0) AS free,
       MAX(0, lt.required - COALESCE(fb.free, 0)) AS short,
       lt.origins
FROM leaf_totals lt
LEFT JOIN free_bal fb
  ON fb.snapshot = lt.snapshot
 AND fb.plant = lt.plant
 AND fb.sku = lt.sku
;
