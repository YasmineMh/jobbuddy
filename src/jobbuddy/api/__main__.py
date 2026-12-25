"""`python -m jobbuddy.api [path]`: write the OpenAPI document (for `npm run gen:api`)."""
import json
import sys

from . import create_app

doc = json.dumps(create_app().openapi(), indent=1)
if len(sys.argv) > 1:
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write(doc)
else:
    print(doc)
