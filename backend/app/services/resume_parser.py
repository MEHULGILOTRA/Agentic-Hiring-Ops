import re
from typing import Optional, List, Dict, Any
import json
from app.core.logger import setup_logger
from app.exceptions import ResumeProcessingError
from app.gcloud.gemini_wrapper import GeminiLLM
from app.config import cfg

logger = setup_logger(__name__)


class ResumeParser:
    
    def __init__(self):
        try:
            self.llm = GeminiLLM(model=cfg.routing_model, api_key=cfg.google_api_key)
        except Exception as e:
            logger.error(f"Failed to initialize LLM for resume parsing: {e}")
            raise
    
    async def parse_resume(self, resume_text: str) -> Dict[str, Any]:
        if not resume_text or not resume_text.strip():
            logger.warning("Empty resume text provided for parsing")
            return self._get_empty_parse_result()
        
        try:
            structured_data = await self._extract_structured_data(resume_text)
            basic_data = self._extract_basic_patterns(resume_text)
            
            result = {
                "name": structured_data.get("name") or basic_data.get("name"),
                "email": structured_data.get("email") or basic_data.get("email"),
                "phone": structured_data.get("phone") or basic_data.get("phone"),
                "skills": structured_data.get("skills", []),
                "experience_years": structured_data.get("experience_years"),
                "education": structured_data.get("education"),
                "summary": structured_data.get("summary"),
                "work_history": structured_data.get("work_history", []),
                "certifications": structured_data.get("certifications", []),
            }
            
            logger.info(f"Resume parsed successfully: {result.get('name', 'Unknown')}")
            return result
            
        except Exception as e:
            logger.error(f"Resume parsing failed: {e}")
            return self._get_empty_parse_result()
    
    async def _extract_structured_data(self, resume_text: str) -> Dict[str, Any]:
        prompt = f"""Extract structured information from this resume. Return ONLY valid JSON.

Resume:
{resume_text}

Return in this exact JSON format:
{{
  "name": "Full Name or null",
  "email": "email@example.com or null",
  "phone": "+1234567890 or null",
  "skills": ["skill1", "skill2", "skill3"],
  "experience_years": 5.0,
  "education": "Highest degree and institution",
  "summary": "Brief professional summary",
  "work_history": [
    {{"title": "Job Title", "company": "Company Name", "duration": "2020-2023"}}
  ],
  "certifications": ["cert1", "cert2"]
}}

Important:
- Return ONLY the JSON object, no markdown, no backticks
- Use null for missing fields
- Experience years should be a number (float)
- Skills should be an array of strings
"""
        
        try:
            response = await self.llm.ainvoke(prompt)
            cleaned_response = response.strip()
            
            if cleaned_response.startswith("```json"):
                cleaned_response = cleaned_response.replace("```json", "").replace("```", "").strip()
            elif cleaned_response.startswith("```"):
                cleaned_response = cleaned_response.replace("```", "").strip()
            
            parsed_data = json.loads(cleaned_response)
            return parsed_data
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM JSON response: {e}")
            return {}
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}")
            return {}
    
    def _extract_basic_patterns(self, text: str) -> Dict[str, Optional[str]]:
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_pattern = r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        
        email_match = re.search(email_pattern, text)
        phone_match = re.search(phone_pattern, text)
        
        lines = text.split('\n')
        name = None
        for line in lines[:10]:
            line = line.strip()
            if line and len(line) < 50 and not any(char.isdigit() for char in line):
                if '@' not in line and 'http' not in line.lower():
                    name = line
                    break
        
        return {
            "name": name,
            "email": email_match.group(0) if email_match else None,
            "phone": phone_match.group(0) if phone_match else None,
        }
    
    def _get_empty_parse_result(self) -> Dict[str, Any]:
        return {
            "name": None,
            "email": None,
            "phone": None,
            "skills": [],
            "experience_years": None,
            "education": None,
            "summary": None,
            "work_history": [],
            "certifications": [],
        }
    
    def extract_keywords(self, text: str) -> List[str]:
        if not text:
            return []
        
        common_skills = [
            "python", "java", "javascript", "react", "angular", "vue",
            "node", "sql", "nosql", "mongodb", "postgresql", "mysql",
            "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
            "machine learning", "deep learning", "ai", "nlp", "cv",
            "data science", "analytics", "visualization", "tableau",
            "project management", "agile", "scrum", "leadership",
            "communication", "teamwork", "problem solving"
        ]
        
        text_lower = text.lower()
        found_keywords = []
        
        for skill in common_skills:
            if skill in text_lower:
                found_keywords.append(skill)
        
        found_keywords.extend(
            [word for word in text.split() 
             if len(word) > 3 and word[0].isupper() and word not in found_keywords][:20]
        )
        
        return list(set(found_keywords))
