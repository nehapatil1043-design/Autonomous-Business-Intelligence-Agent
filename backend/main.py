"""FastAPI application.  Run:  uvicorn backend.main:app --reload   → docs at /docs"""
import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from backend.routes.api import router
from utils.logger import get_logger
log = get_logger("backend")

app = FastAPI(title="Autonomous Business Intelligence Agent API", version="1.0.0",
              description="Multi-agent BI platform. All data is synthetic unless you upload your own.")
app.include_router(router)

@app.middleware("http")
async def timing(request: Request, call_next):
    t = time.time()
    try: resp = await call_next(request)
    except Exception as e:  # last-resort handler: never leak stack traces
        log.exception("unhandled error on %s", request.url.path); return JSONResponse({"detail": "Internal server error"}, status_code=500)
    log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, resp.status_code, (time.time() - t) * 1000); return resp

@app.get("/")
def root(): return {"name": app.title, "docs": "/docs", "health": "/api/health"}
