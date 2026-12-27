FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY ./pyproject.toml uv.lock ./

RUN uv sync --locked --no-dev
ENV PYTHONUNBUFFERED=1
COPY ./mediator ./mediator
COPY ./mq_lib ./mq_lib

CMD ["uv", "run", "--no-sync", "python", "-m", "mediator.main"]
