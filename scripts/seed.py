from app.db import initialize
from app.services import bootstrap_demo
initialize()
print(bootstrap_demo())
