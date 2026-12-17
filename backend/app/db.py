import os
from functools import lru_cache

from sqlalchemy import Engine, create_engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(
        os.environ.get("DATABASE_URL", ""), pool_pre_ping=True, hide_parameters=True
    )
