WITH
ticket_obs AS (
  SELECT
    s.name AS snapshot,
    s.known AS known,
    t.ticket AS ticket,
    t.queue AS queue,
    t.budget AS budget,
    t.opened AS obs_lo,
    CASE
      WHEN COALESCE(t.closed, s.done) < s.done THEN COALESCE(t.closed, s.done)
      ELSE s.done
    END AS obs_hi
  FROM snapshots s
  JOIN tickets t ON t.opened < s.done
),
obs_ranges AS (
  SELECT snapshot, queue, MIN(obs_lo) AS min_lo, MAX(obs_hi) AS max_hi
  FROM ticket_obs
  WHERE obs_lo < obs_hi
  GROUP BY snapshot, queue
),
cal_pts AS (
  SELECT snapshot, known, queue, obs_lo AS pt
  FROM ticket_obs
  WHERE obs_lo < obs_hi
  UNION
  SELECT snapshot, known, queue, obs_hi AS pt
  FROM ticket_obs
  WHERE obs_lo < obs_hi
  UNION
  SELECT s.name, s.known, w.queue, w.lo
  FROM snapshots s
  JOIN obs_ranges r ON r.snapshot = s.name
  JOIN work w
    ON w.queue = r.queue
   AND w.published <= s.known
   AND w.lo >= r.min_lo
   AND w.lo <= r.max_hi
  UNION
  SELECT s.name, s.known, w.queue, w.hi
  FROM snapshots s
  JOIN obs_ranges r ON r.snapshot = s.name
  JOIN work w
    ON w.queue = r.queue
   AND w.published <= s.known
   AND w.hi IS NOT NULL
   AND w.hi >= r.min_lo
   AND w.hi <= r.max_hi
),
cal_segments AS (
  SELECT
    snapshot,
    known,
    queue,
    pt AS seg_lo,
    LEAD(pt) OVER (PARTITION BY snapshot, queue ORDER BY pt) AS seg_hi
  FROM cal_pts
),
cal_open AS (
  SELECT
    cs.snapshot,
    cs.queue,
    cs.seg_lo,
    cs.seg_hi,
    w.rate
  FROM cal_segments cs
  JOIN work w
    ON w.id = (
      SELECT w2.id
      FROM work w2
      WHERE w2.queue = cs.queue
        AND w2.published <= cs.known
        AND w2.lo <= cs.seg_lo
        AND (w2.hi IS NULL OR w2.hi > cs.seg_lo)
      ORDER BY w2.rank DESC, w2.published DESC, w2.id ASC
      LIMIT 1
    )
  WHERE cs.seg_hi IS NOT NULL
    AND cs.seg_lo < cs.seg_hi
    AND w.state = 'open'
),
pause_ranked AS (
  SELECT
    o.snapshot,
    o.ticket,
    p.id,
    p.rev,
    p.posted,
    p.lo,
    p.hi,
    p.strength,
    p.state,
    ROW_NUMBER() OVER (
      PARTITION BY o.snapshot, o.ticket, p.id
      ORDER BY p.rev DESC, p.posted DESC
    ) AS rn
  FROM ticket_obs o
  JOIN pauses p
    ON p.ticket = o.ticket
   AND p.posted <= o.known
  WHERE o.obs_lo < o.obs_hi
),
pause_dedup AS (
  SELECT snapshot, ticket, id, lo, hi, strength, state
  FROM pause_ranked
  WHERE rn = 1
    AND state <> 'void'
),
p_cov_raw AS (
  SELECT
    o.snapshot,
    o.ticket,
    p.id,
    CASE WHEN p.lo < o.obs_lo THEN o.obs_lo ELSE p.lo END AS clo,
    CASE WHEN p.hi IS NULL OR p.hi > o.obs_hi THEN o.obs_hi ELSE p.hi END AS chi,
    p.strength,
    p.state
  FROM ticket_obs o
  JOIN pause_dedup p
    ON p.snapshot = o.snapshot
   AND p.ticket = o.ticket
  WHERE o.obs_lo < o.obs_hi
),
p_cov AS (
  SELECT snapshot, ticket, id, clo, chi, strength, state
  FROM p_cov_raw
  WHERE clo < chi
),
p_pts AS (
  SELECT snapshot, ticket, obs_lo AS pt
  FROM ticket_obs
  WHERE obs_lo < obs_hi
  UNION
  SELECT snapshot, ticket, obs_hi AS pt
  FROM ticket_obs
  WHERE obs_lo < obs_hi
  UNION
  SELECT snapshot, ticket, clo AS pt
  FROM p_cov
  UNION
  SELECT snapshot, ticket, chi AS pt
  FROM p_cov
),
p_segments AS (
  SELECT
    snapshot,
    ticket,
    pt AS seg_lo,
    LEAD(pt) OVER (PARTITION BY snapshot, ticket ORDER BY pt) AS seg_hi
  FROM p_pts
),
p_pause_segments AS (
  SELECT
    ps.snapshot,
    ps.ticket,
    ps.seg_lo,
    ps.seg_hi,
    CASE
      WHEN (
        SELECT pc.state
        FROM p_cov pc
        WHERE pc.snapshot = ps.snapshot
          AND pc.ticket = ps.ticket
          AND pc.clo <= ps.seg_lo
          AND pc.chi > ps.seg_lo
        ORDER BY
          pc.strength DESC,
          CASE WHEN pc.state = 'resume' THEN 0
               WHEN pc.state = 'pause' THEN 1
               ELSE 2 END ASC,
          pc.id ASC
        LIMIT 1
      ) = 'pause' THEN 1
      ELSE 0
    END AS paused
  FROM p_segments ps
  WHERE ps.seg_hi IS NOT NULL
    AND ps.seg_lo < ps.seg_hi
),
business_segments AS (
  SELECT
    o.snapshot,
    o.ticket,
    o.budget,
    CASE WHEN c.seg_lo < o.obs_lo THEN o.obs_lo ELSE c.seg_lo END AS blo,
    CASE WHEN c.seg_hi > o.obs_hi THEN o.obs_hi ELSE c.seg_hi END AS bhi,
    c.rate
  FROM cal_open c
  JOIN ticket_obs o
    ON o.snapshot = c.snapshot
   AND o.queue = c.queue
  WHERE o.obs_lo < o.obs_hi
    AND c.seg_lo < o.obs_hi
    AND c.seg_hi > o.obs_lo
),
pieces AS (
  SELECT
    b.snapshot,
    b.ticket,
    b.budget,
    CASE WHEN b.blo > p.seg_lo THEN b.blo ELSE p.seg_lo END AS lo,
    CASE WHEN b.bhi < p.seg_hi THEN b.bhi ELSE p.seg_hi END AS hi,
    b.rate,
    p.paused
  FROM business_segments b
  JOIN p_pause_segments p
    ON p.snapshot = b.snapshot
   AND p.ticket = b.ticket
  WHERE p.seg_lo < b.bhi
    AND p.seg_hi > b.blo
),
ticket_piece_stats AS (
  SELECT
    snapshot,
    ticket,
    SUM(hi - lo) AS business,
    SUM(CASE WHEN paused = 1 THEN hi - lo ELSE 0 END) AS paused,
    SUM(CASE WHEN paused = 0 THEN (hi - lo) * rate ELSE 0 END) AS charge_units
  FROM pieces
  GROUP BY snapshot, ticket
),
piece_cum AS (
  SELECT
    snapshot,
    ticket,
    budget,
    lo,
    hi,
    rate,
    paused,
    COALESCE(
      SUM(CASE WHEN paused = 0 THEN (hi - lo) * rate ELSE 0 END)
        OVER (
          PARTITION BY snapshot, ticket
          ORDER BY lo
          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ),
      0
    ) AS cum_before
  FROM pieces
),
escalations AS (
  SELECT
    snapshot,
    ticket,
    MIN(
      CASE
        WHEN paused = 0
         AND rate > 0
         AND cum_before + (hi - lo) * rate > budget
        THEN CASE
          WHEN cum_before > budget THEN lo
          ELSE lo + CAST((budget - cum_before) / rate AS INTEGER)
        END
      END
    ) AS escalation_minute
  FROM piece_cum
  GROUP BY snapshot, ticket
)
SELECT
  o.snapshot AS snapshot,
  o.ticket AS ticket,
  COALESCE(ts.business, 0) AS business,
  COALESCE(ts.paused, 0) AS paused,
  COALESCE(ts.charge_units, 0) AS charge_units,
  CASE
    WHEN COALESCE(ts.charge_units, 0) > o.budget
      THEN COALESCE(ts.charge_units, 0) - o.budget
    ELSE 0
  END AS over_units,
  e.escalation_minute AS escalation_minute
FROM ticket_obs o
LEFT JOIN ticket_piece_stats ts
  ON ts.snapshot = o.snapshot
 AND ts.ticket = o.ticket
LEFT JOIN escalations e
  ON e.snapshot = o.snapshot
 AND e.ticket = o.ticket;
