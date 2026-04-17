# Toyota OS Build Status

This README is a handoff document for ChatGPT or any future coding agent working in this repo.

It explains:

- what Toyota OS is supposed to be
- what is already built
- what is verified live
- what is still incomplete
- what assumptions should stay locked

## What Toyota OS Is

Toyota OS is a human-in-the-loop sales operating system for a Toyota salesperson.

The intended system flow is:

1. Intake leads from CRM/adapters and normalize them into Postgres
2. Score and qualify leads with AI
3. Draft outbound messages into `approval_queue`
4. Require human approval before send
5. Pass approved messages through `toyota_message_safety_control`
6. Update daily planning, follow-up tasks, Mission Control, and reporting surfaces

Core business goal:

- increase cars sold per month

Supporting benchmark layers:

- lead flow
- conversion funnel
- speed
- pipeline health
- execution quality

## Source Of Truth

Locked architectural rules:

- Postgres is the source of truth
- `approval_queue` is the outbound control boundary
- Mission Control/UI is display and operator control, not system truth
- customer-facing sends should flow through `toyota_message_safety_control`
- `n8n` is the orchestration layer
- the real dealership CRM is `DriveCentric`

Primary schema file:

- [C:\toyota-os\init\001_schema.sql](/abs/path/C:/toyota-os/init/001_schema.sql)

Integration blueprint:

- [C:\toyota-os\docs\Toyota_OS_Platform_Integration_Blueprint.md](/abs/path/C:/toyota-os/docs/Toyota_OS_Platform_Integration_Blueprint.md)

Canonical workflow exports:

- [C:\toyota-os\workflows\README.md](/abs/path/C:/toyota-os/workflows/README.md)

## Current Progress

This repo is no longer just scaffolding. It has a working vertical slice.

Built in repo:

- canonical schema and approval queue model
- prompt pack for scoring, qualification, drafting, daily plan, and replanning
- Session 2 through Session 9 workflow exports
- local Mission Control UI
- DriveCentric adapter preview/intake path
- Google Calendar support scaffolding
- Resend email support scaffolding

Built and verified live:

- `toyota_new_lead_intake`
- `toyota_message_safety_control`
- Session 9 router with working SmartPath path
- UI approval actions
- local Postgres-backed Mission Control screens

## What Has Been Verified Live

These are not just repo files. They were exercised against the running stack.

Verified outcomes:

- lead intake webhook inserts/updates leads in Postgres
- intake creates first-contact tasks
- intake creates pending first-touch approval drafts
- duplicate intake runs no longer create new draft/task duplicates
- Session 9 router and SmartPath branch work end to end
- UI approval actions trigger downstream behavior
- Session 2 now runs as the canonical approval gate again
- approved queue items can move to `PASSED` with `sent_at` populated
- lead activities log `message_sent`
- lead records update `last_outbound_at`, `last_message_hash`, and `message_sent`

Examples of verified records:

- Noah Bennett SmartPath intake and approval send path
- older stuck approved row replayed successfully through Session 2

## Current Runtime Stack

Main services:

- `postgres`
- `n8n`
- local Python UI server at `http://127.0.0.1:8020/`
- Ollama on host for local AI generation

Main repo surfaces:

- schema: [C:\toyota-os\init](/abs/path/C:/toyota-os/init)
- workflows: [C:\toyota-os\workflows](/abs/path/C:/toyota-os/workflows)
- UI: [C:\toyota-os\ui](/abs/path/C:/toyota-os/ui)
- fixtures: [C:\toyota-os\fixtures](/abs/path/C:/toyota-os/fixtures)
- exports/artifacts: [C:\toyota-os\exports](/abs/path/C:/toyota-os/exports)

## Important Working Paths

### Session 2

- Workflow: [C:\toyota-os\workflows\02_toyota_message_safety_control.json](/abs/path/C:/toyota-os/workflows/02_toyota_message_safety_control.json)
- Live workflow ID: `T0pyQX2on3fBTK6M`
- Status: hardened and working

Current design:

- webhook receives `approval_queue_id`
- workflow fetches queue and lead context
- one safety-evaluation node determines route
- blocked outcomes update `approval_queue` and log activity/error
- send outcomes call the internal UI endpoint
- UI server performs actual dispatch/update behavior

### Session 3

- Workflow: [C:\toyota-os\workflows\03_toyota_new_lead_intake.json](/abs/path/C:/toyota-os/workflows/03_toyota_new_lead_intake.json)
- Status: working end to end

Current behavior:

- normalizes leads
- validates input
- upserts leads
- logs activities
- scores lead
- creates first task
- creates first approval draft
- dedupes repeat first-touch draft/task creation

### Session 9

- Router: [C:\toyota-os\workflows\09_crm_adapter_router.json](/abs/path/C:/toyota-os/workflows/09_crm_adapter_router.json)
- Status: router and SmartPath branch verified live

Adapter branches present:

- manual entry
- generic CRM
- email alert
- Dealer Inspire
- SmartPath
- Bitesize
- VinSolutions
- Tekion

## UI Status

UI files:

- [C:\toyota-os\ui\index.html](/abs/path/C:/toyota-os/ui/index.html)
- [C:\toyota-os\ui\app.js](/abs/path/C:/toyota-os/ui/app.js)
- [C:\toyota-os\ui\styles.css](/abs/path/C:/toyota-os/ui/styles.css)
- [C:\toyota-os\ui\server.py](/abs/path/C:/toyota-os/ui/server.py)

Current UI capabilities:

- Mission Control dashboard
- Approval Queue screen
- Lead Detail screen
- Daily Command screen
- Adapter screen
- queue approve / hold / edit / replay actions
- DriveCentric payload preview and intake
- manual email draft creation
- calendar preview and ICS export

Important current behavior:

- UI now defaults to `n8n` approval mode
- UI dispatch endpoint exists to support canonical Session 2 send path

## Google Calendar Status

Support exists, but full account credentialing is still not completed in this repo.

Implemented:

- preview endpoint
- ICS export
- Google OAuth flow support in UI server
- calendar selection and sync payload logic

Needs completion:

- real Google Cloud OAuth credentials in `.env`
- real user auth and sync verification against a live calendar

## Resend Status

Support exists, but full live email sending depends on credentials and account setup.

Implemented:

- provider status check
- manual test send endpoint
- queue email draft creation
- approved email items route to Resend logic

Current safe behavior:

- if Resend is not configured, email approval blocks safely instead of pretending to send

## What Is Still Incomplete

The system is functional, but not fully production-ready.

Main incomplete areas:

- Session 4 qualification needs more live runtime verification
- Session 5 call capture needs more live runtime verification
- Session 6 and Session 7 planning outputs need harder real-world testing
- Session 8 Mission Control sync is still effectively placeholder-level
- Google Calendar is scaffolded but not fully credentialed and proven
- Resend is scaffolded but not fully credentialed and proven
- reviewer workflow and manual repair workflow are still thin
- there are many temporary SQL/debug artifacts in the repo root that should eventually be cleaned up

## Known Technical Realities

Future agents should know these before making workflow changes:

- `n8n` `If` node branch ordering has been a repeated source of bugs in this project
- stale workflow versions/history can override expected runtime behavior
- container-to-host calls should usually use `host.docker.internal`
- env-based expressions in `n8n` were unreliable here, so some workflows use direct URLs instead
- the UI server currently owns the reliable dispatch implementation, while `n8n` owns orchestration and safety gating
- not every workflow that exists in repo has been fully verified live

## Current Overall Read

Rough project status:

- design coverage: about 75%
- production readiness: about 50-60%

Why:

- the intake/approval/adapter spine is real
- the operator UI is real
- the core schema is strong
- but not all workflows are equally hardened or fully credentialed yet

## Recommended Next Steps

Best next work items:

1. Harden and verify Session 4 live end to end
2. Harden and verify Session 5 live end to end
3. Build a proper `google_calendar_sync` operational path
4. Finish reviewer and manual repair flows around `approval_queue` and `workflow_errors`
5. Finish Session 8 real Mission Control sync behavior
6. Clean temp/debug artifacts from the repo root into a dedicated archive folder

## If You Are ChatGPT Picking This Up

Assume the following:

- do not redesign the architecture away from approval-queue-native flow
- do not bypass Session 2 for convenience
- do not treat Mission Control as source of truth
- do not assume generic CRM first; DriveCentric is the real target
- preserve Postgres as canonical state
- prefer hardening verified paths over inventing new ones
- verify live behavior after changing `n8n` workflows

Good first files to read:

- [C:\toyota-os\README.md](/abs/path/C:/toyota-os/README.md)
- [C:\toyota-os\workflows\README.md](/abs/path/C:/toyota-os/workflows/README.md)
- [C:\toyota-os\exports\finish_checklist.md](/abs/path/C:/toyota-os/exports/finish_checklist.md)
- [C:\toyota-os\init\001_schema.sql](/abs/path/C:/toyota-os/init/001_schema.sql)
- [C:\toyota-os\ui\server.py](/abs/path/C:/toyota-os/ui/server.py)
- [C:\toyota-os\workflows\02_toyota_message_safety_control.json](/abs/path/C:/toyota-os/workflows/02_toyota_message_safety_control.json)
- [C:\toyota-os\workflows\03_toyota_new_lead_intake.json](/abs/path/C:/toyota-os/workflows/03_toyota_new_lead_intake.json)
- [C:\toyota-os\workflows\09_crm_adapter_router.json](/abs/path/C:/toyota-os/workflows/09_crm_adapter_router.json)
