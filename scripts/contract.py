import json
import sys
from pathlib import Path

from services.api.main import app

output = Path("packages/contracts/openapi.json")
spec = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
if "--check" in sys.argv:
    if output.read_text() != spec:
        sys.exit("API contract changed. Run make contracts and review the diff.")
else:
    output.write_text(spec)
