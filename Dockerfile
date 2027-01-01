FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY autopilot ./autopilot
COPY data ./data
COPY config.yaml dashboard.py ./
RUN useradd --create-home autopilot && mkdir /state && chown autopilot:autopilot /state
USER autopilot
