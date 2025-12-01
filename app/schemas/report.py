from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ActionItem(BaseModel):
    owner: str
    action: str
    due: Optional[str] = None
    
class DiarizationSegment(BaseModel):
    start: float
    end: float
    speaker: str
class DiarizationOut(BaseModel):
    segments: List[DiarizationSegment]
    model: Optional[str] = None

class SummaryPayload(BaseModel):
    topics: List[str] = Field(default_factory=list)
    decisions: List[str] = Field(default_factory=list)
    actions: List[ActionItem] = Field(default_factory=list)

class ReportResponse(BaseModel):
    provider: str
    language: str
    transcript: str
    segments: Optional[List[Dict[str, Any]]] = None
    summary: SummaryPayload
    artifacts: Dict[str, str]
    diarization: Optional[DiarizationOut] = None   # <-- add this

