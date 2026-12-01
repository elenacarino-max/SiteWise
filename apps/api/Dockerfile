FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch

COPY pyproject.toml README.md ./
COPY src/ src/
RUN python -m pip install --no-cache-dir '.[api,agent,db]'

COPY apps/api/sitewise_api/ apps/api/sitewise_api/
CMD ["python", "-m", "uvicorn", "--app-dir", "apps/api", "sitewise_api.main:app", "--host", "0.0.0.0", "--port", "8001"]
