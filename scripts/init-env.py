"""Generate an owner-only local .env without requiring application dependencies."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.local_env import init_env
try:
    print(json.dumps(init_env(sys.argv[1] if len(sys.argv)>1 else '.env')))
except FileExistsError:
    raise SystemExit('Environment file already exists; refusing to overwrite.')
