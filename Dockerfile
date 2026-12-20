# Production image for the guard API. Build: docker build -t chatbot-guard .
# Run:   docker run -p 8000:8000 -v guard-data:/data -e ADMIN_PASSWORD=... chatbot-guard
# Keys:  docker exec -it <container> python manage_keys.py add shopeasy
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    REQUIRE_API_KEY=1 DATABASE_PATH=/data/chatbot_security.db
WORKDIR /app
COPY requirements.txt requirements-joel.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-joel.txt
COPY . .
RUN useradd --create-home guard && mkdir /data && chown guard /data
USER guard
VOLUME /data
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/status')"
# One process with threads: the rate limit is kept in memory, so it must not be split across processes.
CMD ["waitress-serve", "--listen=0.0.0.0:8000", "--threads=8", "app:app"]
