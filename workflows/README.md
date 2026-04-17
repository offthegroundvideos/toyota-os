# Toyota OS Canonical n8n Workflows

This folder now tracks the approval-queue-native Toyota OS workflow build in canonical session order.

## Current Workflow Exports

- `02_toyota_message_safety_control.json`
- `03_toyota_new_lead_intake.json`
- `04_toyota_qualification_discovery.json`
- `05_toyota_call_capture_ai_assistant.json`
- `06_toyota_daily_command_os.json`
- `07_toyota_replan_from_now.json`
- `08_toyota_mission_control_sync.json`
- `10_google_calendar_sync.json`
- `09_crm_adapter_router.json`
- `09a_crm_adapter_manual_entry.json`
- `09b_crm_adapter_generic_crm_ingest.json`
- `09c_crm_adapter_email_alert_ingest.json`
- `09d_crm_adapter_dealer_inspire_email_ingest.json`
- `09e_crm_adapter_smartpath_signal_ingest.json`
- `09f_crm_adapter_bitesize_handoff_ingest.json`
- `09g_crm_adapter_vinsolutions_csv_ingest.json`
- `09h_crm_adapter_tekion_csv_ingest.json`

These are aligned to:

- `Toyota_OS_v2_Master_Build_Guide_Approval_Queue.md`
- `Toyota_OS_Canonical_Schema_and_Workflow_Map.json`
- Sessions `2` through `6` approval-queue-native build packs

## Import Order

Import in numeric order.

Recommended manual sequence in `n8n`:

1. `02_toyota_message_safety_control.json`
2. `03_toyota_new_lead_intake.json`
3. `04_toyota_qualification_discovery.json`
4. `05_toyota_call_capture_ai_assistant.json`
5. `06_toyota_daily_command_os.json`
6. `07_toyota_replan_from_now.json`
7. `08_toyota_mission_control_sync.json`
8. `10_google_calendar_sync.json`
9. `09a_crm_adapter_manual_entry.json`
10. `09b_crm_adapter_generic_crm_ingest.json`
11. `09c_crm_adapter_email_alert_ingest.json`
12. `09d_crm_adapter_dealer_inspire_email_ingest.json`
13. `09e_crm_adapter_smartpath_signal_ingest.json`
14. `09f_crm_adapter_bitesize_handoff_ingest.json`
15. `09g_crm_adapter_vinsolutions_csv_ingest.json`
16. `09h_crm_adapter_tekion_csv_ingest.json`
17. `09_crm_adapter_router.json`

## Canonical Rules Locked Into This Pass

- Postgres is source of truth
- Mission Control is display-only
- All customer-facing drafts go to `approval_queue`
- No workflow sends directly except `toyota_message_safety_control`
- Active reply cooldown is `20` minutes
- Cold follow-up cooldown is `24` hours
- Workday is `09:00` to `18:00`
- Default call block is `30` minutes
- Phone normalization is `1XXXXXXXXXX`

## What Is Included

`02 toyota_message_safety_control`

- Fetches queue row by `approval_queue_id`
- Enforces approval, scheduled-send, DNC, opt-in, duplicate, and cooldown gates
- Uses placeholder send behavior for v1 transport wiring
- Updates `approval_queue`, `leads`, `lead_activities`, and `workflow_errors`

`03 toyota_new_lead_intake`

- Webhook at `/webhook/new-lead`
- Normalizes and validates lead payloads
- Dedupes by phone and source record
- Scores with AI and safe fallback
- Creates first task
- Drafts first message and inserts a `PENDING` approval row

`04 toyota_qualification_discovery`

- Supports trigger-based continuation and reply webhook entry
- Updates lead qualification from replies
- Closes `await_reply` tasks
- Queues the next one-question-at-a-time qualification draft
- Marks fully-qualified leads and creates appointment tasks

`05 toyota_call_capture_ai_assistant`

- Supports transcript and recap paths
- Respects consent gating
- Extracts structured call memory
- Updates the lead and creates a follow-up task
- Optionally queues a post-call follow-up draft

`06 toyota_daily_command_os`

- Builds the daily plan at 8:00 AM
- Writes `daily_schedule_blocks`
- Finds same-day reminder/follow-up candidates
- Queues planner-generated drafts for approval
- Produces a Jack summary placeholder

`07 toyota_replan_from_now`

- Rebuilds only future schedule blocks
- Reads `approval_queue` state to avoid duplicate outreach
- Can queue replan-generated drafts safely
- Produces a Jack summary placeholder

`08 toyota_mission_control_sync`

- Pulls today blocks, active leads, approval inbox, errors, and open tasks
- Builds a Mission Control snapshot from Postgres
- Keeps output display-first with placeholder delivery nodes

`10 google_calendar_sync`

- Runs on a weekday 15-minute schedule, webhook, or execute trigger
- Checks Google Calendar connection state through the UI server
- Calls the live Google Calendar sync route when OAuth is ready
- Returns a safe skip result when Google OAuth is not configured
- Is now the stable calendar-routing target used by Sessions 6 and 7

`09 crm adapter layer`

- Router workflow plus first practical branches
- Manual entry branch
- Generic CRM branch
- Email alert branch
- Dealer Inspire branch
- SmartPath signal branch
- Bitesize handoff branch
- VinSolutions CSV branch
- Tekion CSV branch
- All branches normalize, then hand off to intake

## Known Gaps

This is now canonical in naming and responsibility, but it still needs a hardening pass before production use:

- Live `n8n` import verification node-by-node
- Credential attachment and transport wiring
- Stronger parameterization and escaping for SQL-heavy nodes
- More complete malformed-AI fallback branches
- Real Jack summary delivery target
- Live Notion / Mission Control write nodes
- Workflow ID wiring between router/branch/intake workflow calls
- Test execution against the gold payloads and seeded dataset

## Seed And Test Fixtures

The canonical fixtures now also exist locally in:

- `C:\toyota-os\fixtures\toyota_os_seed_dataset.sql`
- `C:\toyota-os\fixtures\toyota_os_gold_test_payloads.json`

Original sources remain in:

- `C:\Users\AIOTG\OneDrive\toyota_os_seed_dataset.sql`
- `C:\Users\AIOTG\OneDrive\toyota_os_gold_test_payloads.json`

Use those to validate:

- new lead happy path
- duplicate lead update
- hot lead scoring
- warm lead scoring
- invalid input rejection
- DNC block
- opt-out block
- cooldown block
- qualification reply parsing

## Notes On PDFs

I attempted local PDF text extraction for:

- `Toyota_OS_Deployment_Freeze_Sheet.pdf`
- `Toyota_OS_CRM_Adapter_and_Summary.pdf`

The environment does not currently have `pypdf` installed, so the workflow/spec refactor here is grounded mainly in the overlapping canonical Markdown/JSON/SQL sources, which already cover the locked build behavior.
