from __future__ import annotations
from typing import Dict, Any

from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import cfg


class GmailAIProcessor:
    """
    AI agent that analyzes Gmail messages using Google Gemini.
    """

    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model=cfg.routing_model,
            google_api_key=cfg.google_api_key,
            convert_system_message_to_human=True,
            temperature=0.2,
        )

    async def classify_email(self, email_text: str) -> Dict[str, Any]:
        """
        Classifies email using an agentic-style prompt.
        """
        prompt = f"""
        You are an email classification agent.

        Analyze this email and return a JSON dictionary with:

        - category: (lead, promo, spam, invoice, personal, other)
        - summary: 2–3 line summary
        - priority: high | medium | low
        - action: reply_needed | archive | follow_up | ignore

        EMAIL:
        {email_text}

        Return ONLY valid JSON.
        """

        try:
            return await self.llm.ainvoke(prompt)
        except Exception as e:
            # Example: token limit exceeded or temporary failure
            return "⚠️ The request could not be processed. Please try again after some time."
