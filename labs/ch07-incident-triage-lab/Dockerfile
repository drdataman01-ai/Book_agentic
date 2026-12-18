# One image for both SRE MCP servers; choose with SERVER when deploying.
# Run `python make_incidents.py` first: the replay data is copied into the image.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY parcelpoint ./parcelpoint
COPY data ./data
COPY telemetry_server.py actions_server.py ./
ENV SERVER=telemetry_server.py
CMD ["sh", "-c", "python $SERVER"]
