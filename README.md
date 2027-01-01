# Mia

Windows and local browser assistant built on Open Ultron with Nina's ten-layer Self-Programming System (SPS). The Python packages retain their upstream names for compatibility.

## Windows setup

Use Python 3.12, uv and Node.js 22.12 or newer. From the repository root in Command Prompt run

```cmd
uv sync --python 3.12 --extra desktop --extra voice --extra ultron-desktop --extra browser
cd frontend
npm ci
cd ..
Start-Mia.cmd
```

For browser mode run `Start-Mia.cmd web` and open http://localhost:5173/ultron. Use one mode at a time. Keep the server local. External sharing is not enabled by this integration. Review the inherited provider and voice configuration in [upstream notes](docs/UPSTREAM.md) before connecting accounts. The native tray listens for Mia when microphone access is enabled. Some inherited controls, storage and service names still use Ultron.

## Try SPS

In the assistant chat type `/task Buy milk`, then `/tasks`. These commands use the registered task dispatcher and local SQLite database in ~/.mia. Use a private session because the UI can retain chat history. Type `/sps` for layer names. Open action history and expand Mia SPS to inspect the manifest and baseline capabilities.

For isolated research run the following from the root after setup. Use an empty disposable folder. Fixture trials measure software behavior without a live model.

```cmd
.venv\Scripts\python -m nina.sps components
.venv\Scripts\python -m nina.sps run-experiments .mia-research --fixture-model
```

[Status and boundaries](docs/STATUS.md) · [Original notices](NOTICE) · [License](LICENSE)
