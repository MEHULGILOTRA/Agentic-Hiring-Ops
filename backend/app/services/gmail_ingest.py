"""
Simple Gmail ingestion example. This uses googleapiclient and a service account or user OAuth.
For small-scale dev, you may prefer to run manual polling as a background Celery task or BackgroundTasks.
"""
from ..gcloud import gmail_client
from ..gcloud.storage import None as dummy  # not used; keep local storage
from ..db import engine
from sqlmodel import Session
from ..models import Candidate
import tempfile
import os

# NOTE: this is a minimal sync example for ingestion; use Celery for production durability.

def poll_and_ingest(gmail_service_account_json_path: str, query: str = 'has:attachment'):
    from googleapiclient.discovery import build
    from google.oauth2 import service_account
    from base64 import urlsafe_b64decode
    from email import message_from_bytes

    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    creds = service_account.Credentials.from_service_account_file(gmail_service_account_json_path, scopes=SCOPES)
    service = build('gmail', 'v1', credentials=creds)
    res = service.users().messages().list(userId='me', q=query).execute()
    msgs = res.get('messages', [])
    ingested = []
    for m in msgs:
        msg_id = m['id']
        full = service.users().messages().get(userId='me', id=msg_id, format='full').execute()
        parts = full.get('payload', {}).get('parts', [])
        for p in parts:
            filename = p.get('filename')
            body = p.get('body', {})
            if filename and 'attachmentId' in body:
                att = service.users().messages().attachments().get(userId='me', messageId=msg_id, id=body['attachmentId']).execute()
                data = urlsafe_b64decode(att['data'].encode('ASCII'))
                # store to local file
                with tempfile.NamedTemporaryFile(delete=False, suffix='_'+filename) as f:
                    f.write(data)
                    path = f.name
                # create candidate record with resume_path
                with Session(engine.sync_engine) as s:
                    cand = Candidate(name=filename.rsplit('.',1)[0], resume_text="", resume_path=path)
                    s.add(cand)
                    s.commit()
                    s.refresh(cand)
                    ingested.append(cand)
    return ingested
