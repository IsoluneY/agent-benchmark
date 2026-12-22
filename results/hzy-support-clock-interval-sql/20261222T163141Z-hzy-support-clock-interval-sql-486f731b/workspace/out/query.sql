WITH obs AS (
  SELECT
    s.name AS snapshot,
    s.known AS known,
    t.ticket AS ticket,
    t.queue AS queue,
    t.opened AS obs_lo,
    MIN(COALESCE(t.closed, s.done), s.done) AS obs_hi,
    t.budget AS budget
  FROM snapshots AS s
  JOIN tickets AS t
    ON t.opened < s.done
  WHERE MIN(COALESCE(t.closed, s.done), s.done) > t.opened
),
work_active AS (
  SELECT
    o.snapshot AS snapshot,
    o.ticket AS ticket,
    w.id AS id,
    MAX(w.lo, o.obs_lo) AS wlo,
    MIN(COALESCE(w.hi, o.obs_hi), o.obs_hi) AS whi,
    w.published AS published,
    w.rank AS rank,
    w.state AS state,
    w.rate AS rate
  FROM obs AS o
  JOIN work AS w
    ON w.queue = o.queue
   AND w.published <= o.known
  WHERE w.lo < o.obs_hi
    AND (w.hi IS NULL OR w.hi > o.obs_lo)
),
pause_ranked AS (
  SELECT
    o.snapshot AS snapshot,
    o.ticket AS ticket,
    o.obs_lo AS obs_lo,
    o.obs_hi AS obs_hi,
    p.id AS id,
    p.lo AS lo,
    p.hi AS hi,
    p.strength AS strength,
    p.state AS state,
    ROW_NUMBER() OVER (
      PARTITION BY o.snapshot, o.ticket, p.id
      ORDER BY p.rev DESC
    ) AS rn
  FROM obs AS o
  JOIN pauses AS p
    ON p.ticket = o.ticket
   AND p.posted <= o.known
),
pause_active AS (
  SELECT
    snapshot,
    ticket,
    id,
    MAX(lo, obs_lo) AS plo,
    MIN(COALESCE(hi, obs_hi), obs_hi) AS phi,
    strength,
    state
  FROM pause_ranked
  WHERE rn = 1
    AND state <> 'void'
    AND lo < obs_hi
    AND (hi IS NULL OR hi > obs_lo)
),
bounds AS (
  SELECT snapshot, ticket, obs_lo AS t FROM obs
  UNION
  SELECT snapshot, ticket, obs_hi AS t FROM obs
  UNION
  SELECT snapshot, ticket, wlo AS t FROM work_active
  UNION
  SELECT snapshot, ticket, whi AS t FROM work_active
  UNION
  SELECT snapshot, ticket, plo AS t FROM pause_active
  UNION
  SELECT snapshot, ticket, phi AS t FROM pause_active
),
segments AS (
  SELECT
    snapshot,
    ticket,
    t AS seg_lo,
    LEAD(t) OVER (PARTITION BY snapshot, ticket ORDER BY t) AS seg_hi
  FROM bounds
),
seg_work AS (
  SELECT
    s.snapshot AS snapshot,
    s.ticket AS ticket,
    s.seg_lo AS seg_lo,
    s.seg_hi AS seg_hi,
    w.state AS w_state,
    w.rate AS w_rate,
    ROW_NUMBER() OVER (
      PARTITION BY s.snapshot, s.ticket, s.seg_lo
      ORDER BY
        (w.id IS NULL),
        w.rank DESC,
        w.published DESC,
        w.id ASC
    ) AS rn
  FROM segments AS s
  LEFT JOIN work_active AS w
    ON w.snapshot = s.snapshot
   AND w.ticket = s.ticket
   AND w.wlo <= s.seg_lo
   AND s.seg_lo < w.whi
  WHERE s.seg_hi IS NOT NULL
),
seg_pause AS (
  SELECT
    s.snapshot AS snapshot,
    s.ticket AS ticket,
    s.seg_lo AS seg_lo,
    p.state AS p_state,
    ROW_NUMBER() OVER (
      PARTITION BY s.snapshot, s.ticket, s.seg_lo
      ORDER BY
        (p.id IS NULL),
        p.strength DESC,
        CASE p.state WHEN 'resume' THEN 0 WHEN 'pause' THEN 1 ELSE 2 END,
        p.id ASC
    ) AS rn
  FROM segments AS s
  LEFT JOIN pause_active AS p
    ON p.snapshot = s.snapshot
   AND p.ticket = s.ticket
   AND p.plo <= s.seg_lo
   AND s.seg_lo < p.phi
  WHERE s.seg_hi IS NOT NULL
),
seg_calc AS (
  SELECT
    sw.snapshot AS snapshot,
    sw.ticket AS ticket,
    sw.seg_lo AS seg_lo,
    sw.seg_hi AS seg_hi,
    CASE WHEN sw.w_state = 'open' THEN sw.seg_hi - sw.seg_lo ELSE 0 END AS business_len,
    CASE WHEN sw.w_state = 'open' AND sp.p_state = 'pause' THEN sw.seg_hi - sw.seg_lo ELSE 0 END AS paused_len,
    CASE WHEN sw.w_state = 'open' AND COALESCE(sp.p_state, '') <> 'pause'
         THEN (sw.seg_hi - sw.seg_lo) * sw.w_rate ELSE 0 END AS charge_units,
    sw.w_rate AS w_rate
  FROM seg_work AS sw
  JOIN seg_pause AS sp
    ON sp.snapshot = sw.snapshot
   AND sp.ticket = sw.ticket
   AND sp.seg_lo = sw.seg_lo
  WHERE sw.rn = 1
    AND sp.rn = 1
),
seg_cum AS (
  SELECT
    sc.*,
    SUM(sc.charge_units) OVER (
      PARTITION BY sc.snapshot, sc.ticket
      ORDER BY sc.seg_lo
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cum_after,
    SUM(sc.charge_units) OVER (
      PARTITION BY sc.snapshot, sc.ticket
      ORDER BY sc.seg_lo
      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS cum_before
  FROM seg_calc AS sc
),
seg_escalation AS (
  SELECT
    sc.snapshot AS snapshot,
    sc.ticket AS ticket,
    sc.seg_lo AS seg_lo,
    sc.seg_hi AS seg_hi,
    sc.business_len AS business_len,
    sc.paused_len AS paused_len,
    sc.charge_units AS charge_units,
    o.budget AS budget,
    CASE
      WHEN sc.charge_units > 0 AND sc.cum_after > o.budget THEN
        CASE
          WHEN COALESCE(sc.cum_before, 0) > o.budget THEN sc.seg_lo
          ELSE sc.seg_lo + ((o.budget - COALESCE(sc.cum_before, 0)) / sc.w_rate)
        END
      ELSE NULL
    END AS esc_minute
  FROM seg_cum AS sc
  JOIN obs AS o
    ON o.snapshot = sc.snapshot
   AND o.ticket = sc.ticket
)
SELECT
  snapshot,
  ticket,
  SUM(business_len) AS business,
  SUM(paused_len) AS paused,
  SUM(charge_units) AS charge_units,
  MAX(SUM(charge_units) - budget, 0) AS over_units,
  MIN(esc_minute) AS escalation_minute
FROM seg_escalation
GROUP BY snapshot, ticket
;
