WITH RECURSIVE
region_chain(region, scope, dist) AS (
    SELECT region, region, 0
    FROM regions
    UNION ALL
    SELECT rc.region, r.parent, rc.dist + 1
    FROM region_chain rc
    JOIN regions r ON r.region = rc.scope
    WHERE r.parent IS NOT NULL
),
snap_days(edition, known, day, snap_lo, snap_hi) AS (
    SELECT edition, known, day_lo, day_lo, day_hi
    FROM snapshots
    WHERE day_lo < day_hi
    UNION ALL
    SELECT edition, known, day + 1, snap_lo, snap_hi
    FROM snap_days
    WHERE day + 1 < snap_hi
),
current_rev AS (
    SELECT edition, record, rev, scope, clause, known_at,
           day_lo, day_hi, role, action, wording
    FROM (
        SELECT s.edition AS edition,
               r.*,
               ROW_NUMBER() OVER (
                   PARTITION BY s.edition, r.record
                   ORDER BY r.rev DESC
               ) AS rn
        FROM snapshots s
        JOIN revisions r ON r.known_at <= s.known
    )
    WHERE rn = 1
),
daily AS (
    SELECT d.edition, rc.region, c.clause, d.day,
           cr.record, cr.rev, cr.action, cr.wording,
           ROW_NUMBER() OVER (
               PARTITION BY d.edition, rc.region, c.clause, d.day
               ORDER BY p.rank DESC, rc.dist ASC, cr.known_at DESC, cr.record ASC
           ) AS rn
    FROM snap_days d
    CROSS JOIN clauses c
    CROSS JOIN region_chain rc
    LEFT JOIN current_rev cr
           ON cr.edition = d.edition
          AND cr.clause = c.clause
          AND cr.scope = rc.scope
          AND cr.action IN ('publish', 'withdraw')
          AND d.day >= cr.day_lo
          AND d.day < cr.day_hi
    LEFT JOIN precedence p ON p.role = cr.role
),
day_states AS (
    SELECT edition, region, clause, day,
           CASE WHEN action IS NULL THEN 'missing' ELSE action END AS mode,
           CASE WHEN action = 'publish' THEN wording ELSE NULL END AS wording,
           CASE WHEN action IS NULL THEN NULL ELSE record END AS source,
           CASE WHEN action IS NULL THEN NULL ELSE rev END AS source_rev
    FROM daily
    WHERE rn = 1
),
numbered AS (
    SELECT *,
           day - ROW_NUMBER() OVER (
               PARTITION BY edition, region, clause,
                            mode, source, source_rev, wording
               ORDER BY day
           ) AS grp
    FROM day_states
)
SELECT edition, region, clause,
       MIN(day) AS lo,
       MAX(day) + 1 AS hi,
       wording, source, source_rev, mode
FROM numbered
GROUP BY edition, region, clause, mode, source, source_rev, wording, grp
ORDER BY edition, region, clause, lo;
