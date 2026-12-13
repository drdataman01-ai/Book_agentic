# One image for both HR MCP servers; choose the server with SERVER when deploying.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY data/directory.json ./data/directory.json
COPY hr_directory_server.py hr_ticket_server.py ./
ENV SERVER=hr_directory_server.py
CMD ["sh", "-c", "python $SERVER"]
