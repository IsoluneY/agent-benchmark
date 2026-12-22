CREATE TABLE settings (known_at INTEGER NOT NULL);
CREATE TABLE tickets (ticket TEXT PRIMARY KEY, queue TEXT NOT NULL, opened INTEGER NOT NULL, closed INTEGER);
CREATE TABLE calendar (queue TEXT NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL);
CREATE TABLE pauses (pause_id TEXT NOT NULL, ticket TEXT NOT NULL, revision INTEGER NOT NULL,
                     posted INTEGER NOT NULL, first INTEGER NOT NULL, last INTEGER, state TEXT NOT NULL);
CREATE TABLE targets (queue TEXT PRIMARY KEY, minute_budget INTEGER NOT NULL);
