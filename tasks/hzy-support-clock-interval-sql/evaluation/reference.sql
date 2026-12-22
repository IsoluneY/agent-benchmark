WITH bounds AS (
    SELECT ticket, queue, opened AS lo, MIN(COALESCE(closed, known_at), known_at) AS hi, known_at
    FROM tickets CROSS JOIN settings
    WHERE opened < known_at
),
ranked AS (
    SELECT p.*, ROW_NUMBER() OVER (PARTITION BY pause_id ORDER BY revision DESC) AS rnk
    FROM pauses p CROSS JOIN settings WHERE posted <= known_at
),
pause_window AS (
    SELECT p.ticket, p.first AS lo, COALESCE(p.last,b.hi) AS hi
    FROM ranked p JOIN bounds b ON b.ticket = p.ticket
    WHERE p.rnk = 1 AND p.state = 'pause'
),
endpoints AS (
    SELECT ticket, lo AS point FROM bounds UNION SELECT ticket, hi FROM bounds
    UNION SELECT b.ticket, MAX(b.lo,c.first) FROM bounds b JOIN calendar c ON c.queue=b.queue
          WHERE c.first < b.hi AND c.last > b.lo
    UNION SELECT b.ticket, MIN(b.hi,c.last) FROM bounds b JOIN calendar c ON c.queue=b.queue
          WHERE c.first < b.hi AND c.last > b.lo
    UNION SELECT b.ticket, MAX(b.lo,p.lo) FROM bounds b JOIN pause_window p ON p.ticket=b.ticket
          WHERE p.lo < b.hi AND p.hi > b.lo
    UNION SELECT b.ticket, MIN(b.hi,p.hi) FROM bounds b JOIN pause_window p ON p.ticket=b.ticket
          WHERE p.lo < b.hi AND p.hi > b.lo
),
segments AS (
    SELECT ticket, point AS lo, LEAD(point) OVER (PARTITION BY ticket ORDER BY point) AS hi
    FROM endpoints
),
business_segments AS (
    SELECT s.ticket, s.hi - s.lo AS minutes,
           EXISTS (SELECT 1 FROM pause_window p
                   WHERE p.ticket=s.ticket AND p.lo <= s.lo AND s.lo < p.hi) AS paused
    FROM segments s JOIN bounds b USING (ticket)
    WHERE s.hi > s.lo AND EXISTS (SELECT 1 FROM calendar c
              WHERE c.queue=b.queue AND c.first <= s.lo AND s.lo < c.last)
),
totals AS (
    SELECT ticket, SUM(minutes) AS business_minutes, SUM(minutes * paused) AS paused_minutes
    FROM business_segments GROUP BY ticket
),
report AS (
    SELECT b.ticket, COALESCE(t.business_minutes,0) AS business_minutes,
           COALESCE(t.paused_minutes,0) AS paused_minutes, q.minute_budget
    FROM bounds b LEFT JOIN totals t USING (ticket) JOIN targets q USING (queue)
)
SELECT ticket, business_minutes, paused_minutes,
       business_minutes - paused_minutes AS eligible_minutes,
       MAX(business_minutes - paused_minutes - minute_budget, 0) AS over_minutes
FROM report;
