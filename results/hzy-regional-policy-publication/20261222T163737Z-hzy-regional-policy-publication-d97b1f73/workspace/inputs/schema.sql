CREATE TABLE snapshots (edition TEXT PRIMARY KEY, known INTEGER, day_lo INTEGER, day_hi INTEGER);
CREATE TABLE regions (region TEXT PRIMARY KEY, parent TEXT);
CREATE TABLE clauses (clause TEXT PRIMARY KEY);
CREATE TABLE revisions (record TEXT, rev INTEGER, scope TEXT, clause TEXT, known_at INTEGER,
                        day_lo INTEGER, day_hi INTEGER, role TEXT, action TEXT, wording TEXT);
CREATE TABLE precedence (role TEXT PRIMARY KEY, rank INTEGER);
