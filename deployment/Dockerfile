FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8001

# Install the smallest set the backend needs at runtime.
# To enable the LLM path and/or Key Vault, pass build args:
#   docker build --build-arg INSTALL_LLM=1 --build-arg INSTALL_AZURE=1 ...
ARG INSTALL_LLM=0
ARG INSTALL_AZURE=0

COPY requirements-core.txt ./requirements-core.txt
COPY requirements-llm.txt  ./requirements-llm.txt
COPY requirements-azure.txt ./requirements-azure.txt

RUN pip install --upgrade pip \
 && pip install -r requirements-core.txt \
 && if [ "$INSTALL_LLM"   = "1" ]; then pip install -r requirements-llm.txt;   fi \
 && if [ "$INSTALL_AZURE" = "1" ]; then pip install -r requirements-azure.txt; fi

COPY app ./app
COPY schema ./schema

EXPOSE 8001

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
