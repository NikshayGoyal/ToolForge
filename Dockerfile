FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-api-linux.lock .
RUN python -m pip install --no-cache-dir -r requirements-api-linux.lock
COPY toolforge /app/toolforge
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["python","-m","uvicorn","toolforge.api:app","--host","0.0.0.0","--port","8000","--workers","1"]
