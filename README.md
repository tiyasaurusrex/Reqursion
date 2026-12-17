# Reqursion

Reqursion captures HTTP interactions from an application, stores them in PostgreSQL, and lets a developer replay a request against an explicitly approved test environment. The dashboard compares the original and replayed responses.

## Local setup

Requirements are Docker with Compose, or Python 3.12+, PostgreSQL and Node.js 18.18+ for manual setup.

```sh
docker compose up --build
```

Open http://localhost:3000 for the dashboard and http://localhost:8000/docs for the API reference. Compose runs migrations before starting the API. The database volume persists across restarts. Local credentials and the default JWT secret are for development only.

For a manual setup, create a PostgreSQL database and set `DATABASE_URL` to a SQLAlchemy URL such as `postgresql+psycopg://user:password@localhost:5432/reqursion`. Set a random `JWT_SECRET` of at least 32 bytes.

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

In another terminal

```sh
cd frontend
npm ci
npm run dev
```

Set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` if the API is elsewhere. Set `CORS_ORIGINS` on the API to the frontend origin.

## Walk through a replay

1. Open the dashboard, sign up, and create a project. Copy the project API key when it appears.
2. Start the example application in another terminal.

   ```sh
   python3 -m venv /tmp/reqursion-demo-venv
   source /tmp/reqursion-demo-venv/bin/activate
   pip install fastapi uvicorn
   pip install -e sdk-python
   export REQURSION_API_KEY='your-project-key'
   uvicorn app:app --app-dir examples/fastapi-demo --port 9000
   ```

3. Send an order and open it under Recordings.

   ```sh
   curl -X POST http://localhost:9000/api/checkout \\
     -H 'Content-Type: application/json' -H 'X-Demo-Session: demo-session' \\
     -d '{"product_id":42,"quantity":3,"coupon":"SAVE20"}'
   ```

4. Start a second copy with the example bug enabled in another terminal using the same virtual environment.

   ```sh
   REQURSION_API_KEY= REQURSION_DEMO_BUG=1 uvicorn app:app --app-dir examples/fastapi-demo --port 9002
   ```

5. In Environments, register an agent and save its one-time token. Create an environment for that agent with base URL `http://127.0.0.1:9002`. Allow POST for this demo.
6. Copy `agent/config.example.json` to a local file. Replace `ENVIRONMENT_UUID` with the environment ID shown in the dashboard and set the same base URL. Include POST in the local allowed methods. Keep this file private if it contains credentials.
7. Start the agent from the repository root.

   ```sh
   pip install -e agent
   export REQURSION_URL='http://localhost:8000'
   export REQURSION_AGENT_TOKEN='your-agent-token'
   reqursion-agent login
   reqursion-agent start --config /path/to/agent-config.json
   ```

8. Open the recording, choose the environment, and confirm the POST replay. The replay run shows the original 200 response, the example 500 response, and the changed JSON fields.

## Components

- `backend/` contains the FastAPI API, SQLAlchemy models, and Alembic migrations.
- `frontend/` contains the Next.js dashboard and account pages.
- `sdk-python/` contains the ASGI middleware for FastAPI and other ASGI applications.
- `sdk-node/` contains Express middleware.
- `agent/` contains the local replay CLI and HTTP executor.
- `examples/` contains sample applications and `docs/` contains integration and security guidance.

See [Python and Node integration](docs/integrations.md), [Ingestion API](docs/ingestion-api.md), and [Replay and security](docs/replay.md).

## Current limits

Recording is best effort. Queue overflow, unavailable ingestion, streaming responses, and oversized bodies can result in missing data. HTTP replay cannot restore databases, external services, or the original application state. Replaying writes can have real side effects. Recordings are retained until explicitly deleted. No automatic retention policy is enabled. The local setup is intended for development.
