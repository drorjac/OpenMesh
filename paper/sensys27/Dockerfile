# Runs the whole artifact headless. Both Zenodo records are downloaded by DOI into /cache on the first run.
#   docker build -t sensys27-artifact .
#   docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
# While the COSMOS record is still a draft, add  -e ZENODO_TOKEN=<token that can read it>
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 SENSYS27_CACHE=/cache MPLBACKEND=Agg
WORKDIR /artifact
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sensys27/ sensys27/
COPY data/ data/
COPY notebooks/ notebooks/
COPY run_all.sh .
CMD ["bash", "run_all.sh"]
