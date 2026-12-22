WITH RECURSIVE
  days(edition, known, day, day_hi) AS (
    SELECT edition, known, day_lo, day_hi
    FROM snapshots
    WHERE day_lo < day_hi
    UNION ALL
    SELECT edition, known, day + 1, day_hi
    FROM days
    WHERE day + 1 < day_hi
  ),
  ancestors(region, scope, dist) AS (
    SELECT region, region, 0
    FROM regions
    UNION ALL
    SELECT a.region, r.parent, a.dist + 1
    FROM ancestors a
    JOIN regions r ON r.region = a.scope
    WHERE r.parent IS NOT NULL
  ),
  ranked_revisions AS (
    SELECT
      s.edition,
      rv.record,
      rv.rev,
      rv.scope,
      rv.clause,
      rv.known_at,
      rv.day_lo,
      rv.day_hi,
      rv.role,
      rv.action,
      rv.wording,
      ROW_NUMBER() OVER (
        PARTITION BY s.edition, rv.record
        ORDER BY rv.rev DESC
      ) AS rn
    FROM (SELECT DISTINCT edition, known FROM snapshots) s
    JOIN revisions rv ON rv.known_at <= s.known
  ),
  visible AS (
    SELECT edition, record, rev, scope, clause, known_at, day_lo, day_hi, role, action, wording
    FROM ranked_revisions
    WHERE rn = 1
      AND action IN ('publish', 'withdraw')
  ),
  day_grid AS (
    SELECT d.edition, d.day, r.region, c.clause
    FROM days d
    CROSS JOIN regions r
    CROSS JOIN clauses c
  ),
  candidates AS (
    SELECT
      g.edition,
      g.day,
      g.region,
      g.clause,
      v.record,
      v.rev,
      v.action,
      v.wording,
      v.known_at,
      p.rank AS role_rank,
      a.dist,
      ROW_NUMBER() OVER (
        PARTITION BY g.edition, g.day, g.region, g.clause
        ORDER BY p.rank DESC, a.dist ASC, v.known_at DESC, v.record ASC
      ) AS rn
    FROM day_grid g
    JOIN visible v
      ON v.edition = g.edition
     AND v.clause = g.clause
     AND g.day >= v.day_lo
     AND g.day < v.day_hi
    JOIN ancestors a
      ON a.region = g.region
     AND a.scope = v.scope
    LEFT JOIN precedence p
      ON p.role = v.role
  ),
  winners AS (
    SELECT edition, day, region, clause, record, rev, action, wording
    FROM candidates
    WHERE rn = 1
  ),
  daily AS (
    SELECT
      g.edition,
      g.region,
      g.clause,
      g.day,
      COALESCE(w.action, 'missing') AS mode,
      CASE WHEN w.action = 'publish' THEN w.wording ELSE NULL END AS wording,
      CASE WHEN w.action IS NOT NULL THEN w.record ELSE NULL END AS source,
      CASE WHEN w.action IS NOT NULL THEN w.rev ELSE NULL END AS source_rev
    FROM day_grid g
    LEFT JOIN winners w
      ON w.edition = g.edition
     AND w.day = g.day
     AND w.region = g.region
     AND w.clause = g.clause
  ),
  islands AS (
    SELECT
      edition,
      region,
      clause,
      day,
      mode,
      wording,
      source,
      source_rev,
      day - ROW_NUMBER() OVER (
        PARTITION BY edition, region, clause, mode, source, source_rev, wording
        ORDER BY day
      ) AS island
    FROM daily
  )
SELECT
  edition,
  region,
  clause,
  MIN(day) AS lo,
  MAX(day) + 1 AS hi,
  wording,
  source,
  source_rev,
  mode
FROM islands
GROUP BY edition, region, clause, mode, source, source_rev, wording, island
ORDER BY edition, region, clause, lo;
