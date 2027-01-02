# Mia
Phase 1 follows Nina's desktop chat navigation and SPS manifest 1.2.0 (de5ee64). Chats, settings, tasks and notes persist in local browser storage. Voice supports microphone testing, local voice previews and dictation where the browser supports offline recognition. Code graph includes a read-only Python dependency explorer using Nina’s AST parser and OpenUltron graph storage. Empty packages reserve future ownership.

Run git submodule update --init --recursive to populate OpenUltron at 881ddba. Keep upstream LICENSE and NOTICE with derived work. The app does not execute this reference checkout. Port only Nina features into src/mia and frontend in reviewed phases.

## Local development
Use Python 3.11–3.13, Node 22.22+ and running Ollama with a local model. From the root run:

    python -m pip install -r requirements.txt
    python -m uvicorn mia.app:app --app-dir src --port 8765

In a second terminal:

    cd frontend
    npm ci
    npm run dev

Open the displayed local URL. Set the exact installed Ollama tag in Settings. For Tauri development with Rust and native prerequisites, use npx @tauri-apps/cli@2 dev instead of npm run dev. The API proxy is development-only. Packaged desktop transport is pending.

## Desktop views
Settings can discover installed Ollama tags. Core includes local file preview and draft handoff, a searchable manifest, text transformations, default history and local checks. General-purpose generated revisions, live dependency analysis, broader SPS trials and native OS controls are pending. Browser storage is local and unencrypted.

Build frontend, serve frontend/dist on 127.0.0.1 port 5201 and run python tests/ui_smoke.py with Playwright and CHROME pointing to Chromium. The test uses simulated API responses and expects microphone access to be unavailable.

## Brain and model gateway
Settings → Models & API → Brain & routing controls response style, low memory and optional local coding, Urdu and backup tags. Coding terms take precedence over Urdu script. Local order is specialist, primary, backup, skipping duplicates. Compact mode limits history to six messages / 6,000 characters and requests up to 384 output tokens. Recent requests retains 50 metadata records in process memory.

Ollama uses loopback port 11434 and Colibri uses 8000. Use trusted local engines and local weights only. For strict offline Ollama operation disable its cloud features. The gateway cannot control downstream forwarding by an engine.

For optional cloud access set MIA_<PROVIDER>_KEY in the backend environment (uppercase OPENAI, GROQ, OPENROUTER, GEMINI, ANTHROPIC, MISTRAL or DEEPSEEK). Restart the backend. Find models contacts the selected service. Chat confirmation covers the current model and recent conversation. The approval field binds the UI selection, not client authentication. Keep the API on trusted loopback only. Chat streams by default. Settings supports one optional alternate cloud provider per session. Each send confirms both destinations. Retry covers unavailable keys, network failures before output and selected transient HTTP failures. Partial replies are never replayed. Save or delete keys in the native OS vault in Settings. Environment keys override stored keys. No plaintext vault fallback.

Run with PYTHONPATH=src using python -m unittest discover -s tests -p test_chat.py. Provider tests use mock responses and one loopback HTTP fixture. Live model availability and provider-specific model options require separate verification.

## Hands-free voice
Install requirements-voice.txt with pip and set MIA_WHISPER_MODEL to a local multilingual Faster-Whisper model folder (or cache the base model separately). No automatic weight download. Start the backend again. Select a trusted local chat model. Open Voice → Hands-free conversation. Use headphones and a WebM-capable browser. By default all detected utterances, including before wake, are transcribed locally. Whisper temporarily writes the clip and attempts deletion after inference. Optional speaker filtering is described below. Use “Hey Mia” with a question, or speak within eight seconds after the wake phrase. Follow-up window is six seconds. Escape stops capture. Leaving Voice stops capture unless background listening is selected. Spoken answers require an installed local English or Urdu voice.

Adapted OpenUltron 881ddba Faster-Whisper, speech contracts and audio context recovery. See third_party/OpenUltron for upstream terms.

## Personal memory
Settings → Personal memory saves explicitly entered facts to ~/.mia/memory_facts.jsonl in plaintext using the adapted OpenUltron 881ddba store. Opt-in local chat recall uses up to three lexical matches. Cloud requests do not retrieve facts directly, but prior replies may repeat them. Forget removes the saved fact only. There is no automatic extraction or semantic indexing yet.

## Knowledge
Settings → Suggest memories runs the local Ollama extractor on new short user turns. Suggestions stay in session until approved or dismissed. Only approved facts become recallable. Mia Core → Knowledge indexes explicit files under ~/.mia/knowledge.sqlite. Re-index by name to replace. Maximum 8 MB, 200 PDF pages, one million extracted characters, 256 chunks per file. Text PDFs only. Install nomic-embed-text in local Ollama before indexing for hybrid cosine/keyword retrieval. Without embeddings re-index after setup. Search results can be added to a draft for review. The topic graph derives mentions from frequent terms in indexed documents and approved facts, not inferred causal relationships. It is separate from the SPS component tree.

Uses OpenUltron 881ddba memory extractor, chunking, embeddings and graph code adapted under L4. See third_party/OpenUltron.

## Vision
Mia Core → Workspace → Vision accepts one image, a selected PDF page or a browser-approved display capture. A capture stops after one frame. Drag to crop before submitting. Analysis uses the local Ollama endpoint and a user-selected vision model. PDF rendering uses the local backend. The local adapter derives from OpenUltron 881ddba server/vision_mode.py with cloud paths removed.

## Computer control on Windows
Install requirements.txt, set $env:MIA_DESKTOP="1" in PowerShell before launching the backend and keep the API on trusted loopback. Open Mia Core → Desktop. Each operation has a one-use 60-second review followed by a Windows prompt. No model or tool output can directly approve a request. The feature is disabled by default. When enabled, the local API exposes visible window titles to local clients.

Open Calculator, Notepad, Paint, Task Manager, Character Map, System Information, HTTPS addresses and user folders. Focus, click, move the pointer, scroll or send one navigation key to a selected window. Coordinates are client-relative. Typing supports a limited ASCII set in Notepad. Avoid unsaved or sensitive windows. Input may have irreversible effects. Hold Escape to interrupt typing.

Copy or move a supported document or image up to 32 MiB between existing folders under Desktop, Documents and Downloads. No overwrite. Undo is available in the same panel for 60 seconds and checks file identity and content. Native input adapted from OpenUltron 881ddba desktop_control.py. See third_party/OpenUltron.

## Tasks
Local browser tasks support due dates, editing, completion, dismissal and ten-minute snooze. Reminders appear while Mia is open, including overdue items on launch. Edit or share prepares a 30-minute local-time ICS download or opens a single-recipient email draft using Nina's agenda exchange module. No automatic sends or cloud calendar sync.

## Developer Assistant
Mia Core → Developer accepts single UTF-8 Python files up to 32 KB. Import opens a working copy. Open for editing requires browser file-system support and grants access to the chosen file. Inspect source lists syntax, basic findings and test candidates without executing the file. Review edits or a unified patch against the loaded version. Verify the diff before applying. Undo is one level and lasts until the editor closes or another file is opened. Download saved copy exports the last applied version. GitHub navigation only opens the selected repository view.

Run unittest is off by default. For trusted, self-contained unittest files, install Docker, pull python:3.12-slim and enable MIA_DOCKER_TESTS=1 for the backend. The job runs without host mounts or network. A container is not a security guarantee for hostile code. No host execution fallback. The diff parser derives from OpenUltron 881ddba tools/apply_patch.py (see third_party/OpenUltron). Diagnostics, diff rendering and Docker command derive from Nina de5ee64.

After building the frontend, run tests/studio_browser.py with PYTHONPATH=src and CHROME pointing to Chromium. This starts a temporary loopback backend and simulates file handle changes.

## SPS Evolution
Mia Core → Evolution generates a task priority classifier using an installed Ollama coding model. Review the candidate and its checks before activating it. Tasks → Check priority sends only deadlines and completion flags to Mia. Labels reflect the backend clock at check time. The classifier runs through Nina's restricted interpreter and is verified again on use. Try simpler code requests a replacement from the same model. It must pass the checks and use fewer expression tree nodes. This measures code complexity only. A failed check triggers one automatic repair attempt using the failed check names and restricted source when valid. The active version stays in use until explicit approval. Restore revision revalidates and reinstates the previous approved version within the current activation history. Disable clears the active selection. Revision history and generated source persist in ~/.mia/priority.db after disabling. The browser test uses a fixture model response. This workflow covers task priority only.

## Custom text skills
Open Mia Core → Text skills → Custom skills. Name a skill and give two to five different inputs with expected outputs. Find steps searches for a shortest sequence of up to four built-in operations. Check the preview on fresh text before approval. Several sequences may fit the same examples. Add examples to rule out unwanted behavior.

Choose a saved skill to run it on the Enter text field. Improve with examples replaces the steps after review using only the new examples. Undo revision restores the preceding saved version. The browser keeps names and up to ten versions of steps per skill in local storage. Examples are discarded when leaving the screen. No model or server is involved. The composition engine accepts trusted string operations only.

Run `node --test tests/composition.mjs` with Node 24 from the repository root.

## Using text across screens
In Notes, expand Use text. In Tasks, open Edit or share → Use text. Optionally choose a saved skill and check the preview. Each nonblank note line becomes a task, skipping repeated lines and matching open titles. A batch can add up to 100 tasks with up to 500 characters each. A task can be copied to a note. Either screen can append text to a chat draft. Nothing is sent automatically.

## Workflows
In Mia Core → Workflows, build a capability manually or enter a goal and local Ollama model. Only the goal and operation instructions go to the model. Mia validates the proposed steps and retries once if the plan is malformed. Review the operations and run a preview with representative input. Save a manual capability for reuse, or choose a trigger and approve automatic local writes. Load restores a definition. Append steps copies a saved sequence into the current one. Save changes under another name.

- For a checklist, choose New note → create tasks and use lines, trim, unique. Add a multiline note in Notes. Each new line becomes an undated task unless already open.
- For a calculation, use field with argument price followed by sum. Try [{"price":12},{"price":3.5}] as input.
- For reading batches, use chunks with argument 100 and prefix with argument Read followed by a space. Chunking reuses the OpenUltron 881ddba implementation in Mia's knowledge layer.

Manual Add actions trigger enabled workflows while this tab and the local backend are running. Generated items never trigger another workflow. Runs are queued in memory and stop on errors. Closing or reloading loses pending runs. Pause or delete a workflow to stop future runs. Definitions and the last 20 run summaries use browser storage. Use one tab to avoid competing writes.

Capabilities are data pipelines with up to 16 allowlisted operations, 16,000 input characters and 500 rows or 32,000 UTF-8 bytes per intermediate result. No arbitrary Python, shell commands, scheduled jobs or external sends. The sample preview checks execution, not whether the plan meets every intended use.

## Extended desktop setup
From the repository root in the Python environment run

    python -m pip install -r requirements-desktop.txt
    python -m playwright install chromium

Keep the backend on trusted loopback. Desktop actions require Windows and MIA_DESKTOP=1. Use Settings → Models & API for the additional providers adapted from OpenUltron fd61f01. GLM and NVIDIA use MIA_GLM_KEY and MIA_NVIDIA_KEY or the system vault. Claude uses Anthropic. OmniRoute uses 127.0.0.1 port 20128 with optional MIA_OMNIROUTE_KEY. It may forward prompts externally. For a custom OpenAI-compatible provider configure MIA_CUSTOM_BASE with a trusted HTTPS API root including its version path and MIA_CUSTOM_KEY or a vault key. Remove old credentials before changing the destination and restart the backend. Supply a model ID manually if discovery is unsupported.

### Voice and observation
Voice → Voice identification uses the OpenUltron fd61f01 WeSpeaker adapter. Install the [WeSpeaker ResNet34 LM weights](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM) as ~/.mia/voiceid/voxceleb_resnet34_LM.onnx. The adapter checks the upstream pinned checksum. Enroll three four-second clips. Forget voice removes the unencrypted owner.npy embedding. Keep this folder private. With a profile, only matching clips reach hands-free transcription. Clips with less than 0.8 seconds of speech are ignored. Recordings can fool similarity checks. This filter cannot authorize desktop actions. Background listening is opt-in per session and depends on browser microphone and timer policies. Closing Mia ends capture.

In Mia Core → Workspace → Live observation choose a webcam or display. A blank model gives a live preview only. An installed local Ollama vision model receives periodic JPEG frames. Stop sharing with Escape or Stop capture. For webcam open-palm detection place the MediaPipe Gesture Recognizer task bundle at ~/.mia/gesture_recognizer.task. An open palm stops the camera and browser speech synthesis. No automatic model downloads.

### Pilot and system tools
Under Desktop use Monitor system for CPU, memory, disk and available battery readings. Set volume from 0 to 100 and brightness from 5 to 100 on supported displays. List up to 100 folder entries or create a folder under Desktop, Documents or Downloads. Use forward slashes.

Desktop Pilot accepts up to eight reviewed commands for one window, e.g. focus | move 20 30 | click 20 30 | key Tab. Typing remains limited to Notepad. Hold Escape to interrupt before the next input. Earlier operations are not rolled back. Browser Pilot uses a fresh visible Chromium session, e.g. https://example.org | find Example | down. Use link followed by an exact link label for same-origin navigation. It returns a text excerpt and closes. Use trusted pages only. Both modes accept an optional local Ollama model to translate a goal into proposed steps. Verify coordinates, URL and commands before approval. These plans run in order without visual replanning.

## FreeLLMAPI and OmniRoute catalogs
Start your router and configure its provider accounts. In Mia Settings select freellmapi (127.0.0.1:3001/v1) or omniroute (127.0.0.1:20128/v1). Save the unified router key in the system vault or use MIA_FREELLMAPI_KEY or MIA_OMNIROUTE_KEY before starting Mia. OmniRoute also supports a keyless local instance.

Choose Find models to refresh the router's visible catalog. Filter by reported provider or search IDs. The same picker is available for a fallback router. Selecting a model sends its original ID via the router's chat completions API. FreeLLMAPI also supports auto. Provider labels reflect catalog metadata, not a guarantee of which account serves a request. Unified models, aliases and fallback policies are managed by the router. Both routers may forward data externally and require Mia's cloud confirmation. Only chat-compatible models work in this picker.
