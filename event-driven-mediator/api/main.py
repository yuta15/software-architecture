from contextlib import asynccontextmanager
from sqlalchemy import URL, create_engine
import pika
from fastapi import FastAPI
import os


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
    port=DB_PORT,
    database=DATABASE_NAME
)

# MQグローバル変数
MQ_HOST = os.environ["MQ_HOST"]
MQ_PORT = os.environ["MQ_PORT"]
MQ_USERNAME = os.environ["MQ_USERNAME"]
MQ_PASSWORD = os.environ["MQ_PASSWORD"]

EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]
ROUTING_KEY = os.environ["ROUTING_KEY"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = create_engine(DB_URL)
    
    credential = pika.PlainCredentials(username=MQ_USERNAME, password=MQ_PASSWORD)
    params = pika.ConnectionParameters(host=MQ_HOST, credentials=credential)
    connection = pika.Connection(parameters=params)
    app.state.channel = connection.channel()
    app.state.settings = {
        "exchange_name": EXCHANGE_NAME,
        "routing_key": ROUTING_KEY
    }

    yield

    connection.close()
    app.state.engine.dispose()


app = FastAPI(lifespan=lifespan)


