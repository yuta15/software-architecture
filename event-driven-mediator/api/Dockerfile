FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY ./pyproject.toml uv.lock ./

RUN uv sync --locked --no-dev --group api

COPY ./inventory .

CMD ["uv", "run", "--no-sync", "main.py"]