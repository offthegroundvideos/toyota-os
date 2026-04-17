-- Toyota OS v2 — Seed dataset for pre-code testing
-- Notes:
-- 1) The duplicate case is represented in the payload pack, not as a second lead row,
--    because phone is the dedupe key and should remain unique.
-- 2) The bad-phone and missing-name/email cases are also payload-only rejection tests,
--    not valid seed rows for the leads table.
-- 3) This script clears only the test rows inserted by this file.

BEGIN;

DELETE FROM lead_tasks
WHERE lead_id IN (
  SELECT id FROM leads WHERE phone IN (
    '17075550199','14155550112','16505550183','15105550124','17075550155',
    '17075550166','14155550177','16285550188','17075550144'
  )
);

DELETE FROM lead_activities
WHERE lead_id IN (
  SELECT id FROM leads WHERE phone IN (
    '17075550199','14155550112','16505550183','15105550124','17075550155',
    '17075550166','14155550177','16285550188','17075550144'
  )
);

DELETE FROM leads
WHERE phone IN (
  '17075550199','14155550112','16505550183','15105550124','17075550155',
  '17075550166','14155550177','16285550188','17075550144'
);

INSERT INTO leads (
  phone, full_name, email, source, source_system, source_record_id, vehicle_interest,
  status, lead_score, urgency_score, do_not_contact, contact_opt_in,
  consent_recording_status, notes_raw, ai_summary, last_outbound_at,
  last_inbound_at, next_action, next_action_at, assigned_to, timeline,
  primary_motivation, use_case, desired_features, budget_sensitivity
)
VALUES
-- 1) NEW
(
  '17075550199','Nina Torres','nina.torres@example.com','website','manual','seed-new-001',
  '2024 RAV4 XLE','NEW',62,58,false,true,'UNKNOWN',
  'Fresh website lead. Wants fuel economy and cargo room.','New lead, not yet worked.',
  NULL,NULL,'Call new lead within 15 minutes', NOW() + INTERVAL '15 minutes','Jack',
  '', '', '', '[]'::jsonb, 'unknown'
),

-- 2) HOT
(
  '14155550112','Marcus Lee','marcus.lee@example.com','website','manual','seed-hot-001',
  '2025 Toyota Tacoma TRD Off-Road','NEW',92,95,false,true,'UNKNOWN',
  'Ready to come in today for the black one in stock if numbers line up.',
  'Hot lead. Exact vehicle and urgency are clear.',
  NULL,NULL,'Call immediately', NOW() + INTERVAL '5 minutes','Jack',
  'today','Needs truck now','daily use + weekend trips','["in stock","black exterior","TRD package"]'::jsonb,'medium'
),

-- 3) WARM
(
  '16505550183','Emily Carter','emily.carter@example.com','website','manual','seed-warm-001',
  'Camry / Corolla comparison','CONTACTED',55,47,false,true,'UNKNOWN',
  'Comparing models and monthly payment. Wants to think first.',
  'Warm lead. Needs more discovery.',
  NOW() - INTERVAL '2 days', NOW() - INTERVAL '3 days','Follow up tomorrow', NOW() + INTERVAL '1 day','Jack',
  '', 'Replacing older sedan','commute','["fuel economy","comfort"]'::jsonb,'low'
),

-- 4) DO_NOT_CONTACT
(
  '15105550124','Daniel Brooks','daniel.brooks@example.com','manual','manual','seed-dnc-001',
  '4Runner','DO_NOT_CONTACT',30,20,true,true,'UNKNOWN',
  'Customer requested no further contact.',
  'DNC lead. Absolutely block all sends.',
  NOW() - INTERVAL '7 days', NOW() - INTERVAL '8 days','No action', NULL,'Jack',
  '', '', '', '[]'::jsonb,'unknown'
),

-- 5) OPTED-OUT
(
  '17075550155','Olivia Nguyen','olivia.nguyen@example.com','text','bitesize','seed-optout-001',
  'Prius','CONTACTED',44,35,false,false,'UNKNOWN',
  'Opted out of texting. Keep as blocked until opt-in restored.',
  'Opted-out lead.',
  NOW() - INTERVAL '3 days', NOW() - INTERVAL '4 days','Do not send', NULL,'Jack',
  '', '', '', '[]'::jsonb,'unknown'
),

-- 6) STALE
(
  '17075550166','Robert Mason','robert.mason@example.com','website','manual','seed-stale-001',
  'Highlander','STALE',33,22,false,true,'UNKNOWN',
  'Five unanswered follow-up attempts already made.',
  'Stale lead due to no response.',
  NOW() - INTERVAL '16 days', NOW() - INTERVAL '20 days','Review for reactivation', NOW() + INTERVAL '2 days','Jack',
  '', '', '', '[]'::jsonb,'unknown'
),

-- 7) NO_SHOW
(
  '14155550177','Grace Holloway','grace.holloway@example.com','website','manual','seed-noshow-001',
  'Camry XSE','NO_SHOW',58,52,false,true,'UNKNOWN',
  'Had appointment yesterday and did not show.',
  'No-show recovery case.',
  NOW() - INTERVAL '1 day', NOW() - INTERVAL '2 days','Follow up after no-show', NOW() + INTERVAL '1 hour','Jack',
  'this week','Needs commuter','commute','["comfort","apple carplay"]'::jsonb,'medium'
),

-- 8) BOUGHT ELSEWHERE / CLOSED_LOST
(
  '16285550188','Harper Singh','harper.singh@example.com','website','manual','seed-lost-001',
  'RAV4 Hybrid','CLOSED_LOST',20,5,false,true,'UNKNOWN',
  'Customer explicitly said they bought elsewhere.',
  'Lost lead. Bought elsewhere.',
  NOW() - INTERVAL '5 days', NOW() - INTERVAL '6 days','No action', NULL,'Jack',
  '', '', '', '[]'::jsonb,'unknown'
),

-- 9) ACTIVE REPLY COOLDOWN
(
  '17075550144','Leo Martinez','leo.martinez@example.com','website','manual','seed-cooldown-001',
  'Tacoma SR5','CONTACTED',67,60,false,true,'UNKNOWN',
  'Active text exchange. Last outbound was very recent.',
  'Use this lead to test the 20-minute active-reply cooldown.',
  NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '12 minutes','Wait before replying', NOW() + INTERVAL '10 minutes','Jack',
  'this week','Needs midsize truck','work + weekend use','["bed size","reliability"]'::jsonb,'medium'
);

INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome)
SELECT id, 'message_sent', 'sms', 'outbound',
       'Hope you are having a good day so far — I wanted to check back in.',
       'sent'
FROM leads WHERE source_record_id IN ('seed-stale-001','seed-cooldown-001','seed-noshow-001');

INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
SELECT id, 'first_contact', 'Call new lead within 15 minutes',
       'Seed new lead task.',
       NOW() + INTERVAL '15 minutes', 1, 'OPEN'
FROM leads WHERE source_record_id = 'seed-new-001';

INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
SELECT id, 'set_appointment', 'Set appointment — lead is fully qualified',
       'Hot lead ready for appointment.',
       NOW() + INTERVAL '30 minutes', 1, 'OPEN'
FROM leads WHERE source_record_id = 'seed-hot-001';

INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
SELECT id, 'follow_up', 'Follow up tomorrow',
       'Warm lead still comparing options.',
       NOW() + INTERVAL '1 day', 3, 'OPEN'
FROM leads WHERE source_record_id = 'seed-warm-001';

INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
SELECT id, 'no_show_recovery', 'Recover missed appointment',
       'No-show recovery sequence.',
       NOW() + INTERVAL '1 hour', 2, 'OPEN'
FROM leads WHERE source_record_id = 'seed-noshow-001';

INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
SELECT id, 'review_blocked_send', 'Review cooldown before replying',
       'Last outbound happened 10 minutes ago; wait until 20-minute window passes.',
       NOW() + INTERVAL '10 minutes', 2, 'OPEN'
FROM leads WHERE source_record_id = 'seed-cooldown-001';

COMMIT;
