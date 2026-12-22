WITH
base AS (
    SELECT s.name AS snapshot,
           t.ticket AS ticket,
           t.queue AS queue,
           t.budget AS budget,
           t.opened AS obs_lo,
           CASE
               WHEN t.closed IS NULL THEN s.done
               ELSE MIN(t.closed, s.done)
           END AS obs_hi,
           s.done AS done,
           s.known AS known
    FROM snapshots AS s
    JOIN tickets AS t
      ON t.opened < s.done
),
pause_ranked AS (
    SELECT b.snapshot AS snapshot,
           p.ticket AS ticket,
           p.id AS id,
           p.lo AS lo,
           p.hi AS hi,
           p.strength AS strength,
           p.state AS state,
           ROW_NUMBER() OVER (
               PARTITION BY b.snapshot, p.ticket, p.id
               ORDER BY p.rev DESC, p.posted DESC, p.rowid DESC
           ) AS rn
    FROM base AS b
    JOIN pauses AS p
      ON p.ticket = b.ticket
     AND p.posted <= b.known
),
pause_sig AS (
    SELECT snapshot, ticket, id, lo, hi, strength, state
    FROM pause_ranked
    WHERE rn = 1
      AND state <> 'void'
),
pause_clipped AS (
    SELECT b.snapshot AS snapshot,
           b.ticket AS ticket,
           ps.id AS id,
           MAX(ps.lo, b.obs_lo) AS lo,
           MIN(COALESCE(ps.hi, b.obs_hi), b.obs_hi) AS hi,
           ps.strength AS strength,
           ps.state AS state
    FROM base AS b
    JOIN pause_sig AS ps
      ON ps.snapshot = b.snapshot
     AND ps.ticket = b.ticket
    WHERE b.obs_hi > b.obs_lo
      AND MIN(COALESCE(ps.hi, b.obs_hi), b.obs_hi) > MAX(ps.lo, b.obs_lo)
),
cal_rec AS (
    SELECT b.snapshot AS snapshot,
           b.ticket AS ticket,
           w.id AS id,
           MAX(w.lo, b.obs_lo) AS lo,
           MIN(COALESCE(w.hi, b.obs_hi), b.obs_hi) AS hi,
           w.published AS published,
           w.rank AS rank,
           w.state AS state,
           w.rate AS rate
    FROM base AS b
    JOIN work AS w
      ON w.queue = b.queue
     AND w.published <= b.known
    WHERE b.obs_hi > b.obs_lo
      AND MIN(COALESCE(w.hi, b.obs_hi), b.obs_hi) > MAX(w.lo, b.obs_lo)
),
bounds AS (
    SELECT snapshot, ticket, obs_lo AS pt
    FROM base
    WHERE obs_hi > obs_lo
    UNION
    SELECT snapshot, ticket, obs_hi AS pt
    FROM base
    WHERE obs_hi > obs_lo
    UNION
    SELECT snapshot, ticket, lo AS pt
    FROM cal_rec
    UNION
    SELECT snapshot, ticket, hi AS pt
    FROM cal_rec
    UNION
    SELECT snapshot, ticket, lo AS pt
    FROM pause_clipped
    UNION
    SELECT snapshot, ticket, hi AS pt
    FROM pause_clipped
),
segments AS (
    SELECT snapshot,
           ticket,
           pt AS seg_lo,
           nxt AS seg_hi,
           nxt - pt AS mins
    FROM (
        SELECT snapshot,
               ticket,
               pt,
               LEAD(pt) OVER (
                   PARTITION BY snapshot, ticket
                   ORDER BY pt
               ) AS nxt
        FROM bounds
    )
    WHERE nxt IS NOT NULL
      AND nxt > pt
),
cal_ranked AS (
    SELECT seg.snapshot AS snapshot,
           seg.ticket AS ticket,
           seg.seg_lo AS seg_lo,
           seg.seg_hi AS seg_hi,
           seg.mins AS mins,
           cr.id AS id,
           cr.state AS state,
           cr.rate AS rate,
           ROW_NUMBER() OVER (
               PARTITION BY seg.snapshot, seg.ticket, seg.seg_lo
               ORDER BY cr.rank DESC, cr.published DESC, cr.id ASC
           ) AS rn
    FROM segments AS seg
    JOIN cal_rec AS cr
      ON cr.snapshot = seg.snapshot
     AND cr.ticket = seg.ticket
     AND cr.lo <= seg.seg_lo
     AND seg.seg_hi <= cr.hi
),
open_segments AS (
    SELECT snapshot, ticket, seg_lo, seg_hi, mins, rate
    FROM cal_ranked
    WHERE rn = 1
      AND state = 'open'
),
pause_winner_ranked AS (
    SELECT o.snapshot AS snapshot,
           o.ticket AS ticket,
           o.seg_lo AS seg_lo,
           o.seg_hi AS seg_hi,
           o.mins AS mins,
           o.rate AS rate,
           pc.id AS pause_id,
           pc.state AS pause_state,
           ROW_NUMBER() OVER (
               PARTITION BY o.snapshot, o.ticket, o.seg_lo
               ORDER BY pc.strength DESC,
                        CASE WHEN pc.state = 'resume' THEN 1 ELSE 0 END DESC,
                        pc.id ASC
           ) AS rn
    FROM open_segments AS o
    LEFT JOIN pause_clipped AS pc
      ON pc.snapshot = o.snapshot
     AND pc.ticket = o.ticket
     AND pc.lo <= o.seg_lo
     AND o.seg_hi <= pc.hi
),
biz_segments AS (
    SELECT snapshot,
           ticket,
           seg_lo,
           seg_hi,
           mins,
           rate,
           CASE
               WHEN pause_state = 'pause' THEN 1
               ELSE 0
           END AS is_paused
    FROM pause_winner_ranked
    WHERE rn = 1
),
charged AS (
    SELECT snapshot,
           ticket,
           seg_lo,
           mins,
           rate,
           mins * rate AS units
    FROM biz_segments
    WHERE is_paused = 0
      AND mins > 0
),
charged_cum AS (
    SELECT snapshot,
           ticket,
           seg_lo,
           mins,
           rate,
           units,
           COALESCE(
               SUM(units) OVER (
                   PARTITION BY snapshot, ticket
                   ORDER BY seg_lo
                   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
               ),
               0
           ) AS prior_units
    FROM charged
),
crossing_ranked AS (
    SELECT c.snapshot AS snapshot,
           c.ticket AS ticket,
           c.seg_lo AS seg_lo,
           c.prior_units AS prior_units,
           c.rate AS rate,
           c.seg_lo +
           CASE
               WHEN c.prior_units > b.budget THEN 0
               ELSE CAST((b.budget - c.prior_units) / c.rate AS INTEGER)
           END AS escalation_minute,
           ROW_NUMBER() OVER (
               PARTITION BY c.snapshot, c.ticket
               ORDER BY c.seg_lo
           ) AS rn
    FROM charged_cum AS c
    JOIN base AS b
      ON b.snapshot = c.snapshot
     AND b.ticket = c.ticket
    WHERE c.prior_units + c.units > b.budget
),
aggregated AS (
    SELECT snapshot,
           ticket,
           SUM(mins) AS business,
           SUM(CASE WHEN is_paused = 1 THEN mins ELSE 0 END) AS paused,
           SUM(CASE WHEN is_paused = 0 THEN mins * rate ELSE 0 END) AS charge_units
    FROM biz_segments
    GROUP BY snapshot, ticket
),
escalation AS (
    SELECT snapshot, ticket, escalation_minute
    FROM crossing_ranked
    WHERE rn = 1
)
SELECT b.snapshot AS snapshot,
       b.ticket AS ticket,
       COALESCE(a.business, 0) AS business,
       COALESCE(a.paused, 0) AS paused,
       COALESCE(a.charge_units, 0) AS charge_units,
       CASE
           WHEN COALESCE(a.charge_units, 0) - b.budget > 0
           THEN COALESCE(a.charge_units, 0) - b.budget
           ELSE 0
       END AS over_units,
       e.escalation_minute AS escalation_minute
FROM base AS b
LEFT JOIN aggregated AS a
  ON a.snapshot = b.snapshot
 AND a.ticket = b.ticket
LEFT JOIN escalation AS e
  ON e.snapshot = b.snapshot
 AND e.ticket = b.ticket;
