from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from typing import Optional, List
from pathlib import Path
from datetime import datetime
import json

from app.models import Candidate
from app.schemas import CandidateCreate
from app.services.agent_manager import AgentManager
from app.services.resume_parser import ResumeParser
from app.constants import RESUME_DIR
from app.core.logger import setup_logger
from app.exceptions import CandidateNotFoundError, DatabaseError, AppException

logger = setup_logger(__name__)


class CandidateService:
    
    def __init__(self, session: AsyncSession, agent_manager: AgentManager):
        self.session = session
        self.agent_manager = agent_manager
        self.parser = ResumeParser()
    
    async def create_candidate(
        self,
        payload: CandidateCreate,
        auto_parse: bool = True
    ) -> Candidate:
        try:
            existing = await self._check_duplicate_email(payload.email)
            if existing:
                raise AppException(
                    message=f"Candidate with email {payload.email} already exists",
                    status_code=409,
                    details={"email": payload.email, "existing_id": existing.id}
                )
            
            parsed_data = None
            if auto_parse and payload.resume_text:
                try:
                    parsed_data = await self.parser.parse_resume(payload.resume_text)
                    
                    if not payload.phone and parsed_data.get("phone"):
                        payload.phone = parsed_data["phone"]
                    
                    if not payload.skills and parsed_data.get("skills"):
                        payload.skills = ", ".join(parsed_data["skills"][:10])
                    
                    if not payload.experience_years and parsed_data.get("experience_years"):
                        payload.experience_years = parsed_data["experience_years"]
                    
                    if not payload.education and parsed_data.get("education"):
                        payload.education = parsed_data["education"]
                        
                except Exception as e:
                    logger.warning(f"Resume parsing failed, continuing without parsed data: {e}")
            
            candidate = Candidate(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                resume_text=payload.resume_text or "",
                skills=payload.skills,
                experience_years=payload.experience_years,
                education=payload.education,
                parsed_data=json.dumps(parsed_data) if parsed_data else None,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            self.session.add(candidate)
            await self.session.commit()
            await self.session.refresh(candidate)
            
            logger.info(
                f"Candidate created: {candidate.name}",
                extra={"candidate_id": candidate.id, "parsed": bool(parsed_data)}
            )
            
            if candidate.resume_text:
                resume_path = await self._save_resume_to_file(
                    candidate.id,
                    candidate.resume_text
                )
                candidate.resume_path = str(resume_path)
                await self.session.commit()
            
            return candidate
            
        except AppException:
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to create candidate: {e}")
            raise DatabaseError("create_candidate", e)
    
    async def get_candidate(self, candidate_id: int) -> Candidate:
        try:
            candidate = await self.session.get(Candidate, candidate_id)
            
            if not candidate:
                logger.warning(
                    f"Candidate not found",
                    extra={"candidate_id": candidate_id}
                )
                raise CandidateNotFoundError(candidate_id)
            
            return candidate
            
        except CandidateNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to get candidate: {e}")
            raise DatabaseError("get_candidate", e)
    
    async def get_candidate_by_email(self, email: str) -> Optional[Candidate]:
        try:
            statement = select(Candidate).where(Candidate.email == email)
            result = await self.session.execute(statement)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get candidate by email: {e}")
            return None
    
    async def update_candidate(
        self,
        candidate_id: int,
        updates: dict
    ) -> Candidate:
        try:
            candidate = await self.get_candidate(candidate_id)
            
            if "email" in updates and updates["email"] != candidate.email:
                existing = await self._check_duplicate_email(updates["email"])
                if existing and existing.id != candidate_id:
                    raise AppException(
                        message=f"Email {updates['email']} already in use",
                        status_code=409
                    )
            
            for key, value in updates.items():
                if hasattr(candidate, key) and value is not None:
                    setattr(candidate, key, value)
            
            candidate.updated_at = datetime.utcnow()
            
            self.session.add(candidate)
            await self.session.commit()
            await self.session.refresh(candidate)
            
            logger.info(
                f"Candidate updated",
                extra={"candidate_id": candidate_id}
            )
            
            return candidate
            
        except (CandidateNotFoundError, AppException):
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to update candidate: {e}")
            raise DatabaseError("update_candidate", e)
    
    async def update_score(
        self,
        candidate_id: int,
        score: float
    ) -> Candidate:
        try:
            candidate = await self.get_candidate(candidate_id)
            candidate.score = score
            candidate.updated_at = datetime.utcnow()
            
            self.session.add(candidate)
            await self.session.commit()
            await self.session.refresh(candidate)
            
            logger.info(
                f"Candidate score updated: {score}",
                extra={"candidate_id": candidate_id}
            )
            
            return candidate
            
        except CandidateNotFoundError:
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to update candidate score: {e}")
            raise DatabaseError("update_score", e)
    
    async def list_candidates(
        self,
        skip: int = 0,
        limit: int = 50,
        min_score: Optional[float] = None,
        has_resume: Optional[bool] = None
    ) -> List[Candidate]:
        try:
            statement = select(Candidate).offset(skip).limit(limit)
            
            if min_score is not None:
                statement = statement.where(Candidate.score >= min_score)
            
            if has_resume is True:
                statement = statement.where(Candidate.resume_text != "")
            
            statement = statement.order_by(Candidate.created_at.desc())
            
            result = await self.session.execute(statement)
            candidates = result.scalars().all()
            
            logger.info(f"Listed {len(candidates)} candidates")
            return list(candidates)
            
        except Exception as e:
            logger.error(f"Failed to list candidates: {e}")
            raise DatabaseError("list_candidates", e)
    
    async def delete_candidate(self, candidate_id: int) -> None:
        try:
            candidate = await self.get_candidate(candidate_id)
            
            if candidate.resume_path:
                resume_file = Path(candidate.resume_path)
                if resume_file.exists():
                    try:
                        resume_file.unlink()
                    except Exception as e:
                        logger.warning(f"Failed to delete resume file: {e}")
            
            await self.session.delete(candidate)
            await self.session.commit()
            
            logger.info(
                f"Candidate deleted",
                extra={"candidate_id": candidate_id}
            )
            
        except CandidateNotFoundError:
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to delete candidate: {e}")
            raise DatabaseError("delete_candidate", e)
    
    async def search_by_skills(
        self,
        skills: List[str],
        limit: int = 10
    ) -> List[Candidate]:
        try:
            candidates = await self.list_candidates(limit=100)
            
            matching_candidates = []
            for candidate in candidates:
                if not candidate.skills:
                    continue
                
                candidate_skills = candidate.skills.lower()
                matches = sum(1 for skill in skills if skill.lower() in candidate_skills)
                
                if matches > 0:
                    matching_candidates.append((candidate, matches))
            
            matching_candidates.sort(key=lambda x: x[1], reverse=True)
            
            return [candidate for candidate, _ in matching_candidates[:limit]]
            
        except Exception as e:
            logger.error(f"Skills search failed: {e}")
            raise DatabaseError("search_by_skills", e)
    
    async def _save_resume_to_file(
        self,
        candidate_id: int,
        resume_text: str
    ) -> Path:
        try:
            RESUME_DIR.mkdir(parents=True, exist_ok=True)
            resume_file = RESUME_DIR / f"candidate_{candidate_id}.txt"
            resume_file.write_text(resume_text, encoding="utf-8")
            
            logger.info(
                f"Resume saved to file",
                extra={"candidate_id": candidate_id, "path": str(resume_file)}
            )
            
            return resume_file
            
        except Exception as e:
            logger.error(f"Failed to save resume file: {e}")
            raise DatabaseError("save_resume_file", e)
    
    async def _check_duplicate_email(self, email: str) -> Optional[Candidate]:
        try:
            statement = select(Candidate).where(Candidate.email == email)
            result = await self.session.execute(statement)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.warning(f"Error checking duplicate email: {e}")
            return None
