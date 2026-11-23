# Packs the whole project into one container, so it runs the same on any computer.
# Owner: Ziling Yan.
#
# Build it once:
#   docker build -t airbnb360 .
# Run the tests inside it:
#   docker run --rm airbnb360
# Run one listing through every agent:
#   docker run --rm airbnb360 uv run python -m src.graph.run 31630602
# Use real model answers by passing your local .env file (never copy the key into the image):
#   docker run --rm --env-file .env airbnb360 uv run python -m src.graph.run 31630602
#
# Open the dashboard (all four agents, the checker and the combined plan):
#   docker run --rm -p 8501:8501 airbnb360 uv run streamlit run app/dashboard.py --server.address 0.0.0.0 --server.headless true
# then open http://localhost:8501 in a browser. Stop it with Ctrl+C.

FROM python:3.12-slim

# uv installs the exact package versions written in uv.lock.
RUN pip install --no-cache-dir uv

WORKDIR /app

# Install packages first, so Docker can reuse this step when only the code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

# Then copy the code and the sample data.
COPY . .
RUN uv sync --locked

EXPOSE 8501

CMD ["uv", "run", "pytest", "-q"]
