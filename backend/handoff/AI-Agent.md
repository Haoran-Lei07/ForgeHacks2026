# Risk Assessment Agent handoff · Forge Hacks 2026

Hi C,

I’m ready to send your agent one confirmed service incident at a time. I’d like to start with one fictional Notes Example job and see a report from your implementation reach the inbox. Run the commands below from `backend/` on the team’s `feature/backend` branch. Please keep your existing model and workflow for the first pass and let me know where our interfaces differ.

## What I’ve completed

I own the watchlist, public catalog ingestion, versioned evidence, scheduling and service matching. My single Monitoring Agent handles ambiguous service mentions. Only explicit domains or verified aliases qualify for your queue. Account Discovery uses local rules.

I also handle retries, duplicate and outdated callbacks, evidence ID checks, subscriber fan-out, feedback and the in-app inbox. You receive a service-level job without recipients, accounts, browsing history or keys. The bundled [mock](../scripts/mock_agent.py) returns a fixed fictional report. Your actual agent still needs to replace it.

## First handoff

1. Feed [job.json](../fixtures/job.json) into your current code and compare your output with [report.json](../fixtures/report.json). The [job schema](job.schema.json) and [report schema](report.schema.json) are generated from the backend. Use the runtime job ID, incident revision and evidence IDs every time.
2. After installing the Python dependencies from the [README](../README.md), check a saved response offline. Replace the second filename with your output. This checks structure and references. You own factual verification.

```powershell
.\.venv\Scripts\python.exe -m scripts.validate_report fixtures/job.json fixtures/report.json
```

3. Run your service on 127.0.0.1 port 8100. For a rehearsal before your service is ready, start the stand-in below in terminal one. Set FORGE_MOCK_ASYNC to 1 before starting it to exercise the callback path.

```powershell
.\.venv\Scripts\python.exe -m uvicorn scripts.mock_agent:app --host 127.0.0.1 --port 8100 --no-access-log --no-proxy-headers
```

4. In terminal two, on the same computer, use a fresh demo database. Open [the demo](http://127.0.0.1:8000/) and add notes.example. One verified report should reach the inbox. A second subscriber should reuse it. Completed jobs are cached, so switching the port after a previous run will not resend them. You can always replay the sample directly against your service without touching the database.

```powershell
$env:FORGE_DEMO_C_PORT = "8100"
.\.venv\Scripts\python.exe demo.py
```

## What I need you to implement

- Accept **POST /internal/v1/analysis-jobs**. Validate the service bearer token and deduplicate on Idempotency-Key, which equals job_id. Local demos use **Bearer demo-c** on both legs. Staging will use HTTPS and a separate private token shared through our deployment secrets.
- Return 200 with a full report within 15 seconds, or 202 with `{"job_id":"<same UUID>"}` and POST the full report to `http://127.0.0.1:8000/internal/v1/analysis-results`. The lease is five minutes. Expect up to four total delivery attempts. Reuse the same result on retries.
- Assess severity and confidence, verify each claim against its cited evidence and give practical English actions. Treat source text as untrusted data. Keep personal_exposure set to unknown. Omit links, HTML and personal breach claims. The UI uses the supplied evidence URLs. Flag insufficient evidence as unclear and unsupported reports as rejected. Only verified reports create alerts. We currently supply one catalog source. Let’s agree on any extra evidence before adding new citation IDs.
- The [API guide](../HANDOFF.md) covers errors and retries. A sample file is useful for offline validation. A successful callback requires a real job ID issued by the running backend.

## Please reply with your current approach

- What stack, model, verification steps and branch are you using today? Which steps already work?
- Does your agent expose HTTP, a function or a queue? What port, endpoint and response shape does it expect? Would you prefer 200 or 202, and what latency do you see?
- Please send one synthetic input and output, any missing fields or blockers, and when we can run the first round trip. Keep credentials out of your reply.

I’ll adapt the backend where we agree on changes and check delivery, duplicate handling and the inbox with you.

Thanks,
August · Backend
