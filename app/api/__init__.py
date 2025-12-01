from fastapi import APIRouter

router = APIRouter()

from .routes import report
router.include_router(report.router, tags=["report"]) 
