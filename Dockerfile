FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /workspace

RUN apt-get update \
  && apt-get install -y --no-install-recommends build-essential libpq-dev \
  && rm -rf /var/lib/apt/lists/*

COPY . /workspace

RUN pip install --upgrade pip \
  && pip install -e .[dev,llm]

EXPOSE 8000

CMD ["sh", "-lc", "python -m scripts.seed_demo && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

