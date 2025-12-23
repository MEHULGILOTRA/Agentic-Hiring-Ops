from typing import List, Optional, Tuple
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from datetime import datetime
import uuid

from app.models import Conversation, Candidate
from app.schemas import ChatMessage, ChatResponse, ConversationHistory
from app.gcloud.gemini_wrapper import GeminiLLM
from app.config import cfg
from app.core.logger import setup_logger
from app.exceptions import DatabaseError, LLMError

logger = setup_logger(__name__)


class ConversationService:
    
    def __init__(self, session: AsyncSession):
        self.session = session
        try:
            self.llm = GeminiLLM(model=cfg.routing_model, api_key=cfg.google_api_key)
        except Exception as e:
            logger.error(f"Failed to initialize LLM for conversations: {e}")
            raise
    
    async def chat(
        self,
        message: ChatMessage,
        candidate: Optional[Candidate] = None
    ) -> ChatResponse:
        try:
            session_id = message.session_id or str(uuid.uuid4())
            
            conversation_history = await self._get_conversation_history(
                session_id, candidate.id if candidate else None
            )
            
            context = self._build_context(candidate, conversation_history)
            
            agent_response = await self._generate_response(
                message.message, context, conversation_history
            )
            
            conversation = await self._save_conversation(
                session_id=session_id,
                candidate_id=candidate.id if candidate else None,
                user_message=message.message,
                agent_response=agent_response,
                context=context
            )
            
            logger.info(
                "Chat conversation completed",
                extra={
                    "session_id": session_id,
                    "candidate_id": candidate.id if candidate else None
                }
            )
            
            return ChatResponse(
                agent_response=agent_response,
                candidate_id=candidate.id if candidate else None,
                conversation_id=conversation.id,
                session_id=session_id
            )
            
        except Exception as e:
            logger.error(f"Chat failed: {e}")
            raise DatabaseError("chat", e)
    
    async def _get_conversation_history(
        self,
        session_id: str,
        candidate_id: Optional[int] = None
    ) -> List[ConversationHistory]:
        try:
            statement = (
                select(Conversation)
                .where(Conversation.session_id == session_id)
                .order_by(Conversation.created_at.asc())
                .limit(10)
            )
            
            if candidate_id:
                statement = statement.where(Conversation.candidate_id == candidate_id)
            
            result = await self.session.execute(statement)
            conversations = result.scalars().all()
            
            history = []
            for conv in conversations:
                history.append(ConversationHistory(
                    role="user",
                    content=conv.user_message,
                    timestamp=conv.created_at
                ))
                
                if conv.agent_response:
                    history.append(ConversationHistory(
                        role="assistant",
                        content=conv.agent_response,
                        timestamp=conv.created_at
                    ))
            
            return history
            
        except Exception as e:
            logger.warning(f"Failed to fetch conversation history: {e}")
            return []
    
    def _build_context(
        self,
        candidate: Optional[Candidate],
        history: List[ConversationHistory]
    ) -> str:
        context_parts = []
        
        if candidate:
            context_parts.append(f"Candidate Name: {candidate.name}")
            context_parts.append(f"Email: {candidate.email or 'N/A'}")
            
            if candidate.phone:
                context_parts.append(f"Phone: {candidate.phone}")
            
            if candidate.skills:
                context_parts.append(f"Skills: {candidate.skills}")
            
            if candidate.experience_years:
                context_parts.append(f"Experience: {candidate.experience_years} years")
            
            if candidate.education:
                context_parts.append(f"Education: {candidate.education}")
            
            if candidate.resume_text:
                resume_preview = candidate.resume_text[:1000]
                context_parts.append(f"\nResume Preview:\n{resume_preview}...")
        
        if history:
            context_parts.append("\nRecent Conversation History:")
            for item in history[-6:]:
                role = "User" if item.role == "user" else "Assistant"
                context_parts.append(f"{role}: {item.content[:200]}")
        
        return "\n".join(context_parts)
    
    async def _generate_response(
        self,
        user_message: str,
        context: str,
        history: List[ConversationHistory]
    ) -> str:
        prompt = f"""You are a professional hiring assistant helping with candidate evaluation.

Context:
{context}

Current Question: {user_message}

Instructions:
- Provide helpful, accurate answers based on the available information
- If the information is not available, clearly state that
- Be concise and professional
- Use the conversation history for context
- Do not make assumptions beyond available data

Response:"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            return response.strip()
            
        except Exception as e:
            logger.error(f"Response generation failed: {e}")
            raise LLMError("generate_response", e)
    
    async def _save_conversation(
        self,
        session_id: str,
        candidate_id: Optional[int],
        user_message: str,
        agent_response: str,
        context: str
    ) -> Conversation:
        try:
            conversation = Conversation(
                session_id=session_id,
                candidate_id=candidate_id,
                user_message=user_message,
                agent_response=agent_response,
                context=context[:5000],
                created_at=datetime.utcnow()
            )
            
            self.session.add(conversation)
            await self.session.commit()
            await self.session.refresh(conversation)
            
            logger.info(f"Conversation saved: {conversation.id}")
            return conversation
            
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to save conversation: {e}")
            raise DatabaseError("save_conversation", e)
    
    async def get_conversation_summary(
        self,
        session_id: str
    ) -> str:
        try:
            history = await self._get_conversation_history(session_id)
            
            if not history:
                return "No conversation history available."
            
            summary_parts = [
                f"Conversation Summary (Session: {session_id})",
                f"Total Messages: {len(history)}",
                "\nKey Points:"
            ]
            
            for idx, item in enumerate(history[-5:], 1):
                role = "User" if item.role == "user" else "Assistant"
                summary_parts.append(f"{idx}. {role}: {item.content[:100]}...")
            
            return "\n".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Failed to generate conversation summary: {e}")
            return "Unable to generate summary."
    
    async def clear_conversation_history(
        self,
        session_id: str
    ) -> bool:
        try:
            statement = (
                select(Conversation)
                .where(Conversation.session_id == session_id)
            )
            
            result = await self.session.execute(statement)
            conversations = result.scalars().all()
            
            for conv in conversations:
                await self.session.delete(conv)
            
            await self.session.commit()
            
            logger.info(f"Cleared {len(conversations)} conversations for session {session_id}")
            return True
            
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to clear conversation history: {e}")
            return False
