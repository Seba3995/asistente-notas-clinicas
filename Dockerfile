FROM python:3.12.4-slim-bookworm@sha256:a3e58f9399353be051735f09be0316bfdeab571a5c6a24fd78b92df85bcb2d85
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /usr/local/bin/uv

WORKDIR /app
ENV PYTHONUTF8=1 MPLCONFIGDIR=/tmp/matplotlib

COPY . .
RUN uv sync --locked --no-dev --no-python-downloads

USER 10001:10001
EXPOSE 8000
CMD [".venv/bin/python", "experiments/01_comprension_datos.py"]
