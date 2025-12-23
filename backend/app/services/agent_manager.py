"""
Central orchestration layer for all AI agent actions.
"""
from typing import Optional, Callable, Awaitable
from pathlib import Path
import json
from app.gcloud.gemini_wrapper import GeminiLLM
from app.config import cfg
from app.core.logger import setup_logger
from app.constants import RESUME_DIR, SCORE_MIN, SCORE_MAX
from app.exceptions import LLMError, ResumeProcessingError

logger = setup_logger(__name__)


class AgentManager:
    """
    Manages all AI-powered operations for the hiring system.
    
    This class provides a centralized interface for:
    - Resume scoring
    - Candidate summarization
    - Question answering from resumes
    - Candidate-to-job matching
    - Streaming responses
    """
    
    def __init__(self):
        """Initialize the AgentManager with the configured LLM."""
        logger.info("Initializing AgentManager", extra={"model": cfg.routing_model})
        
        try:
            self.llm = GeminiLLM(
                model=cfg.routing_model,
                api_key=cfg.google_api_key
            )
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}")
            raise LLMError("initialization", e)
    
    async def score_resume(self, resume_text: str) -> float:
        """
        Score a resume from 0 to 100 based on quality and completeness.
        
        Args:
            resume_text: The candidate's resume content
        
        Returns:
            A score between 0 and 100
        
        Raises:
            LLMError: If scoring fails
        """
        if not resume_text or not resume_text.strip():
            logger.warning("Empty resume text provided for scoring")
            return SCORE_MIN
        
        prompt = self._build_scoring_prompt(resume_text)
        
        logger.info("Scoring resume")
        
        try:
            result = await self.llm.ainvoke(prompt)
            score = float(result.strip())
            
            # Clamp score to valid range
            score = max(SCORE_MIN, min(score, SCORE_MAX))
            
            logger.info(f"Resume scored: {score}")
            return score
            
        except ValueError as e:
            logger.warning(
                f"Failed to parse resume score: {result}",
                extra={"raw_result": result}
            )
            return SCORE_MIN
        except Exception as e:
            logger.error(f"Resume scoring failed: {e}")
            raise LLMError("score_resume", e)
    
    async def index_resume(self, candidate_id: int, text: str) -> Optional[Path]:
        """
        Index a resume by saving it to the filesystem.
        
        Args:
            candidate_id: Unique identifier for the candidate
            text: Resume text content
        
        Returns:
            Path to the saved resume file, or None if text is empty
        
        Raises:
            ResumeProcessingError: If file writing fails
        """
        if not text or not text.strip():
            logger.info(
                "No resume text to index",
                extra={"candidate_id": candidate_id}
            )
            return None
        
        logger.info("Indexing resume", extra={"candidate_id": candidate_id})
        
        try:
            RESUME_DIR.mkdir(parents=True, exist_ok=True)
            resume_file = RESUME_DIR / f"candidate_{candidate_id}.txt"
            resume_file.write_text(text, encoding="utf-8")
            
            logger.info(
                f"Resume indexed successfully: {resume_file}",
                extra={"candidate_id": candidate_id}
            )
            return resume_file
            
        except Exception as e:
            logger.error(f"Failed to index resume: {e}")
            raise ResumeProcessingError(f"Failed to write resume file: {e}")
    
    async def summarize_candidate(
        self,
        user_message: str,
        resume_text: Optional[str] = None
    ) -> str:
        """
        Generate a summary or answer based on candidate information.
        
        Args:
            user_message: The user's question or request
            resume_text: Optional resume content for context
        
        Returns:
            AI-generated response
        
        Raises:
            LLMError: If summarization fails
        """
        prompt = self._build_summary_prompt(user_message, resume_text)
        
        try:
            return await self.llm.ainvoke(prompt)
        except Exception as e:
            logger.error(
                "Summarization failed",
                extra={"error": str(e)}
            )
            return "⚠️ The request could not be processed. Please try again."
    
    async def stream_summary(
        self,
        text: str,
        send_chunk: Callable[[str], Awaitable[None]]
    ) -> None:
        """
        Stream a candidate summary token by token.
        
        Args:
            text: Resume or candidate text to summarize
            send_chunk: Async callback function to send each chunk
        
        Raises:
            LLMError: If streaming fails
        """
        prompt = self._build_streaming_prompt(text)
        
        logger.info("Streaming candidate summary")
        
        try:
            async for chunk in self.llm.llm.astream(prompt):
                if chunk.content:
                    await send_chunk(chunk.content)
        except Exception as e:
            logger.error(f"Streaming failed: {e}")
            raise LLMError("stream_summary", e)
    
    async def answer_from_resume(
        self,
        candidate_name: str,
        candidate_email: Optional[str],
        resume_text: str,
        user_question: str,
    ) -> str:
        """
        Answer a question based strictly on resume content.
        
        Args:
            candidate_name: Name of the candidate
            candidate_email: Email of the candidate (optional)
            resume_text: Resume content
            user_question: User's question
        
        Returns:
            AI-generated answer based on resume
        """
        prompt = self._build_qa_prompt(
            candidate_name,
            candidate_email,
            resume_text,
            user_question
        )
        
        logger.info(
            "Answering question from resume",
            extra={"candidate": candidate_name}
        )
        
        try:
            return await self.llm.ainvoke(prompt)
        except Exception as e:
            logger.error(
                f"Question answering failed: {e}",
                extra={"candidate": candidate_name}
            )
            return "⚠️ The request could not be processed. Please try again."
    
    async def match_candidate_to_jd(
        self,
        candidate_name: str,
        resume_text: str,
        job_description: str,
    ) -> dict:
        """
        Evaluate how well a candidate matches a job description.
        
        Args:
            candidate_name: Name of the candidate
            resume_text: Resume content
            job_description: Job description to match against
        
        Returns:
            Dictionary with 'score' (0-100) and 'reasons' (list of strings)
        """
        prompt = self._build_matching_prompt(resume_text, job_description)
        
        logger.info(
            "Matching candidate to JD",
            extra={"candidate": candidate_name}
        )
        
        try:
            result = await self.llm.ainvoke(prompt)
            
            # Parse JSON response
            match_data = json.loads(result)
            
            # Validate structure
            if "score" not in match_data or "reasons" not in match_data:
                raise ValueError("Invalid response structure")
            
            # Clamp score
            match_data["score"] = max(
                SCORE_MIN,
                min(float(match_data["score"]), SCORE_MAX)
            )
            
            return match_data
            
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(
                f"Failed to parse match result, using default: {e}",
                extra={"candidate": candidate_name}
            )
            
            # Return a reasonable default
            return {
                "score": 50.0,
                "reasons": [
                    "Unable to evaluate match due to processing error",
                    "Please review manually"
                ]
            }
        except Exception as e:
            logger.error(f"Candidate matching failed: {e}")
            raise LLMError("match_candidate_to_jd", e)
    
    # -----------------------------
    # Prompt Builders
    # -----------------------------
    
    def _build_scoring_prompt(self, resume_text: str) -> str:
        """Build the prompt for resume scoring."""
        return f"""You are a hiring assistant.
Score the following resume from 0 to 100 based on:
- Professional experience
- Skills relevance
- Education
- Overall presentation

Return ONLY a number (0-100).

Resume:
{resume_text}
"""
    
    def _build_summary_prompt(
        self,
        user_message: str,
        resume_text: Optional[str]
    ) -> str:
        """Build the prompt for candidate summarization."""
        resume_section = resume_text if resume_text else "No resume available"
        return f"""You are an AI hiring assistant.

Candidate resume:
{resume_section}

User question:
{user_message}

Provide a helpful and concise response.
"""
    
    def _build_streaming_prompt(self, text: str) -> str:
        """Build the prompt for streaming summaries."""
        return f"""Stream a concise professional summary of this resume, highlighting:
- Key skills and expertise
- Years of experience
- Notable achievements
- Education

Resume:
{text}
"""
    
    def _build_qa_prompt(
        self,
        candidate_name: str,
        candidate_email: Optional[str],
        resume_text: str,
        user_question: str
    ) -> str:
        """Build the prompt for resume-based Q&A."""
        return f"""You are a professional hiring assistant.

Candidate Name: {candidate_name}
Email: {candidate_email or "N/A"}

Candidate Resume:
-----------------
{resume_text}

User Question:
--------------
{user_question}

Instructions:
- Answer ONLY using the resume content.
- If the question cannot be answered from the resume, say so clearly.
- Be concise and factual.
- Do not make assumptions beyond what's in the resume.
"""
    
    def _build_matching_prompt(
        self,
        resume_text: str,
        job_description: str
    ) -> str:
        """Build the prompt for candidate-to-JD matching."""
        return f"""You are an expert technical recruiter.

Job Description:
----------------
{job_description}

Candidate Resume:
-----------------
{resume_text}

Task:
1. Score how well this candidate matches the job from 0 to 100.
2. Give 2-3 bullet reasons for the score focusing on:
   - Relevant experience
   - Required skills match
   - Education/certifications
   - Overall fit

Return ONLY valid JSON in this exact format:
{{
  "score": <number 0-100>,
  "reasons": ["reason 1", "reason 2", "reason 3"]
}}
"""
