from contextlib import ExitStack, asynccontextmanager
from sqlalchemy import URL, create_engine
from fastapi import FastAPI
import os

from api import mq_settings
from api.api import router
from mq_lib import ConnectionManager, Publisher


# DBグローバル変数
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

# MQグローバル変数
MQ_HOST = os.environ["MQ_HOST"]
MQ_PORT = os.environ["MQ_PORT"]
MQ_USERNAME = os.environ["MQ_USERNAME"]
MQ_PASSWORD = os.environ["MQ_PASSWORD"]

EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]
ROUTING_KEY = mq_settings.MEDIATOR_ROUTING_KEY


@asynccontextmanager
async def lifespan(app: FastAPI):
    with ExitStack() as stack:
        app.state.engine = create_engine(DB_URL)
        stack.callback(app.state.engine.dispose)
        manager = ConnectionManager(MQ_HOST, int(MQ_PORT), MQ_USERNAME, MQ_PASSWORD)
        stack.callback(manager.close)
        channel = manager.generate_channel()
        stack.callback(channel.close)
        mq_settings.initialize_mq(channel)
        app.state.publisher = Publisher(channel, EXCHANGE_NAME, ROUTING_KEY)
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)


