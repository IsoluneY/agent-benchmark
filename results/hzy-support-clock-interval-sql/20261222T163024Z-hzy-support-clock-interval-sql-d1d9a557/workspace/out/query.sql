WITH
obs AS (
  SELECT
    s.name AS snapshot,
    s.known AS known,
    t.ticket AS ticket,
    t.queue AS queue,
    t.opened AS obs_start,
    CASE
      WHEN MIN(COALESCE(t.closed, s.done), s.done) > t.opened
        THEN MIN(COALESCE(t.closed, s.done), s.done)
      ELSE t.opened
    END AS obs_end,
    t.budget AS budget
  FROM snapshots AS s
  JOIN tickets AS t
    ON t.opened < s.done
),
pause_latest AS (
  SELECT
    o.snapshot AS snapshot,
    p.ticket AS ticket,
    p.id AS id,
    p.rev AS rev,
    p.lo AS lo,
    p.hi AS hi,
    p.strength AS strength,
    p.state AS state,
    ROW_NUMBER() OVER (
      PARTITION BY o.snapshot, p.ticket, p.id
      ORDER BY p.rev DESC, p.posted DESC, p.rowid DESC
    ) AS rn
  FROM obs AS o
  JOIN snapshots AS s
    ON s.name = o.snapshot
  JOIN pauses AS p
    ON p.ticket = o.ticket
   AND p.posted <= s.known
),
pause_valid AS (
  SELECT snapshot, ticket, id, lo, hi, strength, state
  FROM pause_latest
  WHERE rn = 1
    AND state <> 'void'
),
points AS (
  SELECT snapshot, ticket, obs_start AS point FROM obs
  UNION
  SELECT snapshot, ticket, obs_end AS point FROM obs
  UNION
  SELECT
    o.snapshot,
    o.ticket,
    CASE
      WHEN w.lo < o.obs_start THEN o.obs_start
      WHEN w.lo > o.obs_end THEN o.obs_end
      ELSE w.lo
    END AS point
  FROM obs AS o
  JOIN work AS w
    ON w.queue = o.queue
   AND w.published <= o.known
  UNION
  SELECT
    o.snapshot,
    o.ticket,
    CASE
      WHEN COALESCE(w.hi, o.obs_end) < o.obs_start THEN o.obs_start
      WHEN COALESCE(w.hi, o.obs_end) > o.obs_end THEN o.obs_end
      ELSE COALESCE(w.hi, o.obs_end)
    END AS point
  FROM obs AS o
  JOIN work AS w
    ON w.queue = o.queue
   AND w.published <= o.known
  UNION
  SELECT
    o.snapshot,
    o.ticket,
    CASE
      WHEN p.lo < o.obs_start THEN o.obs_start
      WHEN p.lo > o.obs_end THEN o.obs_end
      ELSE p.lo
    END AS point
  FROM obs AS o
  JOIN pause_valid AS p
    ON p.snapshot = o.snapshot
   AND p.ticket = o.ticket
  UNION
  SELECT
    o.snapshot,
    o.ticket,
    CASE
      WHEN COALESCE(p.hi, o.obs_end) < o.obs_start THEN o.obs_start
      WHEN COALESCE(p.hi, o.obs_end) > o.obs_end THEN o.obs_end
      ELSE COALESCE(p.hi, o.obs_end)
    END AS point
  FROM obs AS o
  JOIN pause_valid AS p
    ON p.snapshot = o.snapshot
   AND p.ticket = o.ticket
),
segments AS (
  SELECT snapshot, ticket, point AS seg_start, next_point AS seg_end
  FROM (
    SELECT
      snapshot,
      ticket,
      point,
      LEAD(point) OVER (PARTITION BY snapshot, ticket ORDER BY point) AS next_point
    FROM points
  )
  WHERE next_point IS NOT NULL
    AND point < next_point
),
seg_calc AS (
  SELECT
    seg.snapshot AS snapshot,
    seg.ticket AS ticket,
    seg.seg_start AS seg_start,
    seg.seg_end AS seg_end,
    seg.seg_end - seg.seg_start AS dur,
    o.budget AS budget,
    CASE WHEN cw.state = 'open' THEN 1 ELSE 0 END AS is_business,
    CASE WHEN cw.state = 'open' AND pw.state = 'pause' THEN 1 ELSE 0 END AS is_paused,
    CASE
      WHEN cw.state = 'open' AND (pw.state IS NULL OR pw.state <> 'pause')
        THEN cw.rate
      ELSE 0
    END AS billed_rate
  FROM segments AS seg
  JOIN obs AS o
    ON o.snapshot = seg.snapshot
   AND o.ticket = seg.ticket
  LEFT JOIN work AS cw
    ON cw.id = (
      SELECT w.id
      FROM work AS w
      WHERE w.queue = o.queue
        AND w.published <= o.known
        AND w.lo <= seg.seg_start
        AND (w.hi IS NULL OR w.hi > seg.seg_start)
      ORDER BY w.rank DESC, w.published DESC, w.id ASC
      LIMIT 1
    )
  LEFT JOIN pause_valid AS pw
    ON pw.snapshot = seg.snapshot
   AND pw.ticket = seg.ticket
   AND pw.id = (
      SELECT p.id
      FROM pause_valid AS p
      WHERE p.snapshot = seg.snapshot
        AND p.ticket = seg.ticket
        AND p.lo <= seg.seg_start
        AND (p.hi IS NULL OR p.hi > seg.seg_start)
      ORDER BY
        p.strength DESC,
        CASE
          WHEN p.state = 'resume' THEN 0
          WHEN p.state = 'pause' THEN 1
          ELSE 2
        END ASC,
        p.id ASC
      LIMIT 1
    )
),
seg_charge AS (
  SELECT
    snapshot,
    ticket,
    seg_start,
    dur,
    budget,
    is_business,
    is_paused,
    billed_rate,
    dur * billed_rate AS seg_charge
  FROM seg_calc
),
running AS (
  SELECT
    snapshot,
    ticket,
    seg_start,
    dur,
    budget,
    is_business,
    is_paused,
    billed_rate,
    seg_charge,
    COALESCE(
      SUM(seg_charge) OVER (
        PARTITION BY snapshot, ticket
        ORDER BY seg_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
      ),
      0
    ) AS charge_before
  FROM seg_charge
),
agg AS (
  SELECT
    snapshot,
    ticket,
    SUM(dur * is_business) AS business,
    SUM(dur * is_paused) AS paused,
    SUM(seg_charge) AS charge_units,
    MIN(
      CASE
        WHEN billed_rate > 0
         AND charge_before <= budget
         AND charge_before + seg_charge > budget
          THEN seg_start + ((budget - charge_before) / billed_rate)
      END
    ) AS escalation_minute
  FROM running
  GROUP BY snapshot, ticket
)
SELECT
  o.snapshot AS snapshot,
  o.ticket AS ticket,
  COALESCE(a.business, 0) AS business,
  COALESCE(a.paused, 0) AS paused,
  COALESCE(a.charge_units, 0) AS charge_units,
  MAX(COALESCE(a.charge_units, 0) - o.budget, 0) AS over_units,
  a.escalation_minute AS escalation_minute
FROM obs AS o
LEFT JOIN agg AS a
  ON a.snapshot = o.snapshot
 AND a.ticket = o.ticket;
