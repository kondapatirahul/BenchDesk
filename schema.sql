PRAGMA busy_timeout=5000;

CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY,
 name TEXT UNIQUE COLLATE NOCASE NOT NULL,
 password TEXT NOT NULL,
 staff INTEGER NOT NULL DEFAULT 0 CHECK(staff IN (0,1))
);

CREATE TABLE IF NOT EXISTS assets (
 id INTEGER PRIMARY KEY,
 tag TEXT UNIQUE COLLATE NOCASE NOT NULL,
 title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 80),
 category TEXT NOT NULL CHECK(length(category) BETWEEN 1 AND 40)
);

CREATE TABLE IF NOT EXISTS loans (
 id INTEGER PRIMARY KEY,
 asset INTEGER NOT NULL REFERENCES assets(id),
 borrower INTEGER NOT NULL REFERENCES users(id),
 issued TEXT NOT NULL,
 due TEXT NOT NULL CHECK(due >= issued),
 returned TEXT CHECK(returned IS NULL OR returned >= issued)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_asset ON loans(asset) WHERE returned IS NULL;
CREATE INDEX IF NOT EXISTS member_loans ON loans(borrower,returned);

CREATE TABLE IF NOT EXISTS repairs (
 asset INTEGER PRIMARY KEY REFERENCES assets(id),
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 1 AND 120)
);
CREATE TRIGGER IF NOT EXISTS block_repair_checkout BEFORE INSERT ON loans
WHEN EXISTS(SELECT 1 FROM repairs WHERE asset=NEW.asset)
BEGIN SELECT RAISE(ABORT,'Under repair'); END;
CREATE TRIGGER IF NOT EXISTS block_loan_repair BEFORE INSERT ON repairs
WHEN EXISTS(SELECT 1 FROM loans WHERE asset=NEW.asset AND returned IS NULL)
BEGIN SELECT RAISE(ABORT,'On loan'); END;

CREATE INDEX IF NOT EXISTS closed_loans ON loans(returned DESC,id DESC)
WHERE returned IS NOT NULL;

CREATE TABLE IF NOT EXISTS favorites (
 member INTEGER NOT NULL REFERENCES users(id),
 asset INTEGER NOT NULL REFERENCES assets(id),
 PRIMARY KEY(member,asset)
);

CREATE TABLE IF NOT EXISTS extensions (
 loan INTEGER PRIMARY KEY REFERENCES loans(id),
 original_due TEXT NOT NULL,
 renewed TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS extend_once AFTER INSERT ON extensions
BEGIN
 UPDATE loans SET due=date(NEW.original_due,'+7 days') WHERE id=NEW.loan;
END;

CREATE TRIGGER IF NOT EXISTS enforce_capacity BEFORE INSERT ON loans
WHEN NEW.returned IS NULL AND
 (SELECT COUNT(*) FROM loans WHERE borrower=NEW.borrower AND returned IS NULL)>=3
BEGIN SELECT RAISE(ABORT,'capacity'); END;

CREATE TRIGGER IF NOT EXISTS overdue_block BEFORE INSERT ON loans
WHEN NEW.returned IS NULL AND EXISTS (
 SELECT 1 FROM loans WHERE borrower=NEW.borrower AND returned IS NULL AND due<NEW.issued
)
BEGIN SELECT RAISE(ABORT,'overdue'); END;

CREATE TABLE IF NOT EXISTS locations (
 asset INTEGER PRIMARY KEY REFERENCES assets(id),
 room TEXT NOT NULL CHECK(length(room) BETWEEN 1 AND 50),
 shelf TEXT NOT NULL CHECK(length(shelf)<=30)
);
CREATE INDEX IF NOT EXISTS room_lookup ON locations(room,asset);

CREATE TABLE IF NOT EXISTS repair_log (
 id INTEGER PRIMARY KEY,
 asset INTEGER NOT NULL REFERENCES assets(id),
 note TEXT NOT NULL,
 opened TEXT,
 closed TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS open_repair ON repair_log(asset) WHERE closed IS NULL;
INSERT OR IGNORE INTO repair_log(asset,note) SELECT asset,reason FROM repairs;
CREATE TRIGGER IF NOT EXISTS record_hold AFTER INSERT ON repairs
BEGIN
 INSERT INTO repair_log(asset,note,opened) VALUES(NEW.asset,NEW.reason,CURRENT_TIMESTAMP);
END;
CREATE TRIGGER IF NOT EXISTS record_release AFTER DELETE ON repairs
BEGIN
 UPDATE repair_log SET closed=CURRENT_TIMESTAMP WHERE asset=OLD.asset AND closed IS NULL;
END;

CREATE INDEX IF NOT EXISTS issued_assets ON loans(issued,asset,borrower);

CREATE TABLE IF NOT EXISTS session_versions (
 member INTEGER PRIMARY KEY REFERENCES users(id),
 version INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS issues (
 id INTEGER PRIMARY KEY,
 asset INTEGER NOT NULL REFERENCES assets(id),
 reporter INTEGER NOT NULL REFERENCES users(id),
 description TEXT NOT NULL CHECK(length(description) BETWEEN 5 AND 600),
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 owner INTEGER REFERENCES users(id),
 resolution TEXT,
 closed TEXT,
 CHECK((closed IS NULL)=(resolution IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_report ON issues(asset,reporter) WHERE closed IS NULL;
CREATE INDEX IF NOT EXISTS reporter_history ON issues(reporter,id);

CREATE TABLE IF NOT EXISTS watches (
 member INTEGER NOT NULL REFERENCES users(id),
 asset INTEGER NOT NULL REFERENCES assets(id),
 started TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(member,asset)
);
CREATE INDEX IF NOT EXISTS asset_watchers ON watches(asset);

CREATE TABLE IF NOT EXISTS inspections (
 id INTEGER PRIMARY KEY,
 asset INTEGER NOT NULL REFERENCES assets(id),
 inspector INTEGER NOT NULL REFERENCES users(id),
 expected TEXT,
 observed TEXT NOT NULL CHECK(length(observed) BETWEEN 1 AND 50),
 inspected TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS recent_inspection ON inspections(asset,id DESC);

CREATE TABLE IF NOT EXISTS kits (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(name) BETWEEN 2 AND 60),
 revision INTEGER NOT NULL DEFAULT 1,
 archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))
);
CREATE TABLE IF NOT EXISTS kit_items (
 kit INTEGER NOT NULL REFERENCES kits(id),
 asset INTEGER NOT NULL REFERENCES assets(id),
 PRIMARY KEY(kit,asset)
);
CREATE INDEX IF NOT EXISTS kits_by_asset ON kit_items(asset);

CREATE TABLE IF NOT EXISTS kit_batches (
 id INTEGER PRIMARY KEY,
 kit INTEGER NOT NULL REFERENCES kits(id),
 label TEXT NOT NULL,
 member INTEGER NOT NULL REFERENCES users(id),
 issued TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS member_batches ON kit_batches(member,id);
CREATE TABLE IF NOT EXISTS kit_loans (
 loan INTEGER PRIMARY KEY REFERENCES loans(id),
 batch INTEGER NOT NULL REFERENCES kit_batches(id)
);
CREATE INDEX IF NOT EXISTS batch_contents ON kit_loans(batch);

CREATE TABLE IF NOT EXISTS access_profiles (
 member INTEGER PRIMARY KEY REFERENCES users(id),
 role TEXT NOT NULL CHECK(role IN ('admin','staff','member','stock','tech','audit')),
 disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1))
);
INSERT OR IGNORE INTO access_profiles(member,role)
 SELECT id,CASE WHEN staff=1 THEN 'staff' ELSE 'member' END FROM users;
CREATE TABLE IF NOT EXISTS procurement (
 id INTEGER PRIMARY KEY,
 requester INTEGER NOT NULL REFERENCES users(id),
 item TEXT NOT NULL, category TEXT NOT NULL, justification TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Declined','Received')),
 decided_by INTEGER REFERENCES users(id),
 asset INTEGER UNIQUE REFERENCES assets(id),
 created TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS findings (
 id INTEGER PRIMARY KEY,
 auditor INTEGER NOT NULL REFERENCES users(id),
 asset INTEGER NOT NULL REFERENCES assets(id),
 note TEXT NOT NULL,
 outcome TEXT,
 closed_by INTEGER REFERENCES users(id),
 created TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS one_finding ON findings(asset) WHERE outcome IS NULL;
CREATE TABLE IF NOT EXISTS activity (
 id INTEGER PRIMARY KEY, actor INTEGER NOT NULL REFERENCES users(id),
 event TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
