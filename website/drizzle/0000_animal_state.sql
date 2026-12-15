CREATE TABLE animal_state (animal_id TEXT PRIMARY KEY NOT NULL, visibility TEXT NOT NULL, data_source TEXT NOT NULL, official_status TEXT NOT NULL DEFAULT 'UNKNOWN', last_updated TEXT NOT NULL, confidence REAL, observed_at TEXT NOT NULL);
--> statement-breakpoint
CREATE TABLE visibility_history (id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id TEXT NOT NULL, visibility TEXT NOT NULL, observed_at TEXT NOT NULL, data_source TEXT NOT NULL);
--> statement-breakpoint
CREATE INDEX history_animal_time ON visibility_history (animal_id, observed_at);
