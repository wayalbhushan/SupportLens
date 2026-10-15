FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files and committed evaluation data
COPY src/ ./src/
COPY app/ ./app/
COPY data/processed/ ./data/processed/
COPY data/golden/ ./data/golden/
COPY REPORT.md .
COPY README.md .

ENV PYTHONUNBUFFERED=1
ENV PORT=8000
ENV DEMO_MODE=cached

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
