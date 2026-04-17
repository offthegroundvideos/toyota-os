# Toyota OS Platform Integration Blueprint

This document turns the platform list from the dealership login checklist into an integration plan for Toyota OS.

## Core rule

Toyota OS should be the single outbound messaging authority.

That means:

- all customer-facing drafts land in `approval_queue`
- all approved sends pass through `toyota_message_safety_control`
- other systems can feed Toyota OS with lead and activity data
- other systems should not auto-send customer messages if Toyota OS is also sending

This is especially important for DriveCentric.

## Why DriveCentric auto messaging is a problem

DriveCentric is the CRM, but if DriveCentric auto texts or auto emails while Toyota OS is also drafting and dispatching outreach, the customer can receive:

- two first-touch texts
- mismatched follow-up timing
- duplicated appointment reminders
- conflicting replies and activity history

Recommended policy:

- disable DriveCentric automated outbound campaigns where possible
- if full disable is not possible, Toyota OS should ingest DriveCentric message events before creating new drafts
- Toyota OS should suppress new drafts when a recent outbound from DriveCentric already exists
- DriveCentric should remain the CRM record, but Toyota OS should remain the outbound control layer

## Platform map from the checklist image

### Sales and customer workflow systems

These belong in Toyota OS integration scope:

- DriveCentric
- Dealer Daily
- Tekion
- vAuto
- AutoHub
- RouteOne
- Purple Cloud
- comTracker

### Operational access and provisioning systems

These should not be modeled as lead or messaging adapters:

- Tekion HR
- PC / Windows HR
- eMail HR
- Key Machine iLot
- Access to Trip Pad
- work tablet provisioning
- Dealer Guard

These may matter for employee onboarding, but they are not Toyota OS lead-flow systems.

## Recommended integration roles

### DriveCentric

Role:

- primary CRM
- inbound lead and activity source
- status and ownership source
- optional write-back target for notes and outcomes

Toyota OS should ingest:

- new leads
- lead updates
- ownership changes
- inbound customer messages
- outbound message events
- appointments
- task state

Toyota OS should write back selectively:

- approved outbound results
- notes
- appointment outcomes
- next actions

### Dealer Daily

Role:

- dealership operations and deal context

Toyota OS should ingest:

- deal milestones
- desking or operational status if available
- salesperson-facing context needed for follow-up timing

Toyota OS should not treat Dealer Daily as the customer messaging source.

### Tekion

Role:

- DMS or CRM-adjacent source depending on store setup

Toyota OS already has a Tekion adapter branch for CSV-style ingestion, so this can continue as an inbound-first source for:

- lead rows
- opportunity records
- stage changes
- appointment state

### vAuto

Role:

- inventory intelligence source

Toyota OS should ingest:

- vehicle availability
- pricing position
- marketability context

This helps Toyota OS draft better vehicle-specific follow-up without making vAuto part of the messaging system.

### RouteOne

Role:

- finance workflow status source

Toyota OS should ingest status only:

- credit app started
- credit app submitted
- finance milestone complete

### AutoHub, Purple Cloud, comTracker

These should be integrated only if they provide usable APIs, exports, or webhooks.

Toyota OS should only consume the fields that improve:

- lead qualification
- next-action planning
- timeline awareness
- appointment readiness

## Canonical Toyota OS pattern

All platforms should map into one normalized shape before deeper workflow logic runs:

- `source_system`
- `source_record_id`
- customer identity
- lead stage
- vehicle context
- assigned rep
- event type
- event timestamp
- raw payload

Then Toyota OS can:

- upsert the lead
- log activity
- create or close tasks
- decide whether a draft belongs in `approval_queue`

## Duplicate-message prevention rules

Before Toyota OS creates or sends any outbound message, it should check:

1. recent outbound in `lead_activities`
2. existing unsent or recently sent rows in `approval_queue`
3. latest CRM activity from DriveCentric
4. cooldown windows by message purpose
5. matching or near-matching message hash

Recommended outbound precedence:

1. If DriveCentric already sent a recent customer message, Toyota OS logs it and does not create a duplicate draft.
2. If Toyota OS already has a pending or recently sent draft for the same lead and purpose, suppress new generation.
3. If the lead is in active reply mode, Toyota OS pauses broadcast-style automation.

## Implementation order

1. Harden DriveCentric ingestion for lead, message, appointment, and status events.
2. Add explicit duplicate-suppression logic based on CRM activity plus `approval_queue`.
3. Add selective DriveCentric write-back for notes and outcomes.
4. Add Dealer Daily operational context sync.
5. Add inventory and finance context from vAuto and RouteOne.
6. Add lower-priority systems only when they clearly improve workflow quality.

## Practical rule for this store

If a platform can message customers, Toyota OS must know about that message before Toyota OS generates another one.

That one rule will prevent most of the duplicate-send pain.
