FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FIELDNOTE_HOST=0.0.0.0 CAMPUSFEST_DATA_DIR=/var/data
WORKDIR /app
COPY serve.py prepare_data.py app.js index.html styles.css data.json ./
COPY "Attendee Dataset.xlsx" "./Attendee Dataset.xlsx"
COPY "Attendee_Growth_Strategy.pdf" "./Attendee_Growth_Strategy.pdf"
COPY "RISA Labs Growth APM Assignment.pdf" "./RISA Labs Growth APM Assignment.pdf"
EXPOSE 8000
CMD ["python", "serve.py"]
