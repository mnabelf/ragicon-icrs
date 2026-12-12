FROM python:3.14-slim

WORKDIR /app

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Instal library lebih dulu agar ter-cache oleh Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Salin semua skrip Python di root beserta folder web/
COPY . .

EXPOSE 8000
CMD ["uvicorn", "web.api:app", "--host", "0.0.0.0", "--port", "8000"]