import os

TEST = 'test'
DEV = 'development'
ENVIRONMENT = os.getenv('ENVIRONMENT', TEST)

if ENVIRONMENT == PROD:
    DATABASE_FILENAME = "database.sqlite"
else:
    DATABASE_FILENAME = f"database_{ENVIRONMENT}.sqlite"