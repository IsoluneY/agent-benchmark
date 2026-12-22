CREATE TABLE orders (order_id TEXT PRIMARY KEY, plant TEXT NOT NULL, sku TEXT NOT NULL,
                     effective_day INTEGER NOT NULL, units INTEGER NOT NULL);
CREATE TABLE recipe (parent TEXT NOT NULL, child TEXT NOT NULL, per_parent INTEGER NOT NULL,
                     since_day INTEGER NOT NULL, until_day INTEGER NOT NULL);
CREATE TABLE stock (plant TEXT NOT NULL, sku TEXT NOT NULL, lot TEXT NOT NULL,
                    status TEXT NOT NULL, units INTEGER NOT NULL);
