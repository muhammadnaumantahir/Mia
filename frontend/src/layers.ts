export default [
  {
    layer_id: "L1",
    name: "Software DNA",
    responsibility: "System identity, invariants and capability contracts.",
    key: "software_dna",
    subcomponents: [
      {
        key: "system_identity",
        subcomponents: [],
      },
      {
        key: "invariants",
        subcomponents: [],
      },
      {
        key: "module_discovery",
        subcomponents: [],
      },
      {
        key: "capability_model",
        subcomponents: [],
      },
      {
        key: "capability_registry",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L2",
    name: "Governance",
    responsibility: "Risk, policy, authorization, approval and rollback gates.",
    key: "governance",
    subcomponents: [
      {
        key: "policy_management",
        subcomponents: [],
      },
      {
        key: "risk_assessment",
        subcomponents: [],
      },
      {
        key: "authorization",
        subcomponents: [
          {
            key: "voice",
            subcomponents: [],
          },
        ],
      },
      {
        key: "approval_gates",
        subcomponents: [],
      },
      {
        key: "rollback_controls",
        subcomponents: [
          {
            key: "checkpoints",
            subcomponents: [],
          },
          {
            key: "project_journal",
            subcomponents: [],
          },
        ],
      },
    ],
  },
  {
    layer_id: "L3",
    name: "Cognitive",
    responsibility:
      "Interprets intent, reasons and plans through the Brain boundary.",
    key: "cognitive",
    subcomponents: [
      {
        key: "intent_interpretation",
        subcomponents: [
          {
            key: "voice",
            subcomponents: [
              {
                key: "wake_phrase",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "reasoning",
        subcomponents: [],
      },
      {
        key: "task_planning",
        subcomponents: [
          {
            key: "agenda",
            subcomponents: [
              {
                key: "exchange",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "brain_integration",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L4",
    name: "Knowledge",
    responsibility:
      "Project facts, code relationships, snapshots and validation knowledge.",
    key: "knowledge",
    subcomponents: [
      {
        key: "project_knowledge",
        subcomponents: [
          {
            key: "index",
            subcomponents: [],
          },
          {
            key: "semantic",
            subcomponents: [],
          },
        ],
      },
      {
        key: "context_retrieval",
        subcomponents: [
          {
            key: "personal_memory",
            subcomponents: [
              {
                key: "recall",
                subcomponents: [],
              },
            ],
          },
          {
            key: "federated",
            subcomponents: [],
          },
        ],
      },
      {
        key: "snapshot_management",
        subcomponents: [
          {
            key: "vision",
            subcomponents: [
              {
                key: "documents",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "validation_knowledge",
        subcomponents: [],
      },
      {
        key: "code_knowledge_graph",
        subcomponents: [
          {
            key: "parsing",
            subcomponents: [],
          },
          {
            key: "indexing",
            subcomponents: [],
          },
          {
            key: "storage",
            subcomponents: [],
          },
          {
            key: "relationships",
            subcomponents: [],
          },
          {
            key: "queries",
            subcomponents: [],
          },
        ],
      },
    ],
  },
  {
    layer_id: "L5",
    name: "Experience",
    responsibility:
      "Execution outcomes, traces, disagreements and feedback evidence.",
    key: "experience",
    subcomponents: [
      {
        key: "execution_outcomes",
        subcomponents: [],
      },
      {
        key: "execution_traces",
        subcomponents: [],
      },
      {
        key: "disagreement_records",
        subcomponents: [],
      },
      {
        key: "feedback_evidence",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L6",
    name: "Meta-Learning",
    responsibility:
      "Evaluates capability evidence and selects learning strategies.",
    key: "meta_learning",
    subcomponents: [
      {
        key: "capability_evaluation",
        subcomponents: [],
      },
      {
        key: "evidence_analysis",
        subcomponents: [],
      },
      {
        key: "strategy_selection",
        subcomponents: [],
      },
      {
        key: "learning_records",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L7",
    name: "Adaptation",
    responsibility:
      "Adjusts existing behavior without adding new executable logic.",
    key: "adaptation",
    subcomponents: [
      {
        key: "configuration_adaptation",
        subcomponents: [
          {
            key: "inference",
            subcomponents: [
              {
                key: "low_memory",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "environment_adaptation",
        subcomponents: [],
      },
      {
        key: "behavior_adjustment",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L8",
    name: "Evolution",
    responsibility:
      "Proposes, creates and improves governed, versioned capabilities.",
    key: "evolution",
    subcomponents: [
      {
        key: "growth_decision",
        subcomponents: [],
      },
      {
        key: "capability_creation",
        subcomponents: [],
      },
      {
        key: "capability_composition",
        subcomponents: [],
      },
      {
        key: "capability_improvement",
        subcomponents: [],
      },
      {
        key: "self_programming",
        subcomponents: [
          {
            key: "proposals",
            subcomponents: [],
          },
          {
            key: "cycle",
            subcomponents: [],
          },
          {
            key: "project",
            subcomponents: [
              {
                key: "scope",
                subcomponents: [],
              },
            ],
          },
        ],
      },
    ],
  },
  {
    layer_id: "L9",
    name: "Verification",
    responsibility: "Checks behavior, sandbox policy and quality of evidence.",
    key: "verification",
    subcomponents: [
      {
        key: "validation",
        subcomponents: [
          {
            key: "python_source",
            subcomponents: [],
          },
        ],
      },
      {
        key: "sandbox_validation",
        subcomponents: [
          {
            key: "comparison",
            subcomponents: [],
          },
          {
            key: "project",
            subcomponents: [],
          },
        ],
      },
      {
        key: "test_orchestration",
        subcomponents: [
          {
            key: "container",
            subcomponents: [],
          },
        ],
      },
      {
        key: "evidence_quality",
        subcomponents: [],
      },
    ],
  },
  {
    layer_id: "L10",
    name: "Execution",
    responsibility: "Dispatches authorized actions and delivers results.",
    key: "execution",
    subcomponents: [
      {
        key: "action_dispatch",
        subcomponents: [
          {
            key: "desktop",
            subcomponents: [
              {
                key: "input",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "execution_adapters",
        subcomponents: [
          {
            key: "voice",
            subcomponents: [
              {
                key: "wake_session",
                subcomponents: [],
              },
            ],
          },
        ],
      },
      {
        key: "file_operations",
        subcomponents: [
          {
            key: "reversible",
            subcomponents: [],
          },
          {
            key: "patch",
            subcomponents: [],
          },
        ],
      },
      {
        key: "process_control",
        subcomponents: [],
      },
      {
        key: "result_delivery",
        subcomponents: [],
      },
    ],
  },
];
