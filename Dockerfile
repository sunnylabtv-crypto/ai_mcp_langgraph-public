FROM python:3.11-slim

WORKDIR /app

# Dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY main.py .
COPY langgraph_app/ ./langgraph_app/

# Port
EXPOSE 7002

# Environment defaults
ENV LANGGRAPH_HOST=0.0.0.0
ENV LANGGRAPH_PORT=7002
ENV LOG_LEVEL=INFO

CMD ["python", "main.py"]
