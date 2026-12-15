CREATE TABLE porcupine_runtime (slot TEXT PRIMARY KEY NOT NULL, document TEXT NOT NULL, updated_at TEXT NOT NULL);
--> statement-breakpoint
CREATE TABLE porcupine_jobs (id TEXT PRIMARY KEY NOT NULL, request_key TEXT NOT NULL, mode TEXT NOT NULL, payload TEXT NOT NULL, result TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, lease_until TEXT, lease_token TEXT);
--> statement-breakpoint
CREATE INDEX porcupine_jobs_status_time ON porcupine_jobs(status, created_at);
--> statement-breakpoint
CREATE INDEX porcupine_jobs_request ON porcupine_jobs(request_key, created_at);
