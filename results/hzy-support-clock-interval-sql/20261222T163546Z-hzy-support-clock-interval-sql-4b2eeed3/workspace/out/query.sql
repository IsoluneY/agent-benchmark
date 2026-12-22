WITH
obs_valid AS (
  SELECT
    sn.name AS snapshot,
    sn.done,
    sn.known,
    t.ticket,
    t.queue,
    t.budget,
    t.opened AS s,
    MIN(COALESCE(t.closed, sn.done), sn.done) AS e
  FROM snapshots sn
  JOIN tickets t ON t.opened < sn.done
  WHERE MIN(COALESCE(t.closed, sn.done), sn.done) > t.opened
),
cp_ranked AS (
  SELECT
    p.*,
    sn.name AS snapshot,
    ROW_NUMBER() OVER (
      PARTITION BY sn.name, p.ticket, p.id
      ORDER BY p.rev DESC
    ) AS rn
  FROM snapshots sn
  JOIN pauses p ON p.posted <= sn.known
),
cp AS (
  SELECT *
  FROM cp_ranked
  WHERE rn = 1 AND state <> 'void'
),
points AS (
  SELECT snapshot, ticket, s AS pt FROM obs_valid
  UNION
  SELECT snapshot, ticket, e FROM obs_valid
  UNION
  SELECT o.snapshot, o.ticket, w.lo
  FROM obs_valid o
  JOIN work w ON w.queue = o.queue AND w.published <= o.known
  WHERE w.lo > o.s AND w.lo < o.e
  UNION
  SELECT o.snapshot, o.ticket, w.hi
  FROM obs_valid o
  JOIN work w ON w.queue = o.queue AND w.published <= o.known
  WHERE w.hi IS NOT NULL AND w.hi > o.s AND w.hi < o.e
  UNION
  SELECT o.snapshot, o.ticket, p.lo
  FROM obs_valid o
  JOIN cp p ON p.snapshot = o.snapshot AND p.ticket = o.ticket
  WHERE p.lo > o.s AND p.lo < o.e
  UNION
  SELECT o.snapshot, o.ticket, p.hi
  FROM obs_valid o
  JOIN cp p ON p.snapshot = o.snapshot AND p.ticket = o.ticket
  WHERE p.hi IS NOT NULL AND p.hi > o.s AND p.hi < o.e
),
seg_intervals AS (
  SELECT snapshot, ticket, pt AS a, lead_pt AS b
  FROM (
    SELECT
      snapshot,
      ticket,
      pt,
      LEAD(pt) OVER (PARTITION BY snapshot, ticket ORDER BY pt) AS lead_pt
    FROM points
  )
  WHERE lead_pt IS NOT NULL AND lead_pt > pt
),
seg_base AS (
  SELECT
    si.snapshot,
    si.ticket,
    si.a,
    si.b,
    o.queue,
    o.known,
    o.budget
  FROM seg_intervals si
  JOIN obs_valid o
    ON o.snapshot = si.snapshot AND o.ticket = si.ticket
),
seg_eval AS (
  SELECT
    sb.snapshot,
    sb.ticket,
    sb.a,
    sb.b,
    sb.budget,
    (
      SELECT w.state
      FROM work w
      WHERE w.queue = sb.queue
        AND w.published <= sb.known
        AND w.lo <= sb.a
        AND (w.hi IS NULL OR sb.a < w.hi)
      ORDER BY w.rank DESC, w.published DESC, w.id ASC
      LIMIT 1
    ) AS w_state,
    (
      SELECT w.rate
      FROM work w
      WHERE w.queue = sb.queue
        AND w.published <= sb.known
        AND w.lo <= sb.a
        AND (w.hi IS NULL OR sb.a < w.hi)
      ORDER BY w.rank DESC, w.published DESC, w.id ASC
      LIMIT 1
    ) AS w_rate,
    (
      SELECT p.state
      FROM cp p
      WHERE p.snapshot = sb.snapshot
        AND p.ticket = sb.ticket
        AND p.lo <= sb.a
        AND (p.hi IS NULL OR sb.a < p.hi)
      ORDER BY
        p.strength DESC,
        CASE WHEN p.state = 'resume' THEN 0 ELSE 1 END ASC,
        p.id ASC
      LIMIT 1
    ) AS p_state
  FROM seg_base sb
),
seg_metrics AS (
  SELECT
    snapshot,
    ticket,
    budget,
    a,
    b,
    CASE WHEN w_state = 'open' THEN b - a ELSE 0 END AS business,
    CASE
      WHEN w_state = 'open' AND p_state = 'pause' THEN b - a
      ELSE 0
    END AS paused,
    CASE
      WHEN w_state = 'open' AND (p_state IS NULL OR p_state <> 'pause')
        THEN (b - a) * w_rate
      ELSE 0
    END AS charge_seg,
    CASE
      WHEN w_state = 'open' AND (p_state IS NULL OR p_state <> 'pause')
        THEN w_rate
      ELSE 0
    END AS rate
  FROM seg_eval
),
agg AS (
  SELECT
    snapshot,
    ticket,
    budget,
    SUM(business) AS business,
    SUM(paused) AS paused,
    SUM(charge_seg) AS charge_units
  FROM seg_metrics
  GROUP BY snapshot, ticket, budget
),
charged AS (
  SELECT
    snapshot,
    ticket,
    budget,
    a,
    rate,
    charge_seg,
    COALESCE(
      SUM(charge_seg) OVER (
        PARTITION BY snapshot, ticket
        ORDER BY a
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
      ),
      0
    ) AS cum_before
  FROM seg_metrics
),
first_cross AS (
  SELECT
    snapshot,
    ticket,
    budget,
    a,
    rate,
    cum_before,
    ROW_NUMBER() OVER (
      PARTITION BY snapshot, ticket
      ORDER BY a
    ) AS rn
  FROM charged
  WHERE charge_seg > 0
    AND cum_before + charge_seg > budget
),
esc AS (
  SELECT
    snapshot,
    ticket,
    a + MAX(
      1,
      CAST((budget - cum_before) / rate AS INTEGER) + 1
    ) - 1 AS escalation_minute
  FROM first_cross
  WHERE rn = 1
)
SELECT
  a.snapshot,
  a.ticket,
  a.business,
  a.paused,
  a.charge_units,
  MAX(a.charge_units - a.budget, 0) AS over_units,
  e.escalation_minute
FROM agg a
LEFT JOIN esc e
  ON e.snapshot = a.snapshot AND e.ticket = a.ticket;
