# Test Mia with Google Gemini's Free Tier

Mia can use Google Gemini as an optional cloud provider while keeping Ollama available for local inference. Gemini is not open source; Google offers a limited Free Tier for selected models through the Gemini API.

## Configure the key

1. Open [Google AI Studio API keys](https://aistudio.google.com/app/apikey) and create a Gemini API key.
2. Start Mia and open **Advanced → AI Gateway** (or visit `http://127.0.0.1:8765/gateway`).
3. Confirm AI Studio shows **Free Tier** and that billing is not enabled for the project.
4. In **Google Gemini · free-tier testing**, tick the Free Tier confirmation, paste the key and choose **Save key & connect**.
5. Mia stores the key in the operating-system credential manager (Windows Credential Manager on Windows). The key is not written to Mia's project files or SQLite database and is never returned to the page.
6. Use **Discover models** and check that a model appears with Free Tier eligibility. Then enable it and give it a preference in the model registry.

## Free-tier and cost safeguards

- Mia currently marks only these model IDs as free-tier eligible: `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, and `gemini-3.1-flash-lite`.
- Models outside the allowlist are not exposed to Mia at all, even if paid routing is enabled elsewhere. The allowlist is intentionally conservative and must be reviewed against [Google's current Gemini API pricing page](https://ai.google.dev/gemini-api/docs/pricing) when models or pricing change.
- Google's Free Tier is limited to selected models and quota limits. Free-tier availability is project/account-dependent; a valid API key does not guarantee Free Tier access. Mia requires an explicit owner confirmation that the project shows Free Tier and has no billing enabled, but it cannot independently verify Google's billing tier. Confirm the project tier and current limits in AI Studio before testing.
- Mia keeps `MIA_ALLOW_PAID=false` by default. Models outside Mia's allowlist are not eligible for free routing, and paid fallback is not enabled by this setup. Do not enable billing or paid routing for this test.
- Google states that Free Tier content may be used to improve its products. Do not send private, sensitive or confidential conversations to the cloud provider. Use Ollama for those conversations.
- Google may return authentication, project eligibility, quota or rate-limit errors. Mia surfaces these as provider errors; it does not silently upgrade the request to paid inference.

## Remove the key

Use **Remove key** on the AI Gateway page. Mia deletes the saved OS credential and unregisters Gemini from the running process. Restarting Mia also reloads configured credentials from the OS credential manager.

## Technical notes

Mia uses Google's OpenAI-compatible endpoint at `https://generativelanguage.googleapis.com/v1beta/openai/` with the required Bearer authorization header. The adapter is limited to conversation-only calls at this stage; Gemini tool calling is not enabled. The key is sent only from Mia's local server to Google, never directly from the browser to Google.

This is a test integration, not a claim that a live Google request has succeeded. A real key and an eligible Free Tier project are required for live verification.
