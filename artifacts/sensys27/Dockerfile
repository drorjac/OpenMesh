# Runs the whole artifact headless. Default: the bundled samples in data/, no download.
#   (give the Docker engine 8 GB of memory: Docker Desktop, Settings > Resources; colima start --memory 8)
#   docker build -t sensys27-artifact .
#   docker run --rm -v "$PWD/figures:/artifact/figures" sensys27-artifact
# Full data (the Zenodo records by DOI, about 635 MB, into /cache):
#   docker run --rm -e SENSYS27_DATA=full -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
# Interactive (JupyterLab on port 8888): add  -p 8888:8888  and append  jupyter lab --ip=0.0.0.0 --no-browser --allow-root
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 SENSYS27_CACHE=/cache MPLBACKEND=Agg
WORKDIR /artifact
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py *.ipynb run_all.sh README.md LICENS[E] ./
COPY data/ data/
CMD ["bash", "run_all.sh"]
