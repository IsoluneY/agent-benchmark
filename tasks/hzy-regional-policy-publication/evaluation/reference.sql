WITH RECURSIVE
ancestry(region,scope,depth) AS (
    SELECT region,region,0 FROM regions
    UNION ALL
    SELECT a.region,r.parent,a.depth+1
    FROM ancestry a JOIN regions r ON r.region=a.scope WHERE r.parent IS NOT NULL
),
latest AS (
    SELECT s.edition,r.*,
           ROW_NUMBER() OVER (PARTITION BY s.edition,r.record ORDER BY r.rev DESC) AS rev_order
    FROM snapshots s JOIN revisions r ON r.known_at<=s.known
),
active AS (
    SELECT edition,record,rev,scope,clause,known_at,day_lo,day_hi,rank,action,wording
    FROM latest JOIN precedence USING(role)
    WHERE rev_order=1 AND action IN ('publish','withdraw')
),
grid AS (
    SELECT s.edition,r.region,c.clause,s.day_lo AS lo,s.day_hi AS hi
    FROM snapshots s CROSS JOIN regions r CROSS JOIN clauses c
),
covers AS (
    SELECT g.edition,g.region,g.clause,MAX(g.lo,d.day_lo) AS lo,MIN(g.hi,d.day_hi) AS hi,
           d.record,d.rev,d.known_at,d.rank,a.depth,d.action,d.wording
    FROM grid g JOIN ancestry a USING(region)
    JOIN active d ON d.edition=g.edition AND d.clause=g.clause AND d.scope=a.scope
      AND d.day_lo<g.hi AND g.lo<d.day_hi
),
bounds AS (
    SELECT edition,region,clause,lo AS point FROM grid
    UNION SELECT edition,region,clause,hi FROM grid
    UNION SELECT edition,region,clause,lo FROM covers
    UNION SELECT edition,region,clause,hi FROM covers
),
intervals AS (
    SELECT edition,region,clause,point AS lo,
           LEAD(point) OVER (PARTITION BY edition,region,clause ORDER BY point) AS hi
    FROM bounds
),
ranked AS (
    SELECT g.*,c.wording,c.record AS source,c.rev AS source_rev,COALESCE(c.action,'missing') AS mode,
           ROW_NUMBER() OVER (PARTITION BY g.edition,g.region,g.clause,g.lo
             ORDER BY c.rank DESC,c.depth,c.known_at DESC,c.record) AS pick
    FROM intervals g LEFT JOIN covers c ON (c.edition,c.region,c.clause)=(g.edition,g.region,g.clause)
     AND c.lo<=g.lo AND g.lo<c.hi
    WHERE g.hi IS NOT NULL
),
effective AS (
    SELECT edition,region,clause,lo,hi,
           CASE WHEN mode='publish' THEN wording END AS wording,source,source_rev,mode
    FROM ranked WHERE pick=1
),
changes AS (
    SELECT *,
           CASE WHEN lo=LAG(hi) OVER span AND source IS LAG(source) OVER span
                     AND source_rev IS LAG(source_rev) OVER span
                     AND mode=LAG(mode) OVER span AND wording IS LAG(wording) OVER span
                THEN 0 ELSE 1 END AS split
    FROM effective
    WINDOW span AS (PARTITION BY edition,region,clause ORDER BY lo)
),
merged AS (
    SELECT *,SUM(split) OVER (PARTITION BY edition,region,clause ORDER BY lo) AS group_id
    FROM changes
)
SELECT edition,region,clause,MIN(lo) AS lo,MAX(hi) AS hi,wording,source,source_rev,mode
FROM merged GROUP BY edition,region,clause,wording,source,source_rev,mode,group_id;
