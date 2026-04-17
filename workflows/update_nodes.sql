UPDATE workflow_entity
SET nodes = '[
    {
        "id":  "Set_PlannerFlags",
        "name":  "Set Planner Flags",
        "type":  "n8n-nodes-base.set",
        "position":  [
                         -1060,
                         260
                     ],
        "parameters":  {
                           "values":  {
                                          "string":  [
                                                         {
                                                             "name":  "plan_date",
                                                             "value":  "={{ $now.format(\u0027yyyy-MM-dd\u0027) }}"
                                                         },
                                                         {
                                                             "name":  "generate_customer_drafts",
                                                             "value":  "true"
                                                         },
                                                         {
                                                             "name":  "send_jack_summary",
                                                             "value":  "true"
                                                         }
                                                     ]
                                      },
                           "options":  {

                                       },
                           "keepOnlySet":  false
                       },
        "typeVersion":  3.4
    },
    {
        "id":  "Postgres_QueryOpenWork",
        "name":  "Query Open Work",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         -800,
                         260
                     ],
        "parameters":  {
                           "query":  "SELECT l.id, l.full_name, l.phone, l.vehicle_interest, l.status, l.lead_score, l.urgency_score, l.next_action, l.next_action_at, l.appointment_at, t.id AS task_id, t.task_type, t.title AS task_title, t.description AS task_description, t.due_at, t.priority\nFROM leads l\nLEFT JOIN lead_tasks t ON l.id = t.lead_id\nWHERE l.status NOT IN (\u0027CLOSED_WON\u0027,\u0027CLOSED_LOST\u0027,\u0027DO_NOT_CONTACT\u0027)\n  AND (t.status = \u0027OPEN\u0027 OR t.status IS NULL)\nORDER BY CASE WHEN l.status = \u0027APPOINTMENT_SET\u0027 THEN 1 WHEN l.status = \u0027NEW\u0027 THEN 2 WHEN l.status IN (\u0027CONTACTED\u0027,\u0027QUALIFIED\u0027) THEN 3 WHEN l.status = \u0027STALE\u0027 THEN 4 ELSE 5 END,\n  l.lead_score DESC,\n  l.urgency_score DESC,\n  t.priority ASC,\n  t.due_at ASC;",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Code_ShapePlannerInput",
        "name":  "Shape Planner Input",
        "type":  "n8n-nodes-base.code",
        "position":  [
                         -540,
                         260
                     ],
        "parameters":  {
                           "jsCode":  "const rows = $input.all().map((i) =\u003e i.json);\nreturn [{ json: { plan_date: $items(\u0027Set Planner Flags\u0027,0,0)[0].json.plan_date, generate_customer_drafts: $items(\u0027Set Planner Flags\u0027,0,0)[0].json.generate_customer_drafts, send_jack_summary: $items(\u0027Set Planner Flags\u0027,0,0)[0].json.send_jack_summary, block_length_minutes: 30, workday_start: \u002709:00\u0027, workday_end: \u002718:00\u0027, rows } }];"
                       },
        "typeVersion":  2
    },
    {
        "id":  "HTTP_BuildDailyPlan",
        "name":  "Build Daily Plan AI",
        "type":  "n8n-nodes-base.httpRequest",
        "position":  [
                         -280,
                         260
                     ],
        "parameters":  {
                           "url":  "http://host.docker.internal:11434/api/generate",
                           "method":  "POST",
                           "options":  {

                                       },
                           "jsonBody":  "={{{\"model\":\"qwen2.5:14b\",\"stream\":false,\"prompt\":\"Build a workday plan for Jack Marley Riggs from 9:00 AM to 6:00 PM.\\n\\nLocked rules:\\n- 30-minute call blocks\\n- Priority: appointments, new leads, follow-ups, stale leads\\n- Keep the day practical for real dealership work\\n\\nReturn STRICT JSON array:\\n[\\n  {\\n    \\\"start_time\\\": \\\"\\\",\\n    \\\"end_time\\\": \\\"\\\",\\n    \\\"block_type\\\": \\\"\\\",\\n    \\\"title\\\": \\\"\\\",\\n    \\\"instructions\\\": \\\"\\\",\\n    \\\"lead_id\\\": \\\"\\\"\\n  }\\n]\\n\\nInput:\\n\" + JSON.stringify($json)}}}",
                           "sendBody":  true,
                           "specifyBody":  "json"
                       },
        "typeVersion":  4.2
    },
    {
        "id":  "Code_ParseDailyPlan",
        "name":  "Parse Daily Plan",
        "type":  "n8n-nodes-base.code",
        "position":  [
                         -20,
                         260
                     ],
        "parameters":  {
                           "jsCode":  "let plan = []; let parseError = false;\ntry { const raw = $json.response || \u0027\u0027; const match = raw.match(/\\[[\\s\\S]*\\]/); if (match) plan = JSON.parse(match[0]); else parseError = true; } catch (e) { parseError = true; }\nif (!Array.isArray(plan) || plan.length === 0) { parseError = true; plan = []; }\nreturn [{ json: { ...$items(\u0027Shape Planner Input\u0027,0,0)[0].json, plan, plan_parse_error: parseError } }];"
                       },
        "typeVersion":  2
    },
    {
        "id":  "If_PlanParseFailed",
        "name":  "Plan Parse Failed?",
        "type":  "n8n-nodes-base.if",
        "position":  [
                         240,
                         260
                     ],
        "parameters":  {
                           "conditions":  {
                                              "boolean":  [
                                                              {
                                                                  "value1":  "={{$json.plan_parse_error}}",
                                                                  "operation":  "isTrue"
                                                              }
                                                          ]
                                          }
                       },
        "typeVersion":  2
    },
    {
        "id":  "Postgres_LogPlanError",
        "name":  "Log Plan Error",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         500,
                         140
                     ],
        "parameters":  {
                           "query":  "INSERT INTO workflow_errors (workflow_name, error_message, payload)\nVALUES (\n  \u0027toyota_daily_command_os\u0027,\n  \u0027Daily planner returned invalid JSON\u0027,\n  (\u0027{\u0027 || \u0027\"plan_date\":\"{{ $json.plan_date }}\",\u0027 || \u0027\"execution_id\":\"{{ $execution.id }}\"\u0027 || \u0027}\u0027)::jsonb\n);",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Postgres_ClearBlocks",
        "name":  "Clear Existing Blocks",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         500,
                         380
                     ],
        "parameters":  {
                           "query":  "DELETE FROM daily_schedule_blocks\nWHERE block_date = \u0027{{ $json.plan_date }}\u0027\n  AND start_time \u003e= NOW();",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Code_BuildScheduleInserts",
        "name":  "Build Schedule Inserts",
        "type":  "n8n-nodes-base.code",
        "position":  [
                         760,
                         380
                     ],
        "parameters":  {
                           "jsCode":  "const plan = $json.plan || [];\nconst planDate = $json.plan_date;\nconst inserts = plan.map((block) =\u003e {\n  const title = String(block.title || \u0027\u0027).replace(/\u0027/g, \"\u0027\u0027\");\n  const blockType = String(block.block_type || \u0027\u0027).replace(/\u0027/g, \"\u0027\u0027\");\n  const instructions = String(block.instructions || \u0027\u0027).replace(/\u0027/g, \"\u0027\u0027\");\n  const leadId = block.lead_id || null;\n  return `INSERT INTO daily_schedule_blocks (lead_id, block_date, start_time, end_time, block_type, title, instructions, status) VALUES (${leadId ? `\u0027${leadId}\u0027` : \u0027NULL\u0027}, \u0027${planDate}\u0027, \u0027${block.start_time}\u0027, \u0027${block.end_time}\u0027, \u0027${blockType}\u0027, \u0027${title}\u0027, \u0027${instructions}\u0027, \u0027PLANNED\u0027);`;\n}).join(\u0027\\n\u0027);\nreturn [{ json: { ...$json, insert_schedule_sql: inserts } }];"
                       },
        "typeVersion":  2
    },
    {
        "id":  "Postgres_InsertBlocks",
        "name":  "Insert Schedule Blocks",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         1020,
                         380
                     ],
        "parameters":  {
                           "query":  "={{$json.insert_schedule_sql}}",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Postgres_FindDraftCandidates",
        "name":  "Find Draft Candidates",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         1280,
                         380
                     ],
        "parameters":  {
                           "query":  "SELECT l.id, l.full_name, l.phone, l.vehicle_interest, l.status, l.appointment_at, l.next_action, l.next_action_at\nFROM leads l\nWHERE l.status IN (\u0027APPOINTMENT_SET\u0027,\u0027CONTACTED\u0027,\u0027QUALIFIED\u0027)\n  AND l.status NOT IN (\u0027DO_NOT_CONTACT\u0027)\n  AND ((l.appointment_at IS NOT NULL AND l.appointment_at::date = \u0027{{ $json.plan_date }}\u0027::date)\n    OR (l.next_action_at IS NOT NULL AND l.next_action_at::date = \u0027{{ $json.plan_date }}\u0027::date))\n  AND NOT EXISTS (\n    SELECT 1\n    FROM approval_queue aq\n    WHERE aq.lead_id = l.id\n      AND aq.draft_purpose IN (\u0027same_day_reminder\u0027,\u0027follow_up\u0027)\n      AND (\n        aq.approval_status IN (\u0027PENDING\u0027,\u0027APPROVED\u0027)\n        OR aq.sent_at \u003e= NOW() - INTERVAL \u002724 hours\u0027\n      )\n  );",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "If_GenerateDrafts",
        "name":  "Generate Customer Drafts?",
        "type":  "n8n-nodes-base.if",
        "position":  [
                         1540,
                         380
                     ],
        "parameters":  {
                           "conditions":  {
                                              "string":  [
                                                             {
                                                                 "value1":  "={{$items(\u0027Set Planner Flags\u0027,0,0)[0].json.generate_customer_drafts}}",
                                                                 "value2":  "true",
                                                                 "operation":  "equal"
                                                             }
                                                         ]
                                          }
                       },
        "typeVersion":  2
    },
    {
        "id":  "HTTP_DraftPlannerMessage",
        "name":  "Draft Planner Messages",
        "type":  "n8n-nodes-base.httpRequest",
        "position":  [
                         1800,
                         300
                     ],
        "parameters":  {
                           "url":  "http://host.docker.internal:11434/api/generate",
                           "method":  "POST",
                           "options":  {

                                       },
                           "jsonBody":  "={{{\"model\":\"qwen2.5:14b\",\"stream\":false,\"prompt\":\"You are writing a Toyota follow-up or reminder for Jack Marley Riggs.\\n\\nTone rules:\\n- Very polite but relaxed\\n- Warm, concise, inviting\\n- Never pushy\\n- No emojis\\n\\nIf there is an appointment today, write a same-day reminder. Otherwise write a follow-up tied to the next action.\\n\\nCustomer: \" + ($json.full_name || \u0027\u0027) + \"\\nVehicle: \" + ($json.vehicle_interest || \u0027\u0027) + \"\\nStatus: \" + ($json.status || \u0027\u0027) + \"\\nAppointment: \" + ($json.appointment_at || \u0027\u0027) + \"\\nNext action: \" + ($json.next_action || \u0027\u0027) + \"\\n\\nReturn ONLY the message.\"}}}",
                           "sendBody":  true,
                           "specifyBody":  "json"
                       },
        "typeVersion":  4.2
    },
    {
        "id":  "Code_ExtractPlannerDraft",
        "name":  "Extract Planner Draft",
        "type":  "n8n-nodes-base.code",
        "position":  [
                         2060,
                         300
                     ],
        "parameters":  {
                           "jsCode":  "let draft = ($json.response || \u0027\u0027).trim();\nconst lines = draft.split(\u0027\\n\u0027).filter((l) =\u003e l.trim().length \u003e 0);\nif (lines.length \u003e 1 \u0026\u0026 lines[0].toLowerCase().includes(\u0027here\u0027)) draft = lines.slice(1).join(\u0027\\n\u0027).trim();\nif (draft.startsWith(\u0027\"\u0027) \u0026\u0026 draft.endsWith(\u0027\"\u0027)) draft = draft.slice(1, -1);\nconst draftPurpose = $json.appointment_at ? \u0027same_day_reminder\u0027 : \u0027follow_up\u0027;\nreturn [{ json: { ...$items(\u0027Find Draft Candidates\u0027,0,0)[0].json, drafted_message: draft, draft_purpose: draftPurpose } }];"
                       },
        "typeVersion":  2
    },
    {
        "id":  "Postgres_QueuePlannerDraft",
        "name":  "Queue Planner Draft",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         2320,
                         300
                     ],
        "parameters":  {
                           "query":  "INSERT INTO approval_queue (\n  lead_id, source_workflow, source_execution_id, message_type, draft_purpose, original_message_body, approval_status, reviewer_name, active_reply, safety_check_status\n) VALUES (\n  \u0027{{ $json.id }}\u0027,\n  \u0027toyota_daily_command_os\u0027,\n  \u0027{{ $execution.id }}\u0027,\n  \u0027sms\u0027,\n  \u0027{{ $json.draft_purpose }}\u0027,\n  \u0027{{ $json.drafted_message.replace(/\u0027/g, \"\u0027\u0027\") }}\u0027,\n  \u0027PENDING\u0027,\n  \u0027Jack\u0027,\n  FALSE,\n  \u0027NOT_RUN\u0027\n)\nRETURNING id AS approval_queue_id;",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Postgres_LogPlannerQueue",
        "name":  "Log Planner Queue Creation",
        "type":  "n8n-nodes-base.postgres",
        "position":  [
                         2580,
                         300
                     ],
        "parameters":  {
                           "query":  "INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)\nVALUES (\n  \u0027{{ $json.id }}\u0027,\n  \u0027planner_draft_queued\u0027,\n  \u0027sms\u0027,\n  \u0027outbound\u0027,\n  \u0027Approval queue row {{ $json.approval_queue_id }} created by daily planner.\u0027,\n  \u0027queued_for_review\u0027,\n  \u0027{{ $execution.id }}\u0027\n);",
                           "options":  {

                                       },
                           "operation":  "executeQuery"
                       },
        "credentials":  {
                            "postgres":  {
                                             "id":  "toyota_os_postgres_cred",
                                             "name":  "Toyota OS Postgres"
                                         }
                        },
        "typeVersion":  2.4
    },
    {
        "id":  "Code_BuildSummary",
        "name":  "Build Jack Summary",
        "type":  "n8n-nodes-base.code",
        "position":  [
                         2840,
                         380
                     ],
        "parameters":  {
                           "jsCode":  "const plan = $items(\u0027Parse Daily Plan\u0027,0,0)[0].json.plan || [];\nconst draftCount = $items(\u0027Find Draft Candidates\u0027).length || 0;\nconst lines = [\n  \u0027Toyota OS daily plan ready.\u0027,\n  `Blocks planned: ${plan.length}`,\n  `Customer draft candidates found: ${draftCount}`,\n  \u0027Workday: 9:00 AM to 6:00 PM\u0027,\n  \u0027Default call block length: 30 minutes\u0027\n];\nreturn [{ json: { summary_text: lines.join(\u0027\\n\u0027) } }];"
                       },
        "typeVersion":  2
    },
    {
        "id":  "Set_SendSummary",
        "name":  "Send Jack Summary",
        "type":  "n8n-nodes-base.set",
        "position":  [
                         3100,
                         380
                     ],
        "parameters":  {
                           "values":  {
                                          "string":  [
                                                         {
                                                             "name":  "delivery_target",
                                                             "value":  "jack_summary_placeholder"
                                                         }
                                                     ]
                                      },
                           "options":  {

                                       },
                           "keepOnlySet":  false
                       },
        "typeVersion":  3.4
    },
    {
        "id":  "node_daily_trigger_1",
        "name":  "Daily Trigger",
        "type":  "n8n-nodes-base.scheduleTrigger",
        "position":  [
                         -200,
                         300
                     ],
        "parameters":  {
                           "rule":  {
                                        "interval":  [
                                                         {
                                                             "field":  "cronExpression",
                                                             "expression":  "0 8 * * 1-5"
                                                         }
                                                     ],
                                        "timezone":  "America/Los_Angeles"
                                    }
                       },
        "typeVersion":  1
    },
    {
        "id":  "node_daily_trigger_1",
        "name":  "Daily Trigger",
        "type":  "n8n-nodes-base.scheduleTrigger",
        "typeVersion":  1,
        "position":  [
                         -200,
                         300
                     ],
        "parameters":  {
                           "rule":  {
                                        "interval":  [
                                                         {
                                                             "expression":  "0 8 * * 1-5",
                                                             "field":  "cronExpression"
                                                         }
                                                     ],
                                        "timezone":  "America/Los_Angeles"
                                    }
                       }
    }
]
'::jsonb
WHERE id = 'aec905p2HrGmJYHG';
