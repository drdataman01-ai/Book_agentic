# One image for the allocation agent (A2A) and the two MCP servers; choose with SERVICE when deploying.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY harbor ./harbor
COPY allocation_agent ./allocation_agent
COPY data ./data
COPY offline_models.py finance_server.py logistics_server.py ./
ENV SERVICE=allocation
CMD ["sh", "-c", "if [ \"$SERVICE\" = allocation ]; then python -m allocation_agent.a2a_app; else python ${SERVICE}_server.py; fi"]
