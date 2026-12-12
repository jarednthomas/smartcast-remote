FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY remote.py app_catalog.py .
ENV PORT=8100
EXPOSE 8100
CMD ["python", "-u", "remote.py"]