from typing import List, Optional
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from datetime import datetime

from app.models import Client, JobDescription
from app.schemas import ClientCreate, ClientRead, ClientDetail, JobDescriptionCreate
from app.core.logger import setup_logger
from app.exceptions import DatabaseError, AppException

logger = setup_logger(__name__)


class ClientService:
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create_client(self, payload: ClientCreate) -> Client:
        try:
            existing = await self._check_duplicate_email(payload.email)
            if existing:
                raise AppException(
                    message=f"Client with email {payload.email} already exists",
                    status_code=409,
                    details={"email": payload.email, "existing_id": existing.id}
                )
            
            client = Client(
                name=payload.name,
                email=payload.email,
                company=payload.company,
                phone=payload.phone,
                industry=payload.industry,
                notes=payload.notes,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            self.session.add(client)
            await self.session.commit()
            await self.session.refresh(client)
            
            logger.info(f"Client created: {client.name}", extra={"client_id": client.id})
            return client
            
        except AppException:
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to create client: {e}")
            raise DatabaseError("create_client", e)
    
    async def get_client(self, client_id: int) -> Optional[Client]:
        try:
            client = await self.session.get(Client, client_id)
            
            if not client:
                logger.warning(f"Client not found", extra={"client_id": client_id})
                return None
            
            return client
            
        except Exception as e:
            logger.error(f"Failed to get client: {e}")
            raise DatabaseError("get_client", e)
    
    async def list_clients(
        self,
        skip: int = 0,
        limit: int = 50
    ) -> List[Client]:
        try:
            statement = (
                select(Client)
                .offset(skip)
                .limit(limit)
                .order_by(Client.created_at.desc())
            )
            
            result = await self.session.execute(statement)
            clients = result.scalars().all()
            
            logger.info(f"Listed {len(clients)} clients")
            return list(clients)
            
        except Exception as e:
            logger.error(f"Failed to list clients: {e}")
            raise DatabaseError("list_clients", e)
    
    async def update_client(
        self,
        client_id: int,
        updates: dict
    ) -> Optional[Client]:
        try:
            client = await self.get_client(client_id)
            
            if not client:
                return None
            
            for key, value in updates.items():
                if hasattr(client, key) and value is not None:
                    setattr(client, key, value)
            
            client.updated_at = datetime.utcnow()
            
            self.session.add(client)
            await self.session.commit()
            await self.session.refresh(client)
            
            logger.info(f"Client updated", extra={"client_id": client_id})
            return client
            
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to update client: {e}")
            raise DatabaseError("update_client", e)
    
    async def delete_client(self, client_id: int) -> bool:
        try:
            client = await self.get_client(client_id)
            
            if not client:
                return False
            
            await self.session.delete(client)
            await self.session.commit()
            
            logger.info(f"Client deleted", extra={"client_id": client_id})
            return True
            
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to delete client: {e}")
            raise DatabaseError("delete_client", e)
    
    async def create_job_description(
        self,
        payload: JobDescriptionCreate
    ) -> JobDescription:
        try:
            if payload.client_id:
                client = await self.get_client(payload.client_id)
                if not client:
                    raise AppException(
                        message=f"Client {payload.client_id} not found",
                        status_code=404
                    )
            
            jd = JobDescription(
                client_id=payload.client_id,
                title=payload.title,
                description=payload.description,
                requirements=payload.requirements,
                keywords=payload.keywords,
                status="open",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            self.session.add(jd)
            await self.session.commit()
            await self.session.refresh(jd)
            
            logger.info(f"Job description created: {jd.title}", extra={"jd_id": jd.id})
            return jd
            
        except AppException:
            raise
        except Exception as e:
            await self.session.rollback()
            logger.error(f"Failed to create job description: {e}")
            raise DatabaseError("create_job_description", e)
    
    async def get_client_job_descriptions(
        self,
        client_id: int
    ) -> List[JobDescription]:
        try:
            statement = (
                select(JobDescription)
                .where(JobDescription.client_id == client_id)
                .order_by(JobDescription.created_at.desc())
            )
            
            result = await self.session.execute(statement)
            jds = result.scalars().all()
            
            return list(jds)
            
        except Exception as e:
            logger.error(f"Failed to get client job descriptions: {e}")
            raise DatabaseError("get_client_job_descriptions", e)
    
    async def _check_duplicate_email(self, email: str) -> Optional[Client]:
        try:
            statement = select(Client).where(Client.email == email)
            result = await self.session.execute(statement)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.warning(f"Error checking duplicate email: {e}")
            return None
