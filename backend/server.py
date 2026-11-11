import asyncio
from contextlib import suppress
from fastapi import FastAPI, APIRouter, Query, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
import hashlib
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List
import uuid
from datetime import datetime, timezone


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# One entry per collection: every field a route filters, sorts or dedupes on. Add the index in the same edit as the query.
INDEXES: dict[str, list[IndexModel]] = {
    "status_checks": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("timestamp", DESCENDING)], name="timestamp_desc"),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:  # one at a time so a bad spec skips only itself
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index; the log line names what to fix
                logging.getLogger(__name__).error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")  # Ignore MongoDB's _id field
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    
    # Convert to dict and serialize datetime to ISO string for MongoDB
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks(limit: int = Query(20, ge=1, le=100)):
    # Exclude MongoDB's _id field from the query results
    status_checks = await db.status_checks.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit).to_list(limit)
    
    # Convert ISO string timestamps back to datetime objects
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    
    return status_checks

DOWNLOADS_DIR = ROOT_DIR / "downloads"
INSTALLER_NAME = "ADA-Setup.exe"
APP_VERSION = "2.1.0"
_sha_cache: dict = {}


def _installer_parts() -> list[Path]:
    return sorted(DOWNLOADS_DIR.glob(f"{INSTALLER_NAME}.part[0-9][0-9]"))  # stored split: git hosts cap files at 100 MB


def _iter_installer(parts: list[Path]):
    for part in parts:
        with open(part, "rb") as f:
            while block := f.read(1 << 20):
                yield block


def _installer_sha256(parts: list[Path]) -> str:
    key = tuple((p.name, p.stat().st_size, p.stat().st_mtime) for p in parts)
    if _sha_cache.get("key") != key:
        h = hashlib.sha256()
        for block in _iter_installer(parts):
            h.update(block)
        _sha_cache.update(key=key, value=h.hexdigest())
    return _sha_cache["value"]


@api_router.get("/download/info")
async def download_info():
    parts = _installer_parts()
    if not parts:
        return {"available": False, "version": APP_VERSION, "filename": INSTALLER_NAME}
    size = sum(p.stat().st_size for p in parts)
    sha = await asyncio.to_thread(_installer_sha256, parts)
    return {
        "available": True,
        "version": APP_VERSION,
        "filename": INSTALLER_NAME,
        "size_bytes": size,
        "size_mb": round(size / 1e6),
        "sha256": sha,
        "built_at": datetime.fromtimestamp(max(p.stat().st_mtime for p in parts), timezone.utc).isoformat(),
    }


@api_router.api_route("/download/windows", methods=["GET", "HEAD"])
async def download_windows(request: Request):
    parts = _installer_parts()
    if not parts:
        raise HTTPException(status_code=404, detail="Installer is not available yet")
    size = sum(p.stat().st_size for p in parts)
    headers = {"Content-Length": str(size), "Content-Disposition": f'attachment; filename="{INSTALLER_NAME}"'}
    media = "application/vnd.microsoft.portable-executable"
    if request.method == "HEAD":
        return Response(headers=headers, media_type=media)
    return StreamingResponse(_iter_installer(parts), media_type=media, headers=headers)

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def start_index_build():
    app.state.index_task = asyncio.create_task(ensure_indexes())  # background: a big index build must not block boot
    if parts := _installer_parts():
        app.state.sha_task = asyncio.create_task(asyncio.to_thread(_installer_sha256, parts))  # warm checksum for first page load

@app.on_event("shutdown")
async def shutdown_db_client():
    app.state.index_task.cancel()  # stop a build still running before its client closes
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()