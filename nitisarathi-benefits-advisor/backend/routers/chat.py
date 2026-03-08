"""
Chat API endpoints
Handles message processing and session management using contract-driven orchestrator.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Any
from pydantic import BaseModel, Field

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from backend.dependencies import get_dynamodb, get_settings, SESSIONS_TABLE

router = APIRouter()


# Request/Response Models
class MessageRequest(BaseModel):
    """Chat message request"""
    session_id: str
    message: str
    language: str = "hi"
    is_voice: bool = False


class MessageResponse(BaseModel):
    """Chat message response"""
    session_id: str
    status: str  # PENDING | COMPLETE | ERROR
    response: str
    stage: str
    progress: int = 0
    is_complete: bool = False
    pending_fields: List[str] = Field(default_factory=list)
    final_schemes: Optional[List[dict]] = None
    total_benefit: Optional[int] = None
    documents_required: Optional[List[dict]] = None
    roadmap_steps: Optional[List[dict]] = None
    near_miss_schemes: Optional[List[dict]] = None
    metadata: dict = Field(default_factory=dict)


class SessionCreateRequest(BaseModel):
    """Create new session request"""
    language: str = "hi"
    user_id: Optional[str] = None


class SessionResponse(BaseModel):
    """Session state response"""
    session_id: str
    language: str
    stage: str
    created_at: str
    messages: List[dict] = Field(default_factory=list)
    profile: Optional[dict] = None
    family_graph: Optional[dict] = None
    results: Optional[dict] = None
    is_complete: bool = False


@router.post("/session", response_model=SessionResponse)
async def create_session(request: SessionCreateRequest):
    """Create a new chat session"""
    try:
        session_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        dynamodb = get_dynamodb()
        table = dynamodb.Table(SESSIONS_TABLE)

        session_data = {
            "session_id": session_id,
            "language": request.language,
            "user_id": request.user_id,
            "stage": "INTAKE",
            "created_at": created_at,
            "updated_at": created_at,
            "messages": [],
            "conversation_history": [],
            "profile": {
                "location": {},
                "household": {},
                "family_members": [],
                "preferred_language": request.language
            },
            "pending_fields": [],
            "asked_fields": [],
            "candidate_schemes": [],
            "eligible_schemes": [],
            "final_schemes": [],
            "total_benefit": 0,
            "documents_required": [],
            "explanation": None,
            "family_graph": None,
            "eligibility_result": None,
            "roadmap": None,
            "is_complete": False,
            "ttl": int(datetime.now(timezone.utc).timestamp()) + (24 * 60 * 60)  # 24 hour TTL
        }

        table.put_item(Item=session_data)

        return SessionResponse(
            session_id=session_id,
            language=request.language,
            stage="INTAKE",
            created_at=created_at,
            messages=[],
            profile=session_data["profile"],
            family_graph=None,
            results=None,
            is_complete=False
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create session: {str(e)}")


@router.get("/session/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    """Get session state by ID"""
    try:
        dynamodb = get_dynamodb()
        table = dynamodb.Table(SESSIONS_TABLE)

        response = table.get_item(Key={"session_id": session_id})

        if "Item" not in response:
            raise HTTPException(status_code=404, detail="Session not found")

        item = response["Item"]

        # Build results if complete
        results = None
        if item.get("is_complete") or item.get("stage") == "COMPLETE":
            results = {
                "final_schemes": item.get("final_schemes", []),
                "total_benefit": item.get("total_benefit", 0),
                "documents_required": item.get("documents_required", []),
                "roadmap_steps": item.get("roadmap_steps", []),
                "near_miss_schemes": item.get("near_miss_schemes", []),
                "explanation": item.get("explanation"),
            }

        return SessionResponse(
            session_id=item["session_id"],
            language=item.get("language", "hi"),
            stage=item.get("stage", "INTAKE"),
            created_at=item.get("created_at", ""),
            messages=item.get("messages", []),
            profile=item.get("profile"),
            family_graph=item.get("family_graph"),
            results=results,
            is_complete=item.get("is_complete", False)
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get session: {str(e)}")


@router.post("/message", response_model=MessageResponse)
async def send_message(request: MessageRequest, background_tasks: BackgroundTasks):
    """
    Send a chat message and get response.

    Uses the contract-driven orchestrator to process messages through the agent pipeline.
    Returns PENDING status when more information is needed, COMPLETE when done.
    """
    try:
        from agents.supervisor import Supervisor
        from utils.dynamodb_client import DynamoDBSessionStore
        from utils.scheme_store import SchemeStore

        # Create supervisor with DynamoDB session store and scheme store
        session_store = DynamoDBSessionStore()
        scheme_store = SchemeStore()
        supervisor = Supervisor(session_store=session_store, scheme_store=scheme_store)

        # Process message through supervisor
        result = supervisor.orchestrate(
            session_id=request.session_id,
            user_message=request.message,
            language=request.language
        )

        # Build response
        status = result.get("status", "PENDING")
        is_complete = status == "COMPLETE"

        return MessageResponse(
            session_id=request.session_id,
            status=status,
            response=result.get("response", ""),
            stage=result.get("stage", "INTAKE"),
            progress=result.get("progress", 0),
            is_complete=is_complete,
            pending_fields=result.get("pending_fields", []),
            final_schemes=result.get("final_schemes") if is_complete else None,
            total_benefit=result.get("total_benefit") if is_complete else None,
            documents_required=result.get("documents_required") if is_complete else None,
            roadmap_steps=result.get("roadmap_steps") if is_complete else None,
            near_miss_schemes=result.get("near_miss_schemes") if is_complete else None,
            metadata={
                "reason": result.get("reason"),
                "profile": result.get("profile") if is_complete else None,
                "familyMembers": result.get("profile", {}).get("family_members", [])
                    if result.get("stage") in ["HOUSEHOLD", "COMPLETE"] else None
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.exception(f"Failed to process message: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process message: {str(e)}")


@router.delete("/session/{session_id}")
async def delete_session(session_id: str):
    """Delete a chat session"""
    try:
        dynamodb = get_dynamodb()
        table = dynamodb.Table(SESSIONS_TABLE)

        table.delete_item(Key={"session_id": session_id})

        return {"message": "Session deleted", "session_id": session_id}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete session: {str(e)}")


# Legacy endpoint - DEPRECATED
@router.post("/message/legacy", response_model=MessageResponse)
async def send_message_legacy(request: MessageRequest, background_tasks: BackgroundTasks):
    """
    DEPRECATED: Legacy endpoint for backward compatibility.

    This endpoint now uses the same modern Orchestrator as /message.
    Please migrate to /message endpoint for new integrations.
    """
    import warnings
    warnings.warn(
        "The /message/legacy endpoint is deprecated. Use /message instead.",
        DeprecationWarning,
        stacklevel=2
    )

    # Redirect to modern implementation
    return await send_message(request, background_tasks)
