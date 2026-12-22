WITH RECURSIVE
  chain(region, scope, dist) AS (
    SELECT region, region, 0
    FROM regions
    UNION ALL
    SELECT c.region, r.parent, c.dist + 1
    FROM chain c
    JOIN regions r ON r.region = c.scope
    WHERE r.parent IS NOT NULL
  ),
  days(edition, day) AS (
    SELECT edition, day_lo
    FROM snapshots
    UNION ALL
    SELECT d.edition, d.day + 1
    FROM days d
    JOIN snapshots s ON s.edition = d.edition
    WHERE d.day + 1 < s.day_hi
  ),
  latest AS (
    SELECT edition, record, rev, scope, clause, known_at, day_lo, day_hi, role, action, wording
    FROM (
      SELECT s.edition,
             r.record,
             r.rev,
             r.scope,
             r.clause,
             r.known_at,
             r.day_lo,
             r.day_hi,
             r.role,
             r.action,
             r.wording,
             ROW_NUMBER() OVER (
               PARTITION BY s.edition, r.record
               ORDER BY r.rev DESC
             ) AS rn
      FROM snapshots s
      JOIN revisions r ON r.known_at <= s.known
    )
    WHERE rn = 1
  ),
  day_grid AS (
    SELECT d.edition, r.region, c.clause, d.day
    FROM days d
    CROSS JOIN regions r
    CROSS JOIN clauses c
  ),
  winner AS (
    SELECT edition, region, clause, day, record, rev, action, wording
    FROM (
      SELECT g.edition,
             g.region,
             g.clause,
             g.day,
             cand.record,
             cand.rev,
             cand.action,
             cand.wording,
             ROW_NUMBER() OVER (
               PARTITION BY g.edition, g.region, g.clause, g.day
               ORDER BY p.rank DESC,
                        ch.dist ASC,
                        cand.known_at DESC,
                        cand.record ASC
             ) AS rn
      FROM day_grid g
      JOIN chain ch ON ch.region = g.region
      JOIN latest cand
        ON cand.edition = g.edition
       AND cand.clause = g.clause
       AND cand.scope = ch.scope
       AND cand.day_lo <= g.day
       AND g.day < cand.day_hi
       AND cand.action IN ('publish', 'withdraw')
      LEFT JOIN precedence p ON p.role = cand.role
    )
    WHERE rn = 1
  ),
  state_rows AS (
    SELECT g.edition,
           g.region,
           g.clause,
           g.day,
           CASE
             WHEN w.record IS NULL THEN 'missing'
             ELSE w.action
           END AS mode,
           CASE
             WHEN w.action = 'publish' THEN w.wording
             ELSE NULL
           END AS wording,
           w.record AS source,
           w.rev AS source_rev
    FROM day_grid g
    LEFT JOIN winner w
      ON w.edition = g.edition
     AND w.region = g.region
     AND w.clause = g.clause
     AND w.day = g.day
  ),
  ordered AS (
    SELECT sr.*,
           LAG(day) OVER (PARTITION BY edition, region, clause ORDER BY day) AS prev_day,
           LAG(mode) OVER (PARTITION BY edition, region, clause ORDER BY day) AS prev_mode,
           LAG(wording) OVER (PARTITION BY edition, region, clause ORDER BY day) AS prev_wording,
           LAG(source) OVER (PARTITION BY edition, region, clause ORDER BY day) AS prev_source,
           LAG(source_rev) OVER (PARTITION BY edition, region, clause ORDER BY day) AS prev_source_rev
    FROM state_rows sr
  ),
  marked AS (
    SELECT o.*,
           CASE
             WHEN prev_day IS NULL
               OR day <> prev_day + 1
               OR mode IS NOT prev_mode
               OR wording IS NOT prev_wording
               OR source IS NOT prev_source
               OR source_rev IS NOT prev_source_rev
             THEN 1
             ELSE 0
           END AS is_start
    FROM ordered o
  ),
  grouped AS (
    SELECT m.*,
           SUM(is_start) OVER (
             PARTITION BY edition, region, clause
             ORDER BY day
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS grp
    FROM marked m
  )
SELECT edition,
       region,
       clause,
       MIN(day) AS lo,
       MAX(day) + 1 AS hi,
       wording,
       source,
       source_rev,
       mode
FROM grouped
GROUP BY edition, region, clause, grp, mode, source, source_rev, wording;
