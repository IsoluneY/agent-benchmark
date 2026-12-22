WITH RECURSIVE
seeds AS (
    SELECT c.snapshot,c.known,o.id,o.plant,o.sku,o.day,o.units
    FROM closes c JOIN orders o ON o.seen<=c.known AND o.day<c.until_day
),
sku_catalog AS (SELECT sku FROM seeds UNION SELECT component FROM lines),
keys AS (
    SELECT DISTINCT s.snapshot,s.plant,s.day,s.known,c.sku
    FROM seeds s CROSS JOIN sku_catalog c
),
ranked AS (
    SELECT k.snapshot,k.plant,k.day,k.sku,h.recipe,h.state,
           ROW_NUMBER() OVER (
             PARTITION BY k.snapshot,k.plant,k.day,k.sku
             ORDER BY (h.scope=k.plant) DESC,h.priority DESC,h.posted DESC,h.recipe
           ) AS choice
    FROM keys k JOIN headers h ON h.parent=k.sku AND h.scope IN (k.plant,'*')
        AND h.lo<=k.day AND k.day<h.hi AND h.posted<=k.known
),
routes AS (
    SELECT r.snapshot,r.plant,r.day,r.sku,l.component,l.numerator,l.denominator,l.minimum
    FROM ranked r JOIN lines l ON l.recipe=r.recipe
    WHERE r.choice=1 AND r.state='released'
),
expanded(snapshot,id,plant,sku,day,units) AS (
    SELECT snapshot,id,plant,sku,day,units FROM seeds
    UNION ALL
    SELECT x.snapshot,x.id,x.plant,r.component,x.day,
           MAX(r.minimum,(x.units*r.numerator+r.denominator-1)/r.denominator)
    FROM expanded x JOIN routes r
      ON (r.snapshot,r.plant,r.sku,r.day)=(x.snapshot,x.plant,x.sku,x.day)
),
need AS (
    SELECT x.snapshot,x.plant,x.sku,SUM(x.units) AS required,COUNT(DISTINCT x.id) AS origins
    FROM expanded x WHERE NOT EXISTS (
      SELECT 1 FROM routes r WHERE (r.snapshot,r.plant,r.sku,r.day)=(x.snapshot,x.plant,x.sku,x.day)
    ) GROUP BY x.snapshot,x.plant,x.sku
),
free_stock AS (
    SELECT c.snapshot,b.plant,b.sku,SUM(b.units) AS free
    FROM closes c JOIN balances b ON b.expiry>=c.need_expiry AND b.posted<=c.known AND b.phase='free'
    GROUP BY c.snapshot,b.plant,b.sku
)
SELECT n.snapshot,n.plant,n.sku,n.required,COALESCE(f.free,0) AS free,
       MAX(n.required-COALESCE(f.free,0),0) AS short,n.origins
FROM need n LEFT JOIN free_stock f USING(snapshot,plant,sku);
