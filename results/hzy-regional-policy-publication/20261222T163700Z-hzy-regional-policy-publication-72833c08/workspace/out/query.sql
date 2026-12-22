WITH RECURSIVE
anc(region, scope, dist) AS (
    SELECT region, region, 0
    FROM regions
    UNION ALL
    SELECT a.region, r.parent, a.dist + 1
    FROM anc AS a
    JOIN regions AS r ON r.region = a.scope
    WHERE r.parent IS NOT NULL
),
snap_rev AS (
    SELECT s.edition,
           rv.record, rv.rev, rv.scope, rv.clause, rv.known_at,
           rv.day_lo, rv.day_hi, rv.role, rv.action, rv.wording,
           ROW_NUMBER() OVER (
               PARTITION BY s.edition, rv.record
               ORDER BY rv.rev DESC
           ) AS rn
    FROM snapshots AS s
    JOIN revisions AS rv ON rv.known_at <= s.known
),
selected AS (
    SELECT *
    FROM snap_rev
    WHERE rn = 1
      AND action IN ('publish', 'withdraw')
),
candidates AS (
    SELECT s.edition,
           r.region,
           cl.clause,
           MAX(sv.day_lo, s.day_lo) AS seg_lo,
           MIN(sv.day_hi, s.day_hi) AS seg_hi,
           sv.record, sv.rev, sv.known_at, sv.action, sv.wording,
           a.dist,
           p.rank AS role_rank
    FROM snapshots AS s
    CROSS JOIN regions AS r
    CROSS JOIN clauses AS cl
    JOIN selected AS sv
      ON sv.edition = s.edition
     AND sv.clause = cl.clause
    JOIN anc AS a
      ON a.region = r.region
     AND a.scope = sv.scope
    LEFT JOIN precedence AS p
      ON p.role = sv.role
    WHERE sv.day_lo < s.day_hi
      AND sv.day_hi > s.day_lo
),
bounds AS (
    SELECT s.edition, r.region, cl.clause, s.day_lo AS point
    FROM snapshots AS s
    CROSS JOIN regions AS r
    CROSS JOIN clauses AS cl
    UNION
    SELECT s.edition, r.region, cl.clause, s.day_hi AS point
    FROM snapshots AS s
    CROSS JOIN regions AS r
    CROSS JOIN clauses AS cl
    UNION
    SELECT edition, region, clause, seg_lo AS point
    FROM candidates
    UNION
    SELECT edition, region, clause, seg_hi AS point
    FROM candidates
),
intervals AS (
    SELECT edition, region, clause, point AS lo,
           LEAD(point) OVER (
               PARTITION BY edition, region, clause
               ORDER BY point
           ) AS hi
    FROM bounds
),
elementary AS (
    SELECT edition, region, clause, lo, hi
    FROM intervals
    WHERE hi IS NOT NULL
      AND lo < hi
),
ranked AS (
    SELECT e.edition, e.region, e.clause, e.lo, e.hi,
           c.record, c.rev, c.action, c.wording,
           c.role_rank, c.dist, c.known_at,
           ROW_NUMBER() OVER (
               PARTITION BY e.edition, e.region, e.clause, e.lo
               ORDER BY c.role_rank DESC,
                        c.dist ASC,
                        c.known_at DESC,
                        c.record ASC
           ) AS rn
    FROM elementary AS e
    LEFT JOIN candidates AS c
      ON c.edition = e.edition
     AND c.region = e.region
     AND c.clause = e.clause
     AND c.seg_lo <= e.lo
     AND e.lo < c.seg_hi
),
winners AS (
    SELECT edition, region, clause, lo, hi,
           CASE
               WHEN record IS NULL THEN 'missing'
               WHEN action = 'publish' THEN 'publish'
               WHEN action = 'withdraw' THEN 'withdraw'
           END AS mode,
           CASE WHEN action = 'publish' THEN wording ELSE NULL END AS wording,
           record AS source,
           rev AS source_rev
    FROM ranked
    WHERE rn = 1
),
marked AS (
    SELECT w.*,
           CASE
               WHEN ROW_NUMBER() OVER (
                        PARTITION BY edition, region, clause
                        ORDER BY lo
                    ) = 1 THEN 1
               WHEN mode IS NOT LAG(mode) OVER (
                        PARTITION BY edition, region, clause ORDER BY lo
                    ) THEN 1
               WHEN wording IS NOT LAG(wording) OVER (
                        PARTITION BY edition, region, clause ORDER BY lo
                    ) THEN 1
               WHEN source IS NOT LAG(source) OVER (
                        PARTITION BY edition, region, clause ORDER BY lo
                    ) THEN 1
               WHEN source_rev IS NOT LAG(source_rev) OVER (
                        PARTITION BY edition, region, clause ORDER BY lo
                    ) THEN 1
               ELSE 0
           END AS new_group
    FROM winners AS w
),
grouped AS (
    SELECT m.*,
           SUM(new_group) OVER (
               PARTITION BY edition, region, clause
               ORDER BY lo
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS grp
    FROM marked AS m
)
SELECT edition, region, clause,
       MIN(lo) AS lo,
       MAX(hi) AS hi,
       wording,
       source,
       source_rev,
       mode
FROM grouped
GROUP BY edition, region, clause, grp,
         mode, wording, source, source_rev
ORDER BY edition, region, clause, lo;
