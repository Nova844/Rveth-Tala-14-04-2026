FROM python:3.11-slim

# Install system dependencies for WeasyPrint
# Note: Added --no-install-recommends and updated libgdk-pixbuf package name
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-cffi \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python dependencies
# Copy requirements and install Python dependencies
COPY src/invoice_service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared libraries
COPY layers/common/python/rvlib /app/rvlib

# Copy application code
COPY src/invoice_service/app.py .
COPY src/invoice_service/templates/ ./templates/

# Ensure /app is in PYTHONPATH to find rvlib
ENV PYTHONPATH=/app

# Expose port
EXPOSE 8080

# Run the application
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]