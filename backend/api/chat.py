"""
Chat API endpoints for conversational data analysis.
"""
import logging
from typing import List, Dict, Any, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.conversation import Conversation, Message
from app.services.llm_client import LLMClient
from app.services.dataset_processor import DatasetProcessor
from app.utils.exceptions import LLMException, DataProcessingException

logger = logging.getLogger(__name__)

router = APIRouter()


class ChatRequest(BaseModel):
    """Chat request model."""
    message: str
    conversation_id: Optional[str] = None
    dataset_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    """Chat response model."""
    conversation_id: str
    message_id: str
    response: str
    analysis_plan: Optional[str] = None
    generated_code: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class ConversationHistory(BaseModel):
    """Conversation history model."""
    conversation_id: str
    messages: List[Dict[str, Any]]


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Process chat message and generate response with analysis plan and code.
    """
    try:
        llm_client = LLMClient()
        
        # Get or create conversation
        conversation_id = request.conversation_id or str(uuid4())
        
        # Store user message
        user_message = Message(
            conversation_id=conversation_id,
            role="user",
            content=request.message,
            metadata=request.context
        )
        db.add(user_message)
        
        # Get conversation history
        history = await _get_conversation_history(db, conversation_id)
        
        # Get dataset info if provided
        dataset_info = {}
        if request.dataset_id:
            dataset_info = await _get_dataset_info(db, request.dataset_id)
        
        # Generate analysis plan
        analysis_plan = await llm_client.generate_analysis_plan(
            user_message=request.message,
            dataset_info=dataset_info,
            conversation_history=history
        )
        
        # Generate code if analysis is needed
        generated_code = None
        if _should_generate_code(request.message, analysis_plan):
            generated_code = await llm_client.generate_code(
                analysis_plan=analysis_plan,
                dataset_info=dataset_info,
                user_message=request.message,
                conversation_history=history
            )
        
        # Create response
        response_content = f"Plan: {analysis_plan}"
        if generated_code:
            response_content += f"\n\nI'll execute this analysis for you."
        
        # Store assistant response
        assistant_message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=response_content,
            metadata={
                "analysis_plan": analysis_plan,
                "generated_code": generated_code,
                "dataset_id": request.dataset_id
            }
        )
        db.add(assistant_message)
        
        await db.commit()
        
        return ChatResponse(
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            response=response_content,
            analysis_plan=analysis_plan,
            generated_code=generated_code,
            metadata={
                "dataset_info": dataset_info,
                "code_generated": generated_code is not None
            }
        )
        
    except (LLMException, DataProcessingException) as e:
        logger.error(f"Chat processing error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected chat error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/conversations/{conversation_id}/history", response_model=ConversationHistory)
async def get_conversation_history(
    conversation_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get conversation history for a given conversation ID."""
    try:
        history = await _get_conversation_history(db, conversation_id)
        
        return ConversationHistory(
            conversation_id=conversation_id,
            messages=history
        )
        
    except Exception as e:
        logger.error(f"Failed to get conversation history: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve history")


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a conversation and all its messages."""
    try:
        # Delete messages first (due to foreign key)
        await db.execute(
            "DELETE FROM messages WHERE conversation_id = :conv_id",
            {"conv_id": conversation_id}
        )
        
        # Delete conversation
        await db.execute(
            "DELETE FROM conversations WHERE id = :conv_id",
            {"conv_id": conversation_id}
        )
        
        await db.commit()
        
        return {"message": "Conversation deleted successfully"}
        
    except Exception as e:
        logger.error(f"Failed to delete conversation: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete conversation")


async def _get_conversation_history(
    db: AsyncSession, 
    conversation_id: str
) -> List[Dict[str, Any]]:
    """Get conversation history as a list of message dictionaries."""
    
    result = await db.execute(
        """
        SELECT role, content, metadata, created_at 
        FROM messages 
        WHERE conversation_id = :conv_id 
        ORDER BY created_at ASC
        """,
        {"conv_id": conversation_id}
    )
    
    messages = []
    for row in result.fetchall():
        messages.append({
            "role": row.role,
            "content": row.content,
            "metadata": row.metadata,
            "timestamp": row.created_at.isoformat()
        })
    
    return messages


async def _get_dataset_info(db: AsyncSession, dataset_id: str) -> Dict[str, Any]:
    """Get dataset information for context."""
    
    result = await db.execute(
        """
        SELECT filename, rows, columns, column_info, data_types, summary_stats
        FROM datasets 
        WHERE id = :dataset_id
        """,
        {"dataset_id": dataset_id}
    )
    
    row = result.fetchone()
    if not row:
        return {}
    
    return {
        "filename": row.filename,
        "rows": row.rows,
        "columns": row.columns,
        "column_names": list(row.column_info.keys()) if row.column_info else [],
        "data_types": row.data_types or {},
        "summary_stats": row.summary_stats or {},
        "sample_preview": "Dataset loaded and ready for analysis"
    }


def _should_generate_code(message: str, analysis_plan: str) -> bool:
    """Determine if code generation is needed based on message and plan."""
    
    code_keywords = [
        'plot', 'chart', 'graph', 'visualize', 'analyze', 'calculate',
        'correlation', 'distribution', 'summary', 'statistics', 'model',
        'predict', 'test', 'compare', 'filter', 'group'
    ]
    
    message_lower = message.lower()
    plan_lower = analysis_plan.lower()
    
    # Check if message or plan contains analysis keywords
    for keyword in code_keywords:
        if keyword in message_lower or keyword in plan_lower:
            return True
    
    # Don't generate code for simple questions
    simple_keywords = ['what', 'how many', 'explain', 'describe', 'tell me']
    if any(keyword in message_lower for keyword in simple_keywords):
        if not any(keyword in message_lower for keyword in code_keywords):
            return False
    
    return True