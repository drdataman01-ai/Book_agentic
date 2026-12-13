# One image for both read-only MCP servers; choose with SERVER when deploying.
# Run make_transactions.py and train_model.py first: the recorded data is copied in.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY northgate ./northgate
COPY data/transactions.npz data/decisions.npz data/case_library.npz data/cards.npz \
     data/merchants.npz data/model_card.json data/START_DATE ./data/
COPY scoring_server.py card_history_server.py ./
ENV SERVER=scoring_server.py
CMD ["sh", "-c", "python $SERVER"]
