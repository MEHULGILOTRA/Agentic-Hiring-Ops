from typing import List, Dict, Any, Optional, Tuple
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
import json
import numpy as np
from datetime import datetime

from app.models import Candidate, SearchQuery
from app.schemas import SearchResult, CandidateRead
from app.gcloud.gemini_wrapper import GeminiLLM
from app.config import cfg
from app.core.logger import setup_logger
from app.exceptions import DatabaseError

logger = setup_logger(__name__)


class SearchService:
    
    def __init__(self, session: AsyncSession):
        self.session = session
        try:
            self.llm = GeminiLLM(model=cfg.routing_model, api_key=cfg.google_api_key)
        except Exception as e:
            logger.error(f"Failed to initialize LLM for search: {e}")
            raise
    
    async def search_candidates(
        self,
        query: str,
        keywords: Optional[List[str]] = None,
        limit: int = 3
    ) -> Tuple[List[SearchResult], float]:
        start_time = datetime.utcnow()
        
        try:
            extracted_keywords = await self._extract_keywords_from_query(query)
            
            if keywords:
                extracted_keywords.extend(keywords)
            
            extracted_keywords = list(set(k.lower() for k in extracted_keywords if k))
            
            candidates = await self._fetch_all_candidates()
            
            if not candidates:
                return [], 0.0
            
            ranked_candidates = await self._rank_candidates(
                candidates, query, extracted_keywords
            )
            
            top_candidates = ranked_candidates[:limit]
            
            search_time_ms = (datetime.utcnow() - start_time).total_seconds() * 1000
            
            await self._log_search_query(
                query, extracted_keywords, len(ranked_candidates),
                top_candidates[0]["candidate"].id if top_candidates else None
            )
            
            return top_candidates, search_time_ms
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise DatabaseError("search_candidates", e)
    
    async def get_top_matches_for_jd(
        self,
        job_description: str,
        limit: int = 3
    ) -> List[Dict[str, Any]]:
        try:
            candidates = await self._fetch_all_candidates()
            
            if not candidates:
                return []
            
            matches = []
            
            for candidate in candidates:
                try:
                    match_data = await self._evaluate_match(
                        candidate, job_description
                    )
                    
                    matches.append({
                        "id": candidate.id,
                        "name": candidate.name,
                        "email": candidate.email,
                        "score": match_data["score"],
                        "reasons": match_data["reasons"],
                        "skills": candidate.skills,
                        "experience_years": candidate.experience_years,
                        "match_percentage": match_data["score"]
                    })
                    
                except Exception as e:
                    logger.warning(f"Failed to evaluate candidate {candidate.id}: {e}")
                    continue
            
            matches.sort(key=lambda x: x["score"], reverse=True)
            
            return matches[:limit]
            
        except Exception as e:
            logger.error(f"JD matching failed: {e}")
            raise DatabaseError("get_top_matches_for_jd", e)
    
    async def _fetch_all_candidates(self) -> List[Candidate]:
        try:
            statement = select(Candidate)
            result = await self.session.execute(statement)
            candidates = result.scalars().all()
            return list(candidates)
        except Exception as e:
            logger.error(f"Failed to fetch candidates: {e}")
            raise DatabaseError("fetch_candidates", e)
    
    async def _extract_keywords_from_query(self, query: str) -> List[str]:
        prompt = f"""Extract 5-10 key technical skills, technologies, or important terms from this job search query.
Return ONLY a JSON array of keywords, nothing else.

Query: {query}

Example output: ["python", "machine learning", "aws", "5 years experience", "bachelor degree"]
"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            cleaned = response.strip()
            
            if cleaned.startswith("```json"):
                cleaned = cleaned.replace("```json", "").replace("```", "").strip()
            elif cleaned.startswith("```"):
                cleaned = cleaned.replace("```", "").strip()
            
            keywords = json.loads(cleaned)
            return keywords if isinstance(keywords, list) else []
            
        except Exception as e:
            logger.warning(f"Keyword extraction failed, using fallback: {e}")
            return self._extract_keywords_fallback(query)
    
    def _extract_keywords_fallback(self, query: str) -> List[str]:
        words = query.lower().split()
        
        tech_keywords = [
            "python", "java", "javascript", "react", "node", "sql",
            "aws", "azure", "docker", "kubernetes", "machine learning",
            "data science", "senior", "junior", "lead", "manager"
        ]
        
        found = [word for word in words if word in tech_keywords]
        return found if found else words[:5]
    
    async def _rank_candidates(
        self,
        candidates: List[Candidate],
        query: str,
        keywords: List[str]
    ) -> List[SearchResult]:
        results = []
        
        for candidate in candidates:
            try:
                relevance_score, matching_keywords, reasons = await self._calculate_relevance(
                    candidate, query, keywords
                )
                
                if relevance_score > 0:
                    results.append(SearchResult(
                        candidate=CandidateRead.from_orm(candidate),
                        relevance_score=relevance_score,
                        matching_keywords=matching_keywords,
                        reasons=reasons
                    ))
                    
            except Exception as e:
                logger.warning(f"Failed to rank candidate {candidate.id}: {e}")
                continue
        
        results.sort(key=lambda x: x.relevance_score, reverse=True)
        return results
    
    async def _calculate_relevance(
        self,
        candidate: Candidate,
        query: str,
        keywords: List[str]
    ) -> Tuple[float, List[str], List[str]]:
        resume_text = (candidate.resume_text or "").lower()
        skills = (candidate.skills or "").lower()
        education = (candidate.education or "").lower()
        
        combined_text = f"{resume_text} {skills} {education}"
        
        matching_keywords = []
        keyword_score = 0.0
        
        for keyword in keywords:
            keyword_lower = keyword.lower()
            if keyword_lower in combined_text:
                matching_keywords.append(keyword)
                count = combined_text.count(keyword_lower)
                keyword_score += min(count * 10, 30)
        
        experience_score = 0.0
        if candidate.experience_years:
            experience_score = min(candidate.experience_years * 5, 30)
        
        base_score = 0.0
        if candidate.score:
            base_score = candidate.score * 0.4
        
        total_score = keyword_score + experience_score + base_score
        total_score = min(total_score, 100.0)
        
        reasons = []
        if matching_keywords:
            reasons.append(f"Matches {len(matching_keywords)} key requirements: {', '.join(matching_keywords[:5])}")
        
        if candidate.experience_years:
            reasons.append(f"{candidate.experience_years} years of relevant experience")
        
        if candidate.education:
            reasons.append(f"Education: {candidate.education[:100]}")
        
        if not reasons:
            reasons.append("Basic profile match")
        
        return total_score, matching_keywords, reasons[:3]
    
    async def _evaluate_match(
        self,
        candidate: Candidate,
        job_description: str
    ) -> Dict[str, Any]:
        prompt = f"""Evaluate how well this candidate matches the job description.

Job Description:
{job_description}

Candidate Resume:
{candidate.resume_text or "No resume available"}

Skills: {candidate.skills or "Not specified"}
Experience: {candidate.experience_years or 0} years
Education: {candidate.education or "Not specified"}

Return ONLY valid JSON:
{{
  "score": <0-100>,
  "reasons": ["reason 1", "reason 2", "reason 3"]
}}
"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            cleaned = response.strip()
            
            if cleaned.startswith("```json"):
                cleaned = cleaned.replace("```json", "").replace("```", "").strip()
            elif cleaned.startswith("```"):
                cleaned = cleaned.replace("```", "").strip()
            
            match_data = json.loads(cleaned)
            
            match_data["score"] = float(match_data.get("score", 50))
            match_data["score"] = max(0, min(100, match_data["score"]))
            
            if not match_data.get("reasons"):
                match_data["reasons"] = ["Evaluation completed"]
            
            return match_data
            
        except Exception as e:
            logger.warning(f"Match evaluation failed for candidate {candidate.id}: {e}")
            return {
                "score": 50.0,
                "reasons": ["Unable to evaluate match", "Manual review recommended"]
            }
    
    async def _log_search_query(
        self,
        query_text: str,
        keywords: List[str],
        results_count: int,
        top_candidate_id: Optional[int]
    ) -> None:
        try:
            search_query = SearchQuery(
                query_text=query_text,
                keywords=",".join(keywords),
                results_count=results_count,
                top_candidate_id=top_candidate_id,
                created_at=datetime.utcnow()
            )
            
            self.session.add(search_query)
            await self.session.commit()
            
        except Exception as e:
            logger.warning(f"Failed to log search query: {e}")
