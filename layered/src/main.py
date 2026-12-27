from contextlib import ExitStack, asynccontextmanager
from sqlalchemy import URL, create_engine
from fastapi import FastAPI
import os

from src.presentation.api import router


DB_HOST = os.environ["DB_HOST"]
DB_PORT = os.environ["DB_PORT"]
DB_USERNAME = os.environ["DB_USERNAME"]
DB_PASSWORD = os.environ["DB_PASSWORD"]
DATABASE_NAME = os.environ["DATABASE_NAME"]
DB_URL = URL.create(
    drivername="mysql+pymysql",
    username=DB_USERNAME,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DATABASE_NAME
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with ExitStack() as stack:
        app.state.engine = create_engine(DB_URL)
        stack.callback(app.state.engine.dispose)
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)

