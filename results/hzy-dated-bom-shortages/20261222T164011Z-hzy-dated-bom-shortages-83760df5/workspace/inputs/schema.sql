CREATE TABLE orders(id TEXT PRIMARY KEY, plant TEXT, sku TEXT, day INTEGER, seen INTEGER, units INTEGER);
CREATE TABLE headers(recipe TEXT PRIMARY KEY, parent TEXT, scope TEXT, lo INTEGER, hi INTEGER, posted INTEGER, priority INTEGER, state TEXT);
CREATE TABLE lines(recipe TEXT, component TEXT, numerator INTEGER, denominator INTEGER, minimum INTEGER, line TEXT);
CREATE TABLE balances(plant TEXT, sku TEXT, lot TEXT, expiry INTEGER, units INTEGER, phase TEXT, posted INTEGER);
CREATE TABLE sku_levels(sku TEXT PRIMARY KEY, level INTEGER);
CREATE TABLE closes(snapshot TEXT PRIMARY KEY, known INTEGER, until_day INTEGER, need_expiry INTEGER);
