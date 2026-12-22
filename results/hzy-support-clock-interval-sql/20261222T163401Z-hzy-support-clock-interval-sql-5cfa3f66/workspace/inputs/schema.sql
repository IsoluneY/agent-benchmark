CREATE TABLE snapshots(name TEXT PRIMARY KEY, done INTEGER, known INTEGER);
CREATE TABLE tickets(ticket TEXT PRIMARY KEY, queue TEXT, opened INTEGER, closed INTEGER, budget INTEGER);
CREATE TABLE work(id TEXT PRIMARY KEY, queue TEXT, lo INTEGER, hi INTEGER, published INTEGER, rank INTEGER, state TEXT, rate INTEGER);
CREATE TABLE pauses(id TEXT, ticket TEXT, rev INTEGER, posted INTEGER, lo INTEGER, hi INTEGER, strength INTEGER, state TEXT);
