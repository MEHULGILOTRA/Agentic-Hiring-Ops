#!/usr/bin/env python3
"""
Test script to validate all new features of the Agentic Hiring Ops system.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import cfg
from app.models import Candidate, Client
from app.schemas import (
    CandidateCreate, ClientCreate, JobDescriptionCreate,
    ChatMessage, SearchRequest
)
from app.services.candidate_service import CandidateService
from app.services.client_service import ClientService
from app.services.search_service import SearchService
from app.services.conversation_service import ConversationService
from app.services.agent_manager import AgentManager
from app.core.logger import setup_logger

logger = setup_logger(__name__)


class TestRunner:
    
    def __init__(self):
        self.engine = create_async_engine(cfg.database_url, echo=False)
        self.async_session = sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        self.test_results = []
    
    async def run_all_tests(self):
        """Run all feature tests."""
        print("=" * 60)
        print("Testing Agentic Hiring Ops v2.0")
        print("=" * 60)
        print()
        
        tests = [
            ("Client Management", self.test_client_management),
            ("Candidate Creation with Parsing", self.test_candidate_creation),
            ("Duplicate Email Prevention", self.test_duplicate_email),
            ("RAG-Based Search", self.test_search),
            ("Job Description Matching", self.test_job_matching),
            ("Conversation Memory", self.test_conversation_memory),
            ("Resume Parsing", self.test_resume_parsing),
        ]
        
        for test_name, test_func in tests:
            await self.run_test(test_name, test_func)
        
        print()
        print("=" * 60)
        print("Test Summary")
        print("=" * 60)
        
        passed = sum(1 for result in self.test_results if result["passed"])
        total = len(self.test_results)
        
        for result in self.test_results:
            status = "✅ PASS" if result["passed"] else "❌ FAIL"
            print(f"{status}: {result['name']}")
            if not result["passed"]:
                print(f"   Error: {result.get('error', 'Unknown error')}")
        
        print()
        print(f"Results: {passed}/{total} tests passed")
        
        await self.engine.dispose()
        
        return passed == total
    
    async def run_test(self, name: str, test_func):
        """Run a single test."""
        print(f"Testing: {name}...", end=" ")
        
        try:
            async with self.async_session() as session:
                await test_func(session)
            
            print("✅ PASS")
            self.test_results.append({"name": name, "passed": True})
            
        except Exception as e:
            print(f"❌ FAIL")
            print(f"   Error: {str(e)}")
            self.test_results.append({
                "name": name,
                "passed": False,
                "error": str(e)
            })
    
    async def test_client_management(self, session: AsyncSession):
        """Test client creation and retrieval."""
        service = ClientService(session)
        
        client_data = ClientCreate(
            name="Test Corp",
            email=f"test_{asyncio.current_task().get_name()}@example.com",
            company="Test Corporation",
            industry="Technology"
        )
        
        client = await service.create_client(client_data)
        assert client.id is not None
        assert client.name == "Test Corp"
        
        retrieved = await service.get_client(client.id)
        assert retrieved is not None
        assert retrieved.email == client.email
    
    async def test_candidate_creation(self, session: AsyncSession):
        """Test candidate creation with auto-parsing."""
        agent_manager = AgentManager()
        service = CandidateService(session, agent_manager)
        
        resume_text = """
        John Smith
        john.smith@email.com
        +1-555-0123
        
        EXPERIENCE
        Senior Software Engineer at Tech Corp (2018-2023)
        - Led team of 5 engineers
        - Developed Python microservices
        
        SKILLS
        Python, JavaScript, AWS, Docker, Kubernetes
        
        EDUCATION
        BS Computer Science, MIT, 2018
        """
        
        candidate_data = CandidateCreate(
            name="John Smith",
            email=f"john_{asyncio.current_task().get_name()}@email.com",
            resume_text=resume_text
        )
        
        candidate = await service.create_candidate(candidate_data, auto_parse=True)
        assert candidate.id is not None
        assert candidate.email == candidate_data.email
        assert candidate.parsed_data is not None
    
    async def test_duplicate_email(self, session: AsyncSession):
        """Test that duplicate emails are prevented."""
        agent_manager = AgentManager()
        service = CandidateService(session, agent_manager)
        
        email = f"duplicate_{asyncio.current_task().get_name()}@test.com"
        
        candidate1 = CandidateCreate(
            name="First Candidate",
            email=email,
            resume_text="First resume"
        )
        
        await service.create_candidate(candidate1)
        
        candidate2 = CandidateCreate(
            name="Second Candidate",
            email=email,
            resume_text="Second resume"
        )
        
        try:
            await service.create_candidate(candidate2)
            raise AssertionError("Expected duplicate email error")
        except Exception as e:
            assert "already exists" in str(e)
    
    async def test_search(self, session: AsyncSession):
        """Test RAG-based search functionality."""
        service = SearchService(session)
        
        results, search_time = await service.search_candidates(
            query="Python developer with AWS experience",
            limit=3
        )
        
        assert isinstance(results, list)
        assert search_time > 0
    
    async def test_job_matching(self, session: AsyncSession):
        """Test job description matching."""
        service = SearchService(session)
        
        jd = """
        Looking for a Senior Python Developer with:
        - 5+ years of experience
        - Strong AWS knowledge
        - Docker and Kubernetes experience
        """
        
        matches = await service.get_top_matches_for_jd(jd, limit=3)
        
        assert isinstance(matches, list)
        if matches:
            assert "score" in matches[0]
            assert "reasons" in matches[0]
    
    async def test_conversation_memory(self, session: AsyncSession):
        """Test conversation memory storage."""
        service = ConversationService(session)
        
        message = ChatMessage(
            message="Tell me about this candidate",
            session_id="test_session_123"
        )
        
        response = await service.chat(message, candidate=None)
        
        assert response.agent_response is not None
        assert response.session_id == "test_session_123"
        
        history = await service._get_conversation_history("test_session_123")
        assert len(history) > 0
    
    async def test_resume_parsing(self, session: AsyncSession):
        """Test resume parsing functionality."""
        from app.services.resume_parser import ResumeParser
        
        parser = ResumeParser()
        
        resume_text = """
        Jane Doe
        jane.doe@example.com
        
        Senior Data Scientist with 7 years of experience in machine learning.
        
        SKILLS: Python, TensorFlow, PyTorch, AWS, SQL
        
        EDUCATION: PhD in Computer Science, Stanford University
        """
        
        parsed = await parser.parse_resume(resume_text)
        
        assert parsed is not None
        assert isinstance(parsed.get("skills", []), list)


async def main():
    """Main test function."""
    runner = TestRunner()
    success = await runner.run_all_tests()
    
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
