WITH
bounds AS (
    SELECT s.name AS snapshot,t.ticket,t.queue,t.opened AS lo,
           MIN(s.done,COALESCE(t.closed,s.done)) AS hi,s.known,t.budget
    FROM snapshots s JOIN tickets t ON t.opened<s.done
),
window_candidates AS (
    SELECT b.snapshot,b.ticket,w.id,w.lo,w.hi,w.published,w.rank,w.state,w.rate
    FROM bounds b JOIN work w ON w.queue=b.queue AND w.published<=b.known
),
signals_ranked AS (
    SELECT b.snapshot,p.*,COALESCE(p.hi,b.hi) AS finish,
           ROW_NUMBER() OVER (PARTITION BY b.snapshot,p.ticket,p.id ORDER BY p.rev DESC) AS r
    FROM bounds b JOIN pauses p ON p.ticket=b.ticket AND p.posted<=b.known
),
signals AS (
    SELECT * FROM signals_ranked WHERE r=1 AND state<>'void'
),
points AS (
    SELECT snapshot,ticket,lo AS point FROM bounds
    UNION SELECT snapshot,ticket,hi FROM bounds
    UNION SELECT b.snapshot,b.ticket,MAX(b.lo,w.lo) FROM bounds b JOIN window_candidates w USING(snapshot,ticket)
          WHERE w.lo<b.hi AND w.hi>b.lo
    UNION SELECT b.snapshot,b.ticket,MIN(b.hi,w.hi) FROM bounds b JOIN window_candidates w USING(snapshot,ticket)
          WHERE w.lo<b.hi AND w.hi>b.lo
    UNION SELECT b.snapshot,b.ticket,MAX(b.lo,p.lo) FROM bounds b JOIN signals p USING(snapshot,ticket)
          WHERE p.lo<b.hi AND p.finish>b.lo
    UNION SELECT b.snapshot,b.ticket,MIN(b.hi,p.finish) FROM bounds b JOIN signals p USING(snapshot,ticket)
          WHERE p.lo<b.hi AND p.finish>b.lo
),
spans AS (
    SELECT snapshot,ticket,point AS lo,LEAD(point) OVER (PARTITION BY snapshot,ticket ORDER BY point) AS hi FROM points
),
calendar_winner AS (
    SELECT a.*,w.state,w.rate,
      ROW_NUMBER() OVER (PARTITION BY a.snapshot,a.ticket,a.lo ORDER BY w.rank DESC,w.published DESC,w.id) AS pick
    FROM spans a JOIN window_candidates w ON (w.snapshot,w.ticket)=(a.snapshot,a.ticket) AND w.lo<=a.lo AND a.lo<w.hi
    WHERE a.hi>a.lo
),
signal_winner AS (
    SELECT a.snapshot,a.ticket,a.lo,a.hi,a.rate,p.state,
      ROW_NUMBER() OVER (PARTITION BY a.snapshot,a.ticket,a.lo ORDER BY p.strength DESC,(p.state='resume') DESC,p.id) AS pick
    FROM calendar_winner a LEFT JOIN signals p
      ON (p.snapshot,p.ticket)=(a.snapshot,a.ticket) AND p.lo<=a.lo AND a.lo<p.finish
    WHERE a.pick=1 AND a.state='open'
),
amounts AS (
    SELECT snapshot,ticket,lo,hi-lo AS business,
           CASE WHEN state='pause' THEN hi-lo ELSE 0 END AS paused,
           CASE WHEN state='pause' THEN 0 ELSE rate END AS rate
    FROM signal_winner WHERE pick=1
),
ledger AS (
    SELECT *,SUM(business*rate) OVER (PARTITION BY snapshot,ticket ORDER BY lo) AS cumulative
    FROM amounts
),
totals AS (
    SELECT l.snapshot,l.ticket,SUM(l.business) AS business,SUM(l.paused) AS paused,
      MAX(l.cumulative) AS charge_units,
      MIN(CASE WHEN l.cumulative>b.budget AND l.rate>0 THEN
          l.lo+MAX(0,b.budget-(l.cumulative-l.business*l.rate))/l.rate END) AS escalation_minute
    FROM ledger l JOIN bounds b USING(snapshot,ticket) GROUP BY l.snapshot,l.ticket
)
SELECT b.snapshot,b.ticket,COALESCE(t.business,0) AS business,COALESCE(t.paused,0) AS paused,
    COALESCE(t.charge_units,0) AS charge_units,MAX(0,COALESCE(t.charge_units,0)-b.budget) AS over_units,
    t.escalation_minute
FROM bounds b LEFT JOIN totals t USING(snapshot,ticket);
