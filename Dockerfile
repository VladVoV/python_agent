FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent/ agent/
RUN useradd --create-home appuser && chown appuser /app
USER appuser
ENTRYPOINT ["python", "-m", "agent"]
