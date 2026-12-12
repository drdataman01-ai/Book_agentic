# One image for all three MCP servers; choose the server with SERVER when deploying.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY cymbal ./cymbal
COPY returns_server.py orders_server.py crm_server.py ./
ENV SERVER=returns_server.py
CMD ["sh", "-c", "python $SERVER"]
