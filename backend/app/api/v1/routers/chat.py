"""
Chat API router for conversational invoice management with session persistence.
"""
from fastapi import APIRouter, Depends, HTTPException, status as http_status
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid

from app.api.deps import get_current_user, get_db
from app.db.models import User, ChatSession, ChatMessage as ChatMessageModel
from app.db.schemas import (
    ChatSessionCreate,
    ChatSessionUpdate,
    ChatSessionOut,
    ChatSessionsResponse,
    ChatMessageOut,
    ChatMessagesResponse
)
from app.services.workflow.chat_agent import get_chat_agent
from app.core.logging import get_logger
from langchain_openai import ChatOpenAI

logger = get_logger(__name__)

router = APIRouter()


async def generate_session_title(first_message: str) -> str:
    """
    Generate a concise title for a chat session based on the first message.
    Uses GPT-3.5-turbo for quick, cost-effective title generation.
    """
    try:
        llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
        prompt = f"""Generate a very short, concise title (max 5 words) for a chat conversation that starts with this message:

"{first_message}"

Title should be descriptive but brief. Examples:
- "Show pending invoices" -> "Pending Invoices"
- "Approve invoice abc-123" -> "Approve Invoice ABC-123"
- "What is the status?" -> "Invoice Status Check"

Just return the title, nothing else."""
        
        response = llm.invoke(prompt)
        title = response.content.strip().strip('"').strip("'")
        
        # Ensure max length
        if len(title) > 60:
            title = title[:57] + "..."
        
        return title
    except Exception as e:
        logger.error("title_generation_failed", error=str(e))
        # Fallback: use first 50 chars of message
        return first_message[:50] + ("..." if len(first_message) > 50 else "")


async def generate_quick_replies(user_message: str, assistant_response: str) -> list[str]:
    """
    Generate contextual follow-up questions based on the conversation.
    Returns 2-3 relevant quick reply suggestions.
    """
    try:
        llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.7)
        prompt = f"""Based on this conversation about invoice management, suggest 2-3 short, natural follow-up questions the user might ask next.

User asked: "{user_message}"
Assistant replied: "{assistant_response[:300]}..."

Generate specific, actionable follow-up questions. Examples:
- "Show me the invoice details"
- "What's the approval status?"
- "List similar invoices"

Return ONLY the questions, one per line, no numbers or bullets."""
        
        response = llm.invoke(prompt)
        suggestions = [line.strip().strip('"').strip("'") for line in response.content.strip().split('\n') if line.strip()]
        
        # Limit to 3 suggestions and max 60 chars each
        return [s[:60] for s in suggestions[:3]]
    except Exception as e:
        logger.error("quick_replies_generation_failed", error=str(e))
        return []


# Request/Response schemas
class SendMessageRequest(BaseModel):
    """Chat message request."""
    message: str
    session_id: uuid.UUID


class SendMessageResponse(BaseModel):
    """Chat response."""
    response: str
    timestamp: str
    session_id: uuid.UUID
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID
    quick_replies: list[str] = []
    metadata: Optional[dict] = None


# ============================================================================
# SESSION MANAGEMENT ENDPOINTS
# ============================================================================

@router.post("/sessions", response_model=ChatSessionOut, status_code=http_status.HTTP_201_CREATED)
async def create_session(
    session_data: ChatSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new chat session for the current user.
    """
    try:
        # Create new session
        new_session = ChatSession(
            user_id=current_user.id,
            title=session_data.title or "New Conversation",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        
        logger.info("chat_session_created",
                   user_id=str(current_user.id),
                   session_id=str(new_session.id))
        
        # Convert to response model
        return ChatSessionOut(
            id=new_session.id,
            user_id=new_session.user_id,
            title=new_session.title,
            created_at=new_session.created_at,
            updated_at=new_session.updated_at,
            message_count=0,
            last_message_preview=None
        )
        
    except Exception as e:
        db.rollback()
        logger.error("session_creation_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create session: {str(e)}"
        )


@router.get("/sessions", response_model=ChatSessionsResponse)
async def list_sessions(
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all chat sessions for the current user with message counts and previews.
    """
    try:
        # Query sessions with message counts and last message preview
        sessions_query = (
            db.query(
                ChatSession,
                func.count(ChatMessageModel.id).label('message_count'),
                func.max(ChatMessageModel.content).label('last_message')
            )
            .outerjoin(ChatMessageModel, ChatSession.id == ChatMessageModel.session_id)
            .filter(ChatSession.user_id == current_user.id)
            .group_by(ChatSession.id)
            .order_by(desc(ChatSession.updated_at))
            .offset(skip)
            .limit(limit)
        )
        
        results = sessions_query.all()
        
        # Convert to response models
        sessions = []
        for session, msg_count, last_msg in results:
            # Get the actual last message preview (truncated)
            last_preview = None
            if last_msg:
                last_preview = last_msg[:100] + "..." if len(last_msg) > 100 else last_msg
            
            sessions.append(ChatSessionOut(
                id=session.id,
                user_id=session.user_id,
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
                message_count=msg_count or 0,
                last_message_preview=last_preview
            ))
        
        # Get total count
        total = db.query(func.count(ChatSession.id)).filter(
            ChatSession.user_id == current_user.id
        ).scalar()
        
        logger.info("sessions_listed",
                   user_id=str(current_user.id),
                   count=len(sessions))
        
        return ChatSessionsResponse(sessions=sessions, total=total)
        
    except Exception as e:
        logger.error("sessions_list_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list sessions: {str(e)}"
        )


@router.get("/sessions/{session_id}", response_model=ChatSessionOut)
async def get_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific chat session by ID.
    """
    try:
        # Query session with message count
        result = (
            db.query(
                ChatSession,
                func.count(ChatMessageModel.id).label('message_count')
            )
            .outerjoin(ChatMessageModel, ChatSession.id == ChatMessageModel.session_id)
            .filter(ChatSession.id == session_id)
            .filter(ChatSession.user_id == current_user.id)
            .group_by(ChatSession.id)
            .first()
        )
        
        if not result:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        session, msg_count = result
        
        return ChatSessionOut(
            id=session.id,
            user_id=session.user_id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=msg_count or 0,
            last_message_preview=None
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_session_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get session: {str(e)}"
        )


@router.put("/sessions/{session_id}", response_model=ChatSessionOut)
async def update_session(
    session_id: uuid.UUID,
    session_data: ChatSessionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a chat session (e.g., change title).
    """
    try:
        # Get session and verify ownership
        session = db.query(ChatSession).filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Update title
        session.title = session_data.title
        session.updated_at = datetime.utcnow()
        
        db.commit()
        db.refresh(session)
        
        logger.info("session_updated",
                   session_id=str(session_id),
                   new_title=session_data.title)
        
        # Get message count
        msg_count = db.query(func.count(ChatMessageModel.id)).filter(
            ChatMessageModel.session_id == session_id
        ).scalar()
        
        return ChatSessionOut(
            id=session.id,
            user_id=session.user_id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=msg_count or 0,
            last_message_preview=None
        )
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("session_update_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update session: {str(e)}"
        )


@router.delete("/sessions/{session_id}", status_code=http_status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a chat session and all its messages.
    """
    try:
        # Get session and verify ownership
        session = db.query(ChatSession).filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Delete session (cascade will delete messages)
        db.delete(session)
        db.commit()
        
        logger.info("session_deleted",
                   session_id=str(session_id),
                   user_id=str(current_user.id))
        
        return None
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("session_delete_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete session: {str(e)}"
        )


# ============================================================================
# MESSAGE MANAGEMENT ENDPOINTS
# ============================================================================

@router.get("/sessions/{session_id}/messages", response_model=ChatMessagesResponse)
async def get_session_messages(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all messages for a specific chat session.
    """
    try:
        # Verify session exists and belongs to user
        session = db.query(ChatSession).filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Get all messages ordered by timestamp
        messages = db.query(ChatMessageModel).filter(
            ChatMessageModel.session_id == session_id
        ).order_by(ChatMessageModel.timestamp).all()
        
        # Convert to response models
        message_list = [
            ChatMessageOut(
                id=msg.id,
                session_id=msg.session_id,
                role=msg.role,
                content=msg.content,
                timestamp=msg.timestamp,
                metadata=msg.message_metadata
            )
            for msg in messages
        ]
        
        # Get message count
        msg_count = len(messages)
        
        session_out = ChatSessionOut(
            id=session.id,
            user_id=session.user_id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=msg_count,
            last_message_preview=None
        )
        
        logger.info("messages_retrieved",
                   session_id=str(session_id),
                   message_count=len(message_list))
        
        return ChatMessagesResponse(messages=message_list, session=session_out)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_messages_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get messages: {str(e)}"
        )


@router.post("/message", response_model=SendMessageResponse)
async def send_message(
    request: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Send a chat message to the invoice agent.
    
    The agent can:
    - Get invoice information
    - Approve/reject invoices
    - Edit invoice fields
    - List and filter invoices
    - Search for similar cases
    
    Example messages:
    - "Show me all pending accuracy invoices"
    - "Approve invoice abc-123-def"
    - "What's the status of invoice xyz-456?"
    - "Find invoices similar to Acme Corp"
    """
    try:
        # Verify session exists and belongs to user
        session = db.query(ChatSession).filter(
            ChatSession.id == request.session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        logger.info("chat_message_received",
                   user_id=str(current_user.id),
                   session_id=str(request.session_id),
                   message_preview=request.message[:100])
        
        # Save user message to database
        user_message = ChatMessageModel(
            session_id=request.session_id,
            role="user",
            content=request.message,
            timestamp=datetime.utcnow()
        )
        db.add(user_message)
        db.flush()  # Get the ID without committing
        
        # Get chat agent and process message
        agent = get_chat_agent()
        result = agent.chat(
            message=request.message,
            user_id=str(current_user.id),
            session_id=str(request.session_id),
            db=db
        )
        
        # Save assistant response to database
        assistant_message = ChatMessageModel(
            session_id=request.session_id,
            role="assistant",
            content=result["response"],
            timestamp=datetime.utcnow(),
            message_metadata=result.get("metadata")
        )
        db.add(assistant_message)
        
        # Update session timestamp
        session.updated_at = datetime.utcnow()
        
        # Auto-generate title from first message if still "New Conversation"
        message_count = db.query(func.count(ChatMessageModel.id)).filter(
            ChatMessageModel.session_id == request.session_id
        ).scalar()
        
        if message_count <= 2 and session.title == "New Conversation":
            # This is the first message, generate a better title
            new_title = await generate_session_title(request.message)
            session.title = new_title
            logger.info("session_title_generated",
                       session_id=str(request.session_id),
                       title=new_title)
        
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        
        # Generate quick replies asynchronously (don't block on errors)
        quick_replies = []
        try:
            quick_replies = await generate_quick_replies(request.message, result["response"])
        except Exception as e:
            logger.warning("quick_replies_failed", error=str(e))
        
        logger.info("chat_message_processed",
                   user_id=str(current_user.id),
                   session_id=str(request.session_id))
        
        return SendMessageResponse(
            response=result["response"],
            timestamp=result["timestamp"],
            session_id=request.session_id,
            user_message_id=user_message.id,
            assistant_message_id=assistant_message.id,
            quick_replies=quick_replies,
            metadata=result.get("metadata")
        )
        
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.error("chat_message_failed",
                    user_id=str(current_user.id),
                    error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(e)}"
        )
