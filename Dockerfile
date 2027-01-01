FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements-runtime.txt requirements-linux.txt ./
RUN --mount=type=cache,target=/root/.cache/pip python -m pip install --only-binary=:all: -r requirements-linux.txt \
    && python -m pip check
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libx11-6 libxext6 libxrender1 libatomic1 libexpat1 libxft2 libxcursor1 \
    && rm -rf /var/lib/apt/lists/* \
    && sumo --version && netgenerate --version && netconvert --version
COPY entropy/ entropy/
COPY configs/ configs/
COPY data/ data/
COPY scripts/container.sh scripts/container.sh
RUN mkdir outputs && chown 10001:10001 outputs
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/v1/health', timeout=4).close()"]
CMD ["sh","scripts/container.sh"]
