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
levels AS (
    SELECT level,DENSE_RANK() OVER (ORDER BY level) AS step FROM (SELECT DISTINCT level FROM sku_levels)
),
process(snapshot,id,plant,day,step,frontier) AS (
    SELECT snapshot,id,plant,day,1,json_object(json_array(sku,units),1) FROM seeds
    UNION ALL
    SELECT p.snapshot,p.id,p.plant,p.day,p.step+1,(
        SELECT json_group_object(state,multiplicity)
        FROM (
             SELECT json_array(COALESCE(r.component,json_extract(j.key,'$[0]')),
                        CASE WHEN r.component IS NULL THEN json_extract(j.key,'$[1]')
                             ELSE MAX(r.minimum,(json_extract(j.key,'$[1]')*r.numerator+r.denominator-1)/r.denominator)
                        END) AS state,
                    SUM(j.value) AS multiplicity
             FROM json_each(p.frontier) j
             LEFT JOIN sku_levels k ON k.sku=json_extract(j.key,'$[0]')
             LEFT JOIN routes r ON (r.snapshot,r.plant,r.day,r.sku) =
                  (p.snapshot,p.plant,p.day,k.sku) AND k.level=l.level
             GROUP BY state
        )
    )
    FROM process p JOIN levels l ON l.step=p.step
),
need AS (
    SELECT p.snapshot,p.plant,json_extract(j.key,'$[0]') AS sku,
           SUM(json_extract(j.key,'$[1]')*j.value) AS required,COUNT(DISTINCT p.id) AS origins
    FROM process p CROSS JOIN json_each(p.frontier) j
    WHERE p.step > (SELECT COALESCE(MAX(step),0) FROM levels)
    GROUP BY p.snapshot,p.plant,sku
),
free_stock AS (
    SELECT c.snapshot,b.plant,b.sku,SUM(b.units) AS free
    FROM closes c JOIN balances b ON b.expiry>=c.need_expiry AND b.posted<=c.known AND b.phase='free'
    GROUP BY c.snapshot,b.plant,b.sku
)
SELECT n.snapshot,n.plant,n.sku,n.required,COALESCE(f.free,0) AS free,
       MAX(n.required-COALESCE(f.free,0),0) AS short,n.origins
FROM need n LEFT JOIN free_stock f USING(snapshot,plant,sku);
