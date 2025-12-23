from __future__ import annotations
import os
from typing import Optional, Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from app.config import cfg


class GmailClient:
    """
    Gmail OAuth client.
    Handles first-time OAuth login, token refresh, and message fetch.
    """

    SCOPES = [
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
    ]

    def __init__(self):
        self.creds: Optional[Credentials] = None
        self.service = None

    def load_or_create_credentials(self):
        """
        Loads token.json or triggers first-time OAuth browser login.
        """
        token_path = cfg.google_oauth_token_path
        cred_path = cfg.google_oauth_client_path

        # 1. Try loading token.json (stored user token)
        if os.path.exists(token_path):
            self.creds = Credentials.from_authorized_user_file(
                token_path, self.SCOPES
            )

        # 2. If token missing/expired, trigger OAuth login
        if not self.creds or not self.creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(
                cred_path, self.SCOPES
            )
            self.creds = flow.run_local_server(port=0)

            # Save token.json
            with open(token_path, "w") as token:
                token.write(self.creds.to_json())

    def build_service(self):
        """
        Initialize Gmail API service object.
        """
        if not self.creds:
            self.load_or_create_credentials()

        self.service = build("gmail", "v1", credentials=self.creds)

    def get_service(self):
        """
        Returns Gmail API instance.
        """
        if not self.service:
            self.build_service()
        return self.service

    # ======================
    # Gmail Utility Methods
    # ======================

    async def list_messages(self, query: str = "") -> list[dict[str, Any]]:
        """
        List messages matching Gmail search query.
        """
        service = self.get_service()

        result = service.users().messages().list(
            userId="me", q=query
        ).execute()

        return result.get("messages", [])

    async def get_message(self, msg_id: str) -> dict[str, Any]:
        """
        Fetch a single Gmail message by ID.
        """
        service = self.get_service()

        return service.users().messages().get(
            userId="me", id=msg_id
        ).execute()
