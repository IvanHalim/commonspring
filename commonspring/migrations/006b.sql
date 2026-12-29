-- Only explicit policy-six offers populate these tables. No migration grants authority.
CREATE TABLE participation_terms (
    term TEXT PRIMARY KEY REFERENCES terms, ceiling INTEGER NOT NULL CHECK(ceiling>0),
    request_pct INTEGER NOT NULL CHECK(request_pct BETWEEN 1 AND 100),
    rolling_pct INTEGER NOT NULL CHECK(rolling_pct BETWEEN request_pct AND 100),
    schedule TEXT NOT NULL
);
CREATE TRIGGER participation_terms_fixed BEFORE UPDATE ON participation_terms
 BEGIN SELECT RAISE(ABORT,'Open a new agreement'); END;
CREATE TRIGGER participation_terms_kept BEFORE DELETE ON participation_terms
 BEGIN SELECT RAISE(ABORT,'Keep accepted rules'); END;

CREATE TABLE exposure_acceptances (
    id INTEGER PRIMARY KEY, term TEXT NOT NULL REFERENCES participation_terms, version INTEGER NOT NULL,
    user_id TEXT NOT NULL, budget INTEGER NOT NULL CHECK(budget BETWEEN 0 AND 1000000000000),
    at INTEGER NOT NULL, FOREIGN KEY(term,version,user_id) REFERENCES term_acceptances
);
CREATE INDEX exposure_history ON exposure_acceptances(term,version,user_id,id);
CREATE TRIGGER exposure_fixed BEFORE UPDATE ON exposure_acceptances
 BEGIN SELECT RAISE(ABORT,'Accept increases separately'); END;
CREATE TRIGGER exposure_kept BEFORE DELETE ON exposure_acceptances
 BEGIN SELECT RAISE(ABORT,'Keep budget consent'); END;
CREATE TRIGGER require_exposure BEFORE INSERT ON participants
 WHEN EXISTS(SELECT 1 FROM terms t WHERE t.id=NEW.term AND t.policy_version=6 AND NOT EXISTS
    (SELECT 1 FROM exposure_acceptances e WHERE e.term=t.id AND e.version=t.version
     AND e.user_id=NEW.user_id AND (t.arrangement='personal' OR e.budget>0)))
 BEGIN SELECT RAISE(ABORT,'Explicit acceptance required'); END;

CREATE TABLE departures (
    id TEXT PRIMARY KEY, term TEXT NOT NULL, user_id TEXT NOT NULL,
    basis TEXT NOT NULL, cutoff INTEGER NOT NULL, deadline INTEGER NOT NULL,
    case_id TEXT UNIQUE REFERENCES cases, closed INTEGER,
    UNIQUE(term,user_id), FOREIGN KEY(term,user_id) REFERENCES participants
);
CREATE TRIGGER departure_fixed BEFORE UPDATE OF term,user_id,basis,cutoff,deadline,case_id ON departures
 BEGIN SELECT RAISE(ABORT,'Fixed exit cutoff'); END;
CREATE TRIGGER departure_kept BEFORE DELETE ON departures
 BEGIN SELECT RAISE(ABORT,'Keep exit cutoff'); END;
CREATE TABLE relief_requests (
    case_id TEXT PRIMARY KEY REFERENCES cases, term TEXT NOT NULL, user_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('funding','adjustment','exit','admission')),
    reason BLOB, adjustment TEXT UNIQUE REFERENCES term_adjustments,
    started INTEGER, review_at INTEGER, resumed INTEGER, reviewer TEXT REFERENCES users,
    FOREIGN KEY(term,user_id) REFERENCES participants
);
CREATE INDEX private_relief ON relief_requests(term,user_id,kind);
CREATE UNIQUE INDEX one_funding_pause ON relief_requests(term,user_id)
 WHERE kind='funding' AND started IS NOT NULL AND resumed IS NULL;

CREATE TABLE missed_episodes (
    id TEXT PRIMARY KEY, term TEXT NOT NULL, user_id TEXT NOT NULL,
    period TEXT NOT NULL, due_at INTEGER NOT NULL, opened INTEGER NOT NULL, original INTEGER NOT NULL,
    stage INTEGER NOT NULL DEFAULT 0 CHECK(stage BETWEEN 0 AND 365),
    case_id TEXT UNIQUE REFERENCES cases, restricted INTEGER, resumed INTEGER, resolved INTEGER,
    FOREIGN KEY(term,user_id) REFERENCES participants
);
-- A receipt awaiting provider evidence can cover one month while a later
-- obligation is genuinely overdue. Only one live independent referral may
-- exist for that continuous shortfall.
CREATE UNIQUE INDEX one_open_obligation ON missed_episodes(term,user_id,period) WHERE resolved IS NULL;
CREATE UNIQUE INDEX one_continuous_episode ON missed_episodes(term,user_id)
 WHERE resolved IS NULL AND case_id IS NOT NULL;
CREATE INDEX member_episodes ON missed_episodes(user_id,term,due_at);
CREATE TABLE episode_notices (
    episode TEXT NOT NULL REFERENCES missed_episodes, day INTEGER NOT NULL,
    notice TEXT NOT NULL UNIQUE REFERENCES deliveries, PRIMARY KEY(episode,day)
);
-- The link is a review aid. Updated evidence may change which obligation followed payment.
CREATE TABLE episode_grants (
    episode TEXT NOT NULL REFERENCES missed_episodes, transfer TEXT NOT NULL REFERENCES payment_orders,
    linked INTEGER NOT NULL, superseded INTEGER, PRIMARY KEY(episode,transfer,linked)
);
CREATE UNIQUE INDEX current_episode_grant ON episode_grants(transfer) WHERE superseded IS NULL;
CREATE TABLE incident_history (
    id INTEGER PRIMARY KEY, episode TEXT NOT NULL REFERENCES missed_episodes,
    status TEXT NOT NULL CHECK(status IN ('incident','unsubstantiated','excused','corrected')),
    at INTEGER NOT NULL, reviewer TEXT REFERENCES users, reason BLOB, round INTEGER,
    UNIQUE(episode,round)
);
CREATE TRIGGER incident_fixed BEFORE UPDATE ON incident_history
 BEGIN SELECT RAISE(ABORT,'Record a linked correction'); END;
CREATE TRIGGER incident_kept BEFORE DELETE ON incident_history
 BEGIN SELECT RAISE(ABORT,'Keep findings'); END;
CREATE VIEW current_incidents AS
 SELECT e.term,e.user_id,e.id,e.case_id,h.at,h.status FROM missed_episodes e
 JOIN incident_history h ON h.id=(SELECT MAX(id) FROM incident_history i WHERE i.episode=e.id)
 WHERE h.status='incident' AND e.resolved IS NULL;
