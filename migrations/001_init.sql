-- Milestone 1: initial schema. See BUILD-BRIEF.md section 5.

CREATE TABLE scenarios (
    id           text PRIMARY KEY,
    title        text NOT NULL,
    difficulty   text NOT NULL,
    persona_name text NOT NULL,
    company      text NOT NULL,
    opening_line text NOT NULL,
    card         jsonb NOT NULL
);

CREATE TABLE facts (
    id          bigserial PRIMARY KEY,
    scenario_id text NOT NULL REFERENCES scenarios (id),
    fact_key    text NOT NULL,
    text        text NOT NULL,
    unlock_tags text[] NOT NULL DEFAULT '{}',
    order_hint  int NOT NULL DEFAULT 0,
    UNIQUE (scenario_id, fact_key)
);

CREATE TABLE error_log (
    id          bigserial PRIMARY KEY,
    scenario_id text NOT NULL REFERENCES scenarios (id),
    logged_at   timestamptz NOT NULL,
    level       text NOT NULL,
    service     text NOT NULL,
    message     text NOT NULL
);

CREATE TABLE calls (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    call_sid    text UNIQUE NOT NULL,
    call_code   text UNIQUE NOT NULL,
    caller_hash text NOT NULL,
    scenario_id text NOT NULL REFERENCES scenarios (id),
    started_at  timestamptz NOT NULL DEFAULT now(),
    ended_at    timestamptz,
    end_reason  text,
    final_mood  int
);

CREATE TABLE turns (
    id                  bigserial PRIMARY KEY,
    call_id             uuid NOT NULL REFERENCES calls (id),
    seq                 int NOT NULL,
    role                text NOT NULL CHECK (role IN ('caller', 'persona', 'coach')),
    text                text NOT NULL,
    tags                text[] NOT NULL DEFAULT '{}',
    mood_after          int,
    facts_unlocked      text[] NOT NULL DEFAULT '{}',
    prompt_received_at  timestamptz,
    first_token_at      timestamptz,
    last_token_at       timestamptz,
    UNIQUE (call_id, seq)
);

CREATE TABLE scores (
    call_id     uuid PRIMARY KEY REFERENCES calls (id),
    step_scores jsonb NOT NULL,
    tone_score  int NOT NULL,
    total       int NOT NULL,
    did_well    text,
    to_fix      text,
    grader_model text NOT NULL,
    scored_at   timestamptz NOT NULL DEFAULT now()
);
