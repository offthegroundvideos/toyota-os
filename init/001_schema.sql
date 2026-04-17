-- Toyota OS v2 — Canonical Database Schema (Approval Queue Native)
-- Merged from:
--   1) Session 1 base schema
--   2) approval_queue schema patch
--
-- Source of truth:
-- - Store systems remain the dealership operational record
-- - Postgres is Toyota OS's source of truth
-- - Mission Control / Notion stays display-first
--
-- Notes:
-- - This file intentionally keeps the original Session 1 table design
--   and merges in the approval queue architecture used by the
--   approval-queue-native Session 2–9 build packs.
-- - Apply this as the canonical init schema for a fresh environment.
-- - For an already-running environment, use a migration / patch flow instead.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------
-- leads
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  external_id TEXT,
  source_system TEXT,
  source_record_id TEXT,
  full_name TEXT,
  first_name TEXT,
  last_name TEXT,
  phone TEXT NOT NULL,
  email TEXT,
  preferred_language TEXT DEFAULT 'ENGLISH',
  source TEXT,
  vehicle_interest TEXT,
  vehicle_condition TEXT,
  desired_make TEXT DEFAULT 'Toyota',
  desired_model TEXT,
  desired_trim TEXT,
  desired_year INTEGER,
  desired_powertrain TEXT,
  desired_body_style TEXT,
  vehicle_match_confidence FLOAT DEFAULT 0,
  target_monthly_budget NUMERIC(10,2),
  target_down_payment NUMERIC(10,2),
  estimated_credit_band TEXT DEFAULT 'UNKNOWN',
  estimated_credit_score INTEGER,
  estimated_apr NUMERIC(6,2),
  payment_term_months INTEGER,

  lead_stage TEXT,
  appointment_status TEXT,
  appointment_at TIMESTAMPTZ,

  urgency_score INTEGER DEFAULT 0,
  lead_score INTEGER DEFAULT 0,
  ai_confidence FLOAT DEFAULT 0,

  primary_motivation TEXT,
  use_case TEXT,
  desired_features JSONB DEFAULT '[]'::jsonb,
  budget_sensitivity TEXT,
  timeline TEXT,
  emotional_driver TEXT,
  backend_interest_score INTEGER DEFAULT 0,
  backend_value_band TEXT DEFAULT 'UNKNOWN',
  backend_products_interest JSONB DEFAULT '[]'::jsonb,
  finance_readiness TEXT DEFAULT 'UNKNOWN',
  payment_preference TEXT,
  backend_notes TEXT,
  routeone_stage TEXT DEFAULT 'NOT_STARTED',
  routeone_missing_stips JSONB DEFAULT '[]'::jsonb,
  routeone_next_action TEXT,
  routeone_notes TEXT,
  routeone_last_updated_at TIMESTAMPTZ,
  jacket_status TEXT DEFAULT 'NEEDS_PREP',
  jacket_missing_items JSONB DEFAULT '[]'::jsonb,
  jacket_print_queue JSONB DEFAULT '[]'::jsonb,
  jacket_upload_queue JSONB DEFAULT '[]'::jsonb,
  jacket_notes TEXT,
  jacket_last_updated_at TIMESTAMPTZ,
  delivery_status TEXT DEFAULT 'NEEDS_PREP',
  delivery_notes TEXT,
  sold_at TIMESTAMPTZ,
  front_gross NUMERIC(12,2) DEFAULT 0,
  backend_gross NUMERIC(12,2) DEFAULT 0,
  net_profit NUMERIC(12,2) DEFAULT 0,
  still_name TEXT,
  still_bonus_amount NUMERIC(12,2) DEFAULT 0,

  trade_in BOOLEAN DEFAULT FALSE,
  trade_in_vehicle TEXT,
  decision_maker TEXT,

  status TEXT NOT NULL DEFAULT 'NEW',
  assigned_to TEXT DEFAULT 'Jack',

  consent_recording_status TEXT DEFAULT 'UNKNOWN',
  do_not_contact BOOLEAN DEFAULT FALSE,
  contact_opt_in BOOLEAN DEFAULT TRUE,

  last_contact_at TIMESTAMPTZ,
  last_outbound_at TIMESTAMPTZ,
  last_inbound_at TIMESTAMPTZ,
  next_action TEXT,
  next_action_at TIMESTAMPTZ,
  state_changed_at TIMESTAMPTZ DEFAULT NOW(),

  last_message_hash TEXT,
  message_sent BOOLEAN DEFAULT FALSE,

  ai_summary TEXT,
  notes_raw TEXT,
  raw_payload JSONB,
  error_status TEXT,

  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_status CHECK (
    status IN (
      'NEW','CONTACTED','QUALIFIED',
      'APPOINTMENT_SET','SHOWED',
      'CLOSED_WON','CLOSED_LOST',
      'STALE','NO_SHOW','DO_NOT_CONTACT'
    )
  )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_phone_unique
  ON leads (phone);

CREATE INDEX IF NOT EXISTS idx_leads_email
  ON leads (email);

CREATE INDEX IF NOT EXISTS idx_leads_status
  ON leads (status);

CREATE INDEX IF NOT EXISTS idx_leads_source_record_id
  ON leads (source_record_id);

-- ---------------------------------------------------------------------
-- lead_activities
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS lead_activities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id UUID REFERENCES leads(id) ON DELETE CASCADE,
  activity_type TEXT NOT NULL,
  channel TEXT,
  direction TEXT,
  content TEXT,
  transcript TEXT,
  ai_summary TEXT,
  outcome TEXT,
  workflow_run_id TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lead_activities_lead_id
  ON lead_activities (lead_id);

CREATE INDEX IF NOT EXISTS idx_lead_activities_created_at
  ON lead_activities (created_at DESC);

-- ---------------------------------------------------------------------
-- lead_tasks
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS lead_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id UUID REFERENCES leads(id) ON DELETE CASCADE,
  task_type TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT,
  due_at TIMESTAMPTZ,
  priority INTEGER DEFAULT 5,
  status TEXT DEFAULT 'OPEN',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_lead_tasks_lead_id
  ON lead_tasks (lead_id);

CREATE INDEX IF NOT EXISTS idx_lead_tasks_status_due_at
  ON lead_tasks (status, due_at);

-- ---------------------------------------------------------------------
-- daily_schedule_blocks
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS daily_schedule_blocks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id UUID REFERENCES leads(id) ON DELETE SET NULL,
  block_date DATE NOT NULL,
  start_time TIMESTAMPTZ NOT NULL,
  end_time TIMESTAMPTZ NOT NULL,
  block_type TEXT NOT NULL,
  title TEXT NOT NULL,
  instructions TEXT,
  status TEXT DEFAULT 'PLANNED',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_daily_schedule_blocks_block_date
  ON daily_schedule_blocks (block_date);

CREATE INDEX IF NOT EXISTS idx_daily_schedule_blocks_lead_id
  ON daily_schedule_blocks (lead_id);

-- ---------------------------------------------------------------------
-- workflow_errors
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS workflow_errors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workflow_name TEXT,
  error_message TEXT,
  payload JSONB,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_workflow_errors_workflow_name_created_at
  ON workflow_errors (workflow_name, created_at DESC);

-- ---------------------------------------------------------------------
-- approval_queue
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS approval_queue (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,

  source_workflow TEXT NOT NULL,
  source_execution_id TEXT,
  message_type TEXT NOT NULL,
  draft_purpose TEXT NOT NULL,

  original_message_body TEXT NOT NULL,
  edited_message_body TEXT,

  approval_status TEXT NOT NULL DEFAULT 'PENDING',
  reviewer_name TEXT DEFAULT 'Jack',
  review_notes TEXT,

  active_reply BOOLEAN DEFAULT FALSE,
  scheduled_send_after TIMESTAMPTZ,

  safety_check_status TEXT NOT NULL DEFAULT 'NOT_RUN',
  safety_block_reason TEXT,
  message_hash TEXT,

  approved_at TIMESTAMPTZ,
  rejected_at TIMESTAMPTZ,
  cancelled_at TIMESTAMPTZ,
  sent_at TIMESTAMPTZ,
  blocked_at TIMESTAMPTZ,

  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT approval_queue_approval_status_check CHECK (
    approval_status IN ('PENDING','APPROVED','REJECTED','CANCELLED','EXPIRED')
  ),
  CONSTRAINT approval_queue_message_type_check CHECK (
    message_type IN ('sms','email','call_task')
  ),
  CONSTRAINT approval_queue_safety_check_status_check CHECK (
    safety_check_status IN ('NOT_RUN','PASSED','BLOCKED')
  )
);

CREATE INDEX IF NOT EXISTS idx_approval_queue_lead_id
  ON approval_queue (lead_id);

CREATE INDEX IF NOT EXISTS idx_approval_queue_status_created
  ON approval_queue (approval_status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_approval_queue_source_workflow
  ON approval_queue (source_workflow);

CREATE INDEX IF NOT EXISTS idx_approval_queue_pending
  ON approval_queue (created_at DESC)
  WHERE approval_status = 'PENDING';

CREATE INDEX IF NOT EXISTS idx_approval_queue_sent_at
  ON approval_queue (sent_at DESC);

-- ---------------------------------------------------------------------
-- approval inbox view (v1)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW approval_queue_pending_v1 AS
SELECT
  aq.id,
  aq.lead_id,
  l.full_name,
  l.phone,
  l.vehicle_interest,
  aq.source_workflow,
  aq.message_type,
  aq.draft_purpose,
  aq.approval_status,
  aq.active_reply,
  aq.created_at,
  aq.scheduled_send_after,
  COALESCE(aq.edited_message_body, aq.original_message_body) AS proposed_send_body,
  aq.original_message_body,
  aq.edited_message_body,
  aq.review_notes
FROM approval_queue aq
JOIN leads l ON l.id = aq.lead_id
WHERE aq.approval_status = 'PENDING'
ORDER BY aq.created_at ASC;

