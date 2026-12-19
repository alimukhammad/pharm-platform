"""Generate local secrets without third-party dependencies."""
import os,secrets
from pathlib import Path

def init_env(path):
    path=Path(path)
    password=secrets.token_urlsafe(32)
    text='\n'.join([
        'POSTGRES_DB=pharma_intel','POSTGRES_USER=pharma','POSTGRES_PASSWORD='+password,
        'DATABASE_URL=postgresql+psycopg://pharma:'+password+'@db:5432/pharma_intel',
        'APP_MODE=local','ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173',
        *[key+'='+secrets.token_urlsafe(32) for key in ('INGEST_ADMIN_TOKEN','INGEST_REVIEWER_TOKEN','INGEST_VIEWER_TOKEN','INGEST_ANALYST_TOKEN')],''])
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:f.write(text)
    return {'status':'created','file':path.name,'notice':'Keep this file private. Do not commit it.'}
