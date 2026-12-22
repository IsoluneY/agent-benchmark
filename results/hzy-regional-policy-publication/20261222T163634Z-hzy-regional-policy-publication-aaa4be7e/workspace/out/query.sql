WITH RECURSIVE
region_chain(region, scope, dist) AS (
    SELECT region, region, 0
    FROM regions
    UNION ALL
    SELECT rc.region, r.parent, rc.dist + 1
    FROM region_chain AS rc
    JOIN regions AS r ON r.region = rc.scope
    WHERE r.parent IS NOT NULL
),
snapshot_days(edition, day) AS (
    SELECT edition, day_lo
    FROM snapshots
    WHERE day_lo < day_hi
    UNION ALL
    SELECT sd.edition, sd.day + 1
    FROM snapshot_days AS sd
    JOIN snapshots AS s ON s.edition = sd.edition
    WHERE sd.day + 1 < s.day_hi
),
resolved AS (
    SELECT s.edition, r.record, r.rev, r.scope, r.clause, r.known_at,
           r.day_lo, r.day_hi, r.role, r.action, r.wording
    FROM snapshots AS s
    JOIN revisions AS r
      ON r.known_at <= s.known
    WHERE r.rev = (
        SELECT MAX(r2.rev)
        FROM revisions AS r2
        WHERE r2.record = r.record
          AND r2.known_at <= s.known
    )
),
winners AS (
    SELECT sd.edition, rc.region, c.clause, sd.day,
           res.record, res.rev, res.action, res.wording,
           ROW_NUMBER() OVER (
               PARTITION BY sd.edition, rc.region, c.clause, sd.day
               ORDER BY pr.rank DESC,
                        rc.dist ASC,
                        res.known_at DESC,
                        res.record ASC
           ) AS rn
    FROM snapshot_days AS sd
    JOIN regions AS rg ON 1 = 1
    JOIN region_chain AS rc ON rc.region = rg.region
    JOIN clauses AS c ON 1 = 1
    JOIN resolved AS res
      ON res.edition = sd.edition
     AND res.clause = c.clause
     AND res.scope = rc.scope
     AND res.action IN ('publish', 'withdraw')
     AND sd.day >= res.day_lo
     AND sd.day < res.day_hi
    LEFT JOIN precedence AS pr ON pr.role = res.role
),
state AS (
    SELECT sd.edition, rg.region, c.clause, sd.day,
           CASE
               WHEN w.record IS NULL THEN 'missing'
               WHEN w.action = 'publish' THEN 'publish'
               ELSE 'withdraw'
           END AS mode,
           CASE
               WHEN w.record IS NOT NULL AND w.action = 'publish' THEN w.wording
               ELSE NULL
           END AS wording,
           CASE WHEN w.record IS NULL THEN NULL ELSE w.record END AS source,
           CASE WHEN w.record IS NULL THEN NULL ELSE w.rev END AS source_rev
    FROM snapshot_days AS sd
    JOIN regions AS rg ON 1 = 1
    JOIN clauses AS c ON 1 = 1
    LEFT JOIN winners AS w
      ON w.edition = sd.edition
     AND w.region = rg.region
     AND w.clause = c.clause
     AND w.day = sd.day
     AND w.rn = 1
),
islands AS (
    SELECT edition, region, clause, day, mode, wording, source, source_rev,
           day - ROW_NUMBER() OVER (
               PARTITION BY edition, region, clause, mode, source, source_rev, wording
               ORDER BY day
           ) AS grp
    FROM state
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
FROM islands
GROUP BY edition, region, clause, mode, source, source_rev, wording, grp
