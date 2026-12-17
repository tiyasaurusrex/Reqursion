import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from reqursion import ReqursionMiddleware

app = FastAPI()
key = os.environ.get("REQURSION_API_KEY")
if key:
    app.add_middleware(ReqursionMiddleware, api_key=key,
        endpoint=os.environ.get("REQURSION_ENDPOINT", "http://localhost:8000/api/v1/recordings"),
        session_id=lambda scope: dict(scope.get("headers", [])).get(b"x-demo-session", b"").decode("latin-1") or None)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/products")
def products():
    return [{"id": 42, "name": "Notebook", "price": 1000}]

@app.post("/api/cart")
def cart(order: dict):
    return {"items": [order]}

@app.post("/api/orders")
@app.post("/api/checkout")
def create_order(order: dict):
    if os.environ.get("REQURSION_DEMO_BUG") == "1" and order.get("coupon") == "SAVE20":
        return JSONResponse(status_code=500, content={"status": "failed", "reason": "Coupon validation failed"})
    return {"order_id": 1042, "status": "success", "total": 800 if order.get("coupon") == "SAVE20" else 1000}

@app.get("/api/orders/{order_id}")
def get_order(order_id: int):
    return {"order_id": order_id, "status": "success"}
