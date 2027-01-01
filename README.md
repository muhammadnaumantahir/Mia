# Mia
Phase 1 follows Nina's desktop chat navigation and SPS manifest 1.2.0 (de5ee64). Chats, settings, tasks and notes persist in local browser storage. Voice supports microphone testing, local voice previews and dictation where the browser supports offline recognition. The SPS tree shows structure only. Empty packages reserve future ownership.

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
Settings can discover installed Ollama tags. Core includes local file preview and draft handoff, a searchable manifest, text transformations, default history and local checks. Generated revisions, live dependency analysis, SPS trials and native OS controls are pending. Browser storage is local and unencrypted.

Build frontend, serve frontend/dist on 127.0.0.1 port 5201 and run python tests/ui_smoke.py with Playwright and CHROME pointing to Chromium. The test uses simulated API responses and expects microphone access to be unavailable.
