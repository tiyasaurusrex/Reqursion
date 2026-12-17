# FastAPI recording demo

Start Reqursion with `docker compose up --build` from the repository root. Create an account and project using the root README, then copy the newly created project's API key.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn
pip install -e ../../sdk-python
export REQURSION_API_KEY='rq_live_your_project_key'
uvicorn app:app --port 9000
```

In another terminal, submit a request:

```sh
curl -X POST http://localhost:9000/api/orders \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer demo-secret' \
  -d '{"product_id":42,"quantity":3,"coupon":"SAVE20"}'
```

The Reqursion middleware redacts credential headers and sends the recording asynchronously to the project associated with `REQURSION_API_KEY`.
