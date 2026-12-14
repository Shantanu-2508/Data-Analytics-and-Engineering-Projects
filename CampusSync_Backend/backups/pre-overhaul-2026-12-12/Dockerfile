FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////data/campussync.db

WORKDIR /app

# Keep the repository's existing singular manifest name, but install it using
# the conventional requirements filename inside the image.
COPY requirement.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=10001:10001 . .
RUN mkdir -p /data \
    && chown 10001:10001 /data \
    && chmod 700 /data

USER 10001:10001

VOLUME ["/data"]
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
