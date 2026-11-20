FROM python:3.10-slim

WORKDIR /app

# Install system dependencies including awscli
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    awscli \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all project files
COPY . .

# Expose web application port
EXPOSE 8080

# Run Streamlit on port 8080
ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8080", "--server.address=0.0.0.0"]
