FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=UTC
WORKDIR /app
# libfribidi lets Pillow join Indian letters correctly on the chat cards.
RUN apt-get update && apt-get install -y --no-install-recommends libfribidi0 && rm -rf /var/lib/apt/lists/* && useradd --create-home app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: --root-user-action=ignore -r requirements.txt

FROM base AS dev
COPY requirements-dev.txt .
RUN pip install --no-cache-dir --only-binary=:all: --root-user-action=ignore -r requirements-dev.txt
USER app

FROM base AS prod
COPY . .
USER app
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
