"""
Pipeline API endpoints (LEGACY)
Full eligibility pipeline orchestration using legacy Supervisor agent

DEPRECATED: This endpoint uses legacy agents for backward compatibility.
For new integrations, use the /api/chat/message endpoint which uses the modern Orchestrator.
"""
from typing import Optional, List
from pydantic import BaseModel, Field

from fastapi import APIRouter, HTTPException, BackgroundTasks
from backend.dependencies import get_dynamodb, SESSIONS_TABLE

router = APIRouter()

# Request/Response Models
class PipelineRunRequest(BaseModel):
    """Run pipeline request"""
    session_id: str
    start_stage: str = "LOGIC"  # LOGIC, STRATEGIST, DOC_OPTIMIZER, OUTPUT

class PipelineStageResult(BaseModel):
    """Result from a pipeline stage"""
    stage: str
    status: str
    result: Optional[dict] = None
    error: Optional[str] = None

class PipelineRunResponse(BaseModel):
    """Pipeline run response"""
    session_id: str
    status: str
    current_stage: str
    stages_completed: List[str] = Field(default_factory=list)
    results: Optional[dict] = None
    error: Optional[str] = None

class PipelineStatusResponse(BaseModel):
    """Pipeline status response"""
    session_id: str
    status: str
    current_stage: str
    progress: int
    stages_completed: List[str] = Field(default_factory=list)
    estimated_time_remaining: Optional[int] = None

@router.post("/run", response_model=PipelineRunResponse)
async def run_pipeline(request: PipelineRunRequest, background_tasks: BackgroundTasks):
    """Run the eligibility pipeline"""
    try:
        from agents.legacy.supervisor import SupervisorAgent as Supervisor
        from utils.dynamodb_client import get_session as db_get_session

        # Verify session exists
        session = db_get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Verify family graph is complete
        if not session.get("family_graph"):
            raise HTTPException(
                status_code=400,
                detail="Family data collection not complete"
            )

        # Run pipeline (start_stage is deprecated - pipeline always runs from current session state)
        supervisor = Supervisor()
        result = supervisor.orchestrate_pipeline(session_id=request.session_id)

        return PipelineRunResponse(
            session_id=request.session_id,
            status=result.get("status", "completed"),
            current_stage=result.get("current_stage", "COMPLETE"),
            stages_completed=result.get("stages_completed", []),
            results=result.get("results"),
            error=result.get("error")
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {str(e)}")

@router.post("/run-async")
async def run_pipeline_async(request: PipelineRunRequest, background_tasks: BackgroundTasks):
    """Run pipeline asynchronously in background"""
    try:
        from utils.dynamodb_client import get_session as db_get_session, update_session as db_update_session

        # Verify session
        session = db_get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Update status to running
        db_update_session(
            session_id=request.session_id,
            agent="supervisor",
            data={"pipeline_status": "RUNNING", "stage": request.start_stage}
        )

        # Add pipeline task to background
        background_tasks.add_task(
            run_pipeline_background,
            request.session_id,
            request.start_stage
        )

        return {
            "session_id": request.session_id,
            "status": "started",
            "message": "Pipeline started in background. Check /pipeline/status for progress."
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start pipeline: {str(e)}")

async def run_pipeline_background(session_id: str, start_stage: str):
    """Background task to run pipeline (start_stage is deprecated)"""
    from agents.legacy.supervisor import SupervisorAgent as Supervisor
    from utils.dynamodb_client import update_session as db_update_session

    try:
        supervisor = Supervisor()
        result = supervisor.orchestrate_pipeline(session_id=session_id)

        db_update_session(
            session_id=session_id,
            agent="supervisor",
            data={
                "pipeline_status": "COMPLETE",
                "pipeline_result": result
            }
        )

    except Exception as e:
        db_update_session(
            session_id=session_id,
            agent="supervisor",
            data={
                "pipeline_status": "FAILED",
                "pipeline_error": str(e)
            }
        )

@router.get("/status/{session_id}", response_model=PipelineStatusResponse)
async def get_pipeline_status(session_id: str):
    """Get current pipeline status"""
    try:
        dynamodb = get_dynamodb()
        table = dynamodb.Table(SESSIONS_TABLE)

        response = table.get_item(Key={"session_id": session_id})

        if "Item" not in response:
            raise HTTPException(status_code=404, detail="Session not found")

        item = response["Item"]

        # Calculate progress
        stage_progress = {
            "INTAKE": 20,
            "LOGIC": 40,
            "STRATEGIST": 60,
            "DOC_OPTIMIZER": 80,
            "OUTPUT": 90,
            "COMPLETE": 100
        }

        current_stage = item.get("stage", "INTAKE")
        progress = stage_progress.get(current_stage, 0)

        # Determine completed stages
        all_stages = ["INTAKE", "LOGIC", "STRATEGIST", "DOC_OPTIMIZER", "OUTPUT"]
        current_idx = all_stages.index(current_stage) if current_stage in all_stages else -1
        stages_completed = all_stages[:current_idx] if current_idx > 0 else []

        return PipelineStatusResponse(
            session_id=session_id,
            status=item.get("pipeline_status", "idle"),
            current_stage=current_stage,
            progress=progress,
            stages_completed=stages_completed,
            estimated_time_remaining=None
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")

@router.get("/results/{session_id}")
async def get_pipeline_results(session_id: str):
    """Get full pipeline results"""
    try:
        dynamodb = get_dynamodb()
        table = dynamodb.Table(SESSIONS_TABLE)

        response = table.get_item(Key={"session_id": session_id})

        if "Item" not in response:
            raise HTTPException(status_code=404, detail="Session not found")

        item = response["Item"]

        if item.get("stage") != "COMPLETE":
            raise HTTPException(
                status_code=400,
                detail="Pipeline not complete"
            )

        return {
            "session_id": session_id,
            "eligibility_result": item.get("eligibility_result"),
            "roadmap": item.get("roadmap"),
            "documents": {
                "benefit_card_url": item.get("benefit_card_url"),
                "roadmap_pdf_url": item.get("roadmap_pdf_url"),
                "summary": item.get("text_summary")
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get results: {str(e)}")
