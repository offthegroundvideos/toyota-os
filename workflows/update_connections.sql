UPDATE workflow_entity
SET connections = '{
    "Query Open Work":  {
                            "main":  [
                                         [
                                             {
                                                 "node":  "Shape Planner Input",
                                                 "type":  "main",
                                                 "index":  0
                                             }
                                         ]
                                     ]
                        },
    "Manual Test Node":  {
                             "main":  [
                                          [
                                              {
                                                  "node":  "Set Planner Flags",
                                                  "type":  "main",
                                                  "index":  0
                                              }
                                          ]
                                      ]
                         },
    "Parse Daily Plan":  {
                             "main":  [
                                          [
                                              {
                                                  "node":  "Plan Parse Failed?",
                                                  "type":  "main",
                                                  "index":  0
                                              }
                                          ]
                                      ]
                         },
    "Set Planner Flags":  {
                              "main":  [
                                           [
                                               {
                                                   "node":  "Query Open Work",
                                                   "type":  "main",
                                                   "index":  0
                                               },
                                               {
                                                   "node":  "Manual Test Node",
                                                   "type":  "main",
                                                   "index":  0
                                               }
                                           ]
                                       ]
                          },
    "Build Jack Summary":  {
                               "main":  [
                                            [
                                                {
                                                    "node":  "Send Jack Summary",
                                                    "type":  "main",
                                                    "index":  0
                                                }
                                            ]
                                        ]
                           },
    "Plan Parse Failed?":  {
                               "main":  [
                                            [
                                                {
                                                    "node":  "Log Plan Error",
                                                    "type":  "main",
                                                    "index":  0
                                                }
                                            ],
                                            [
                                                {
                                                    "node":  "Clear Existing Blocks",
                                                    "type":  "main",
                                                    "index":  0
                                                }
                                            ]
                                        ]
                           },
    "Build Daily Plan AI":  {
                                "main":  [
                                             [
                                                 {
                                                     "node":  "Parse Daily Plan",
                                                     "type":  "main",
                                                     "index":  0
                                                 }
                                             ]
                                         ]
                            },
    "Queue Planner Draft":  {
                                "main":  [
                                             [
                                                 {
                                                     "node":  "Log Planner Queue Creation",
                                                     "type":  "main",
                                                     "index":  0
                                                 }
                                             ]
                                         ]
                            },
    "Shape Planner Input":  {
                                "main":  [
                                             [
                                                 {
                                                     "node":  "Build Daily Plan AI",
                                                     "type":  "main",
                                                     "index":  0
                                                 }
                                             ]
                                         ]
                            },
    "Clear Existing Blocks":  {
                                  "main":  [
                                               [
                                                   {
                                                       "node":  "Build Schedule Inserts",
                                                       "type":  "main",
                                                       "index":  0
                                                   }
                                               ]
                                           ]
                              },
    "Extract Planner Draft":  {
                                  "main":  [
                                               [
                                                   {
                                                       "node":  "Queue Planner Draft",
                                                       "type":  "main",
                                                       "index":  0
                                                   }
                                               ]
                                           ]
                              },
    "Find Draft Candidates":  {
                                  "main":  [
                                               [
                                                   {
                                                       "node":  "Generate Customer Drafts?",
                                                       "type":  "main",
                                                       "index":  0
                                                   }
                                               ]
                                           ]
                              },
    "Build Schedule Inserts":  {
                                   "main":  [
                                                [
                                                    {
                                                        "node":  "Insert Schedule Blocks",
                                                        "type":  "main",
                                                        "index":  0
                                                    }
                                                ]
                                            ]
                               },
    "Draft Planner Messages":  {
                                   "main":  [
                                                [
                                                    {
                                                        "node":  "Extract Planner Draft",
                                                        "type":  "main",
                                                        "index":  0
                                                    }
                                                ]
                                            ]
                               },
    "Insert Schedule Blocks":  {
                                   "main":  [
                                                [
                                                    {
                                                        "node":  "Find Draft Candidates",
                                                        "type":  "main",
                                                        "index":  0
                                                    }
                                                ]
                                            ]
                               },
    "Generate Customer Drafts?":  {
                                      "main":  [
                                                   [
                                                       {
                                                           "node":  "Draft Planner Messages",
                                                           "type":  "main",
                                                           "index":  0
                                                       }
                                                   ],
                                                   [
                                                       {
                                                           "node":  "Build Jack Summary",
                                                           "type":  "main",
                                                           "index":  0
                                                       }
                                                   ]
                                               ]
                                  },
    "Log Planner Queue Creation":  {
                                       "main":  [
                                                    [
                                                        {
                                                            "node":  "Build Jack Summary",
                                                            "type":  "main",
                                                            "index":  0
                                                        }
                                                    ]
                                                ]
                                   },
    "Daily Trigger":  {
                          "main":  [
                                       {
                                           "node":  "Set Planner Flags",
                                           "type":  "main",
                                           "index":  0
                                       }
                                   ]
                      }
}
'::jsonb
WHERE id = 'aec905p2HrGmJYHG';
