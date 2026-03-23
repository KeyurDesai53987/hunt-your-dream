FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY jobhunt/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY jobhunt/ /app/jobhunt/

ENV PYTHONUNBUFFERED=1
ENV PORT=5001

EXPOSE 5001

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5001", "jobhunt.web.app:app"]
