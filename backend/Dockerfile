FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["sh", "-c", "i=1; until alembic upgrade head; do if [ \"$i\" -ge 15 ]; then echo 'Database migration failed after 15 attempts'; exit 1; fi; echo \"Database not ready, retrying ($i/15)...\"; i=$((i+1)); sleep 2; done && python -m app.seed && uvicorn app.main:app --host 0.0.0.0"]