# Mia Product Scope (Frozen)

**Approved:** 2026-12-01  
**Repository:** `muhammadnaumantahir/Mia`  
**Default branch:** `main`  
**Decision:** Full product scope approved. Advanced capabilities remain in the roadmap and are delivered in stages.

## Product vision

Mia is a general-purpose personal AI assistant and personal operating assistant, built on the complete ten-layer Self-Programming Software (SPS) framework. It should feel as straightforward to use as a polished Jarvis-style assistant while keeping its advanced intelligence, governance and evolution systems behind a simple experience.

The product is not a calculator, a developer-only dashboard, or merely a chat demo.

## Product capabilities

1. **Intelligent conversation:** natural multi-turn conversations, reasoning, explanations, problem-solving, English, Urdu and Roman Urdu, truthful self-description and continuity.
2. **Voice assistant:** speech input and spoken responses, turn-taking, interruption, push-to-talk, visible microphone state and a wake-word mode with immediate mute/stop controls.
3. **Persistent memory:** source-aware memory of owner preferences, goals, conversations, decisions and projects; inspection, correction, export and deletion controls.
4. **Personal assistance:** tasks, reminders, daily planning, project workspaces, file intelligence, research, workflow automation, notifications, knowledge graph and backup/restore.
5. **Computer control:** permission-scoped browser, Windows application, filesystem and desktop operations with previews, approvals, audit, cancellation and recovery.
6. **Self-programming:** identify capability gaps, propose and generate capabilities, isolate candidate code, validate it, preserve version lineage, request governed activation and support rollback.
7. **Autonomous evolution:** measure real performance, monitor health and resources, run bounded experiments, attribute changes to evidence and report improvements honestly.
8. **3D holographic interaction:** an optional immersive interface that visualizes real listening, thinking, speaking and task states, with an accessible lightweight fallback.
9. **Mia-owned AI gateway:** local-first model access, optional cloud providers, model discovery/routing/fallback and usage controls. Paid inference remains disabled unless explicitly enabled.
10. **Mia Code Graph and observability:** source-backed code relationships, system diagnostics, evolution events and the 30-day experiment infrastructure.

## Canonical SPS architecture

All ten existing SPS layers are preserved. This scope does not add an eleventh layer or remove/rewrite the thesis architecture. The layers remain internal architecture; ordinary users should not need to understand them to operate Mia.

## Experience principles

- **Simple by default:** the main screen is a conversation-first Jarvis-style surface, not a wall of engineering controls.
- **One obvious starting path:** install, launch, connect/select a model, then chat or speak.
- **Advanced controls stay advanced:** provider configuration, memory administration, permissions, connected devices, capability management, Code Graph, diagnostics and Evolution Observatory belong in clearly organized settings/advanced areas.
- **Truthful states:** listening, thinking, speaking, tool execution, approvals and errors must reflect actual runtime state.
- **Safe by design:** no hidden recording, blanket computer permissions, or unrestricted modification of the privileged production runtime.
- **Local-first and free-first:** support local models such as Ollama; cloud and paid services are optional.
- **Windows-first onboarding:** the initial owner-facing installation target is Windows with Python 3.14.10. Compatibility must be proven in CI and on a clean Windows installation before it is described as supported.
- **Staged delivery:** the complete scope remains approved, but capabilities are delivered in dependency-aware milestones. Later capabilities must not clutter or block the first useful conversational experience.

## Main-screen target

The default Mia screen should contain only:
- Mia's central visual/identity, with a lightweight mode and optional 3D holographic mode.
- Conversation transcript and a clear chat composer.
- One primary microphone/voice control.
- Visible Listening, Thinking, Speaking and error states.
- Conversation history.
- A small settings entry point.

The main screen must not expose task boards, capability registries, Code Graph, governance internals, experiment controls or technical setup forms by default.

## First-run and Windows onboarding target

The intended owner flow is:
1. Run a single installer or setup launcher.
2. Mia detects the selected Python 3.14.10 runtime, creates its own environment and installs required dependencies.
3. Mia validates its local setup and presents understandable recovery instructions if anything fails.
4. A first-run wizard helps select a local model (Ollama) or optionally configure an authorized provider.
5. A desktop shortcut or simple launcher starts Mia and opens its main screen.
6. A visible stop action safely shuts Mia down.

The owner should not need to manually edit environment files, understand virtual environments, run multiple terminal commands or configure advanced subsystems for a basic conversation. Developer diagnostics may remain available separately.

## Delivery stages

1. **Foundation and integration:** preserve the ten-layer architecture, integrate the Brain, memory, gateway, voice, permissions and Code Graph, and establish reproducible tests.
2. **Conversational Mia:** deliver a useful, truthful text-and-voice companion with persistent cross-session context and a simple interaction path.
3. **Jarvis experience and onboarding:** simplify the main screen, add the optional holographic experience, and deliver the one-click Windows setup/start/stop flow targeting Python 3.14.10.
4. **Personal assistant:** progressively deliver tasks, reminders, projects, files, research, workflows and notifications.
5. **Secure computer control:** deliver paired/local Windows control and scoped browser, app and file operations with approval and recovery.
6. **Governed self-programming:** deliver capability discovery, sandboxed generation, validation, owner-approved activation, monitoring and rollback; keep unrestricted evolution research isolated from production.
7. **Measured autonomous evolution:** deliver evidence-backed observability and the 30-day experiment; the actual owner-run experiment is a separate owner activity.

The full scope is approved now; this sequence is a delivery plan, not a reduction of scope.

## Acceptance principles

- Do not call a capability complete based only on documentation or a UI placeholder.
- Report implementation, automated test evidence, hosted CI evidence and owner-only Windows/device verification separately.
- Do not claim Python 3.14.10 support until dependency installation, lint, tests and a clean Windows startup have been verified.
- Preserve direct-to-`main` development as the owner's repository workflow; do not create feature branches unless explicitly requested.
- Update the roadmap and status from actual source/test evidence, not optimistic percentages.
