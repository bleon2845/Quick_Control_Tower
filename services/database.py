from sqlalchemy import create_engine

from services.secrets_env import get_database_url


DATABASE_URL = get_database_url()

if not DATABASE_URL:
    raise Exception("DATABASE_URL not configured")


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)