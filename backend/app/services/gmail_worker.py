from __future__ import annotations
import asyncio

from app.clients.gmail_client import GmailClient
from app.agents.gmail_agent import GmailAIProcessor
from app.models.email import EmailRecord
from app.core.database import AsyncSessionLocal


class GmailBackgroundWorker:
    """
    Runs Gmail sync operations in background threads/tasks.
    """

    def __init__(self):
        self.gmail = GmailClient()

    async def sync_inbox(self, query: str = "") -> dict:
        messages = await self.gmail.list_messages(query=query)
        ai = GmailAIProcessor()

        results = []

        async with AsyncSessionLocal() as session:
            for msg in messages:
                msg_full = await self.gmail.get_message(msg["id"])

                snippet = msg_full.get("snippet", "")
                if not snippet:
                    continue

                # AI analysis
                analysis = await ai.classify_email(snippet)

                # Save to DB
                email_record = EmailRecord(
                    gmail_id=msg["id"],
                    snippet=snippet,
                    analysis_json=str(analysis)
                )

                session.add(email_record)

                results.append({
                    "gmail_id": msg["id"],
                    "snippet": snippet,
                    "analysis": analysis
                })

            await session.commit()

        return {
            "count": len(results),
            "messages": results
        }

    async def start_periodic_sync(self, interval_seconds: int = 300):
        """
        Optional: Automatically sync inbox every X seconds.
        """
        while True:
            try:
                print("[GMAIL WORKER] Running periodic sync...")
                await self.sync_inbox()
            except Exception as e:
                print("Error during sync:", e)

            await asyncio.sleep(interval_seconds)
