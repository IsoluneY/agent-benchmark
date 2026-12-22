WITH RECURSIVE
cfg AS (
  SELECT known_at AS k FROM settings
),
base AS (
  SELECT
    t.ticket,
    t.queue,
    t.opened,
    CASE
      WHEN t.closed IS NULL OR t.closed > c.k THEN c.k
      ELSE t.closed
    END AS obs_end,
    tg.minute_budget AS minute_budget
  FROM tickets t
  CROSS JOIN cfg c
  JOIN targets tg ON tg.queue = t.queue
  WHERE t.opened < c.k
),
latest_pauses AS (
  SELECT pause_id, ticket, first, last, state, revision
  FROM (
    SELECT
      p.pause_id,
      p.ticket,
      p.first,
      p.last,
      p.state,
      p.revision,
      ROW_NUMBER() OVER (
        PARTITION BY p.pause_id
        ORDER BY p.revision DESC
      ) AS rn
    FROM pauses p
    CROSS JOIN cfg c
    WHERE p.posted <= c.k
  )
  WHERE rn = 1 AND state = 'pause'
),
cal_pieces AS (
  SELECT
    b.ticket,
    MAX(c.first, b.opened) AS s,
    MIN(c.last, b.obs_end) AS e
  FROM base b
  JOIN calendar c ON c.queue = b.queue
),
pause_pieces AS (
  SELECT
    b.ticket,
    MAX(p.first, b.opened) AS s,
    MIN(
      CASE WHEN p.last IS NULL THEN b.obs_end ELSE p.last END,
      b.obs_end
    ) AS e
  FROM base b
  JOIN latest_pauses p ON p.ticket = b.ticket
),
all_events AS (
  SELECT ticket, s AS t, 1 AS dc, 0 AS dp
  FROM cal_pieces
  WHERE s < e
  UNION ALL
  SELECT ticket, e AS t, -1 AS dc, 0 AS dp
  FROM cal_pieces
  WHERE s < e
  UNION ALL
  SELECT ticket, s AS t, 0 AS dc, 1 AS dp
  FROM pause_pieces
  WHERE s < e
  UNION ALL
  SELECT ticket, e AS t, 0 AS dc, -1 AS dp
  FROM pause_pieces
  WHERE s < e
),
event_agg AS (
  SELECT
    ticket,
    t,
    SUM(dc) AS dc,
    SUM(dp) AS dp
  FROM all_events
  GROUP BY ticket, t
),
ordered_events AS (
  SELECT
    ticket,
    t,
    dc,
    dp,
    ROW_NUMBER() OVER (PARTITION BY ticket ORDER BY t) AS rn,
    COUNT(*) OVER (PARTITION BY ticket) AS last_rn
  FROM event_agg
),
sweep AS (
  SELECT
    ticket,
    rn,
    last_rn,
    t AS prev_t,
    dc AS cal_active,
    dp AS pause_active,
    0 AS business,
    0 AS paused
  FROM ordered_events
  WHERE rn = 1

  UNION ALL

  SELECT
    e.ticket,
    e.rn,
    e.last_rn,
    e.t AS prev_t,
    s.cal_active + e.dc AS cal_active,
    s.pause_active + e.dp AS pause_active,
    s.business +
      CASE WHEN s.cal_active > 0 THEN e.t - s.prev_t ELSE 0 END AS business,
    s.paused +
      CASE
        WHEN s.cal_active > 0 AND s.pause_active > 0
        THEN e.t - s.prev_t
        ELSE 0
      END AS paused
  FROM sweep s
  JOIN ordered_events e
    ON e.ticket = s.ticket
   AND e.rn = s.rn + 1
),
metrics AS (
  SELECT
    ticket,
    business,
    paused
  FROM sweep
  WHERE rn = last_rn
)
SELECT
  b.ticket AS ticket,
  COALESCE(m.business, 0) AS business_minutes,
  COALESCE(m.paused, 0) AS paused_minutes,
  COALESCE(m.business, 0) - COALESCE(m.paused, 0) AS eligible_minutes,
  MAX(0,
    COALESCE(m.business, 0) - COALESCE(m.paused, 0) - b.minute_budget
  ) AS over_minutes
FROM base b
LEFT JOIN metrics m ON m.ticket = b.ticket
ORDER BY b.ticket;
