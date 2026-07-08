FROM python:3.12-slim

RUN useradd -m -u 10001 appuser
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY service ./service
COPY tests ./tests
COPY pyproject.toml .

USER appuser
EXPOSE 8005
CMD ["uvicorn", "service.app:app", "--host", "0.0.0.0", "--port", "8005"]
