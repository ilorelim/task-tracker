FROM python:3.12-slim AS builder 

WORKDIR /app

COPY requirements.txt .

RUN pip install --prefix=/install --no-cache-dir -r requirements.txt

FROM python:3.12-slim AS runtime 

COPY --from=builder /install /usr/local

COPY main.py .

RUN useradd -m appuser -s /bin/bash

USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
