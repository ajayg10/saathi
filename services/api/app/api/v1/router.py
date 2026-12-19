from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.status import router as status_router
from app.modules.aasra.api import router as aasra_router
from app.modules.saathi.api import router as saathi_router
from app.modules.winter.api.today import router as winter_router
from app.shared.realtime.api import router as realtime_router

api_v1_router = APIRouter()
api_v1_router.include_router(status_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(saathi_router)
api_v1_router.include_router(winter_router)
api_v1_router.include_router(aasra_router)
api_v1_router.include_router(realtime_router)
