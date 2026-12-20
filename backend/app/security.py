"""Local development access and bounded HTTP requests; not production identity."""
import hmac
import os
import re
from starlette.responses import JSONResponse
from starlette.datastructures import Headers,MutableHeaders
from urllib.parse import urlsplit

ROLES={'DataAdmin':'INGEST_ADMIN_TOKEN','Reviewer':'INGEST_REVIEWER_TOKEN','ExecutiveViewer':'INGEST_VIEWER_TOKEN','Analyst':'INGEST_ANALYST_TOKEN'}
UPLOAD_LIMIT=25*1024*1024
MULTIPART_LIMIT=UPLOAD_LIMIT+256*1024
BODY_LIMIT=128*1024
UPLOAD_PATH='/api/v1/ingestion/batches'
PUBLIC={'/api/v1/sources','/api/v1/requirements'}
RETIRED={
 '/api/v1/medicines','/api/v1/prices/observations','/api/v1/guard/alerts',
 '/api/v1/watch/imports','/api/v1/watch/scenarios','/api/v1/ingestion/inspect','/api/v1/ingestion/match-preview'
}

def public_demo():
    return os.getenv('APP_MODE') == 'public_demo'

def configured_tokens():
    return {role:os.getenv(k,'') for role,k in ROLES.items()}

def authenticate(value):
    if public_demo():
        return None
    tokens=configured_tokens()
    supplied=value[7:] if value.startswith('Bearer ') else ''
    if not supplied or len(supplied)>512 or not supplied.isascii() or any(c.isspace() for c in supplied):return None
    matches=[r for r,v in tokens.items() if v and v.isascii() and hmac.compare_digest(v,supplied)]
    return matches[0] if len(matches)==1 else None

def validate_local_config():
    tokens=list(configured_tokens().values())
    if len(set(tokens))!=len(ROLES) or any(not re.fullmatch(r'[A-Za-z0-9_-]{32,128}',t) for t in tokens):
        raise ValueError('Set four distinct random URL-safe development tokens, each 32–128 characters')
    dsn=os.getenv('DATABASE_URL','')
    if not dsn.startswith(('postgresql://','postgresql+psycopg://')):
        raise ValueError('Compose release requires PostgreSQL DATABASE_URL')
    parsed=urlsplit(dsn)
    if not parsed.password or len(parsed.password)<20 or parsed.password in ('change_me_locally','password','postgres'):
        raise ValueError('Set a unique database password and matching DATABASE_URL')
    if os.getenv('APP_MODE','local')!='local':
        raise ValueError('Only local operation is supported; production identity/TLS not implemented')

def origins():
    result=[]
    default = ('https://pharm.grader.uz,https://alimukhammad.github.io' if public_demo()
               else 'http://localhost:5173,http://127.0.0.1:5173')
    for value in os.getenv('ALLOWED_ORIGINS',default).split(','):
        value=value.strip()
        if not value:continue
        parsed=urlsplit(value)
        if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or '*' in value:
            raise ValueError('ALLOWED_ORIGINS must contain exact HTTP(S) origins, no wildcards')
        result.append(value)
    return result

def safe_filename(filename):
    name=filename.replace('\\','/').rsplit('/',1)[-1]
    name=''.join(c for c in name if c.isprintable() and c not in '\r\n\t')
    if len(name)>200:
        stem,sep,ext=name.rpartition('.')
        name=(stem[:160]+sep+ext[:32]) if sep else name[:200]
    return name or 'upload'

def without_notes(data,key):
    """Viewer sees decision/status, role and time, not reviewer free text."""
    if isinstance(data.get(key),list):
        data[key]=[{k:v for k,v in x.items() if k!='note'} for x in data[key]]
    return data

class LocalBoundary:
    """Early bearer checks for protected API paths, bounded ASGI body, safe headers.
    CORS wraps this middleware, ensuring preflight and rejected responses are handled.
    """
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        path=scope.get('path','').rstrip('/') or '/'
        method=scope['method'];headers=Headers(scope=scope)
        values=headers.getlist('authorization')
        if path.startswith('/api/v1/') and len(values)==1 and values[0].startswith('Bearer demo.'):
            from .demo_sessions import acquire
            demo=acquire(values[0][7:])
            if demo:
                try:
                    scope.setdefault('state',{})['demo']=demo
                    return await self.dispatch(scope,receive,send,path,method,headers,'Demo')
                finally:
                    demo.release()
            return await JSONResponse({'detail':'Demo expired. Start a new demo.'}, status_code=401,
                                      headers={'Cache-Control':'no-store'})(scope,receive,send)
        role=authenticate(values[0]) if len(values)==1 else None
        return await self.dispatch(scope,receive,send,path,method,headers,role)

    async def dispatch(self,scope,receive,send,path,method,headers,role):
        async def secured(message):
            if message['type']=='http.response.start':
                h=MutableHeaders(scope=message)
                h['X-Content-Type-Options']='nosniff'
                h['X-Frame-Options']='DENY'
                h['Referrer-Policy']='no-referrer'
                h['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
                h['Cache-Control']='no-store'
            await send(message)
        async def reject(code,detail,extra=None):
            await JSONResponse({'detail':detail},status_code=code,headers=extra)(scope,receive,secured)
        if path.startswith('/api/v1/') and method!='OPTIONS':
            if path in RETIRED or path.startswith('/api/v1/guard/alerts/'):
                return await reject(410,'Legacy endpoint retired; use the role-protected persistent workspace')
            if path not in PUBLIC and not (path=='/api/v1/demo/sessions' and method=='POST'):
                if public_demo() and role!='Demo':
                    return await reject(401,'Start a demo session')
                if role is None:return await reject(401,'Configure a unique role token and provide it using Bearer authorization',{'WWW-Authenticate':'Bearer'})
                if method=='POST' and path==UPLOAD_PATH and role!='DataAdmin':
                    return await reject(403,'Role not permitted')
        limit=MULTIPART_LIMIT if method=='POST' and path==UPLOAD_PATH else BODY_LIMIT
        lengths=headers.getlist('content-length')
        if lengths:
            if len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,12}',lengths[0]):return await reject(400,'Invalid request length')
            if int(lengths[0])>limit:return await reject(413,'Request exceeds configured size limit')
        if method in ('POST','PUT','PATCH','DELETE') or lengths or headers.get('transfer-encoding'):
            # Replays bounded chunks after reading; rejects lengthless/chunked bodies too.
            chunks=[];total=0
            while True:
                msg=await receive()
                if msg['type']=='http.disconnect':return
                total+=len(msg.get('body',b''))
                if total>limit:return await reject(413,'Request exceeds configured size limit')
                chunks.append(msg)
                if not msg.get('more_body',False):break
            it=iter(chunks)
            async def replay():
                try:return next(it)
                except StopIteration:return await receive()
            return await self.app(scope,replay,secured)
        return await self.app(scope,receive,secured)
