import traceback
from app.database import get_db

with open('app/worker.py', 'r') as f:
    code = f.read()

code = code.replace('print(f"[{job_id}] Error: {str(e)}")', 'traceback.print_exc()\n        print(f"[{job_id}] Error: {str(e)}")')

with open('debug_worker.py', 'w') as f:
    f.write(code)
