from celery import Celery
import asyncio
from ...core.config import cfg
from ...services.agent_manager import AgentManager
from ...db import engine
from sqlmodel import Session
from ...models import Candidate

celery_app = Celery('worker', broker=cfg.redis_url, backend=cfg.redis_url)

@celery_app.task(bind=True)
def score_candidate_task(self, candidate_id: int):
    am = AgentManager()
    # this runs in worker; call async via asyncio
    score = asyncio.get_event_loop().run_until_complete(am.score_resume(""))
    with Session(engine.sync_engine) as s:
        cand = s.get(Candidate, candidate_id)
        if not cand:
            return None
        cand.score = score
        s.add(cand)
        s.commit()
        return score
