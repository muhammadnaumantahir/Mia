# Mia
Phase 1 follows Nina's desktop chat navigation and SPS manifest 1.2.0 (de5ee64). Only local chat is wired. Chats, settings, tasks and notes persist in local browser storage. Voice currently tests input levels only. The SPS tree shows structure only. Empty packages reserve future ownership.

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
