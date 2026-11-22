# Runs the whole artifact headless. Both Zenodo records are downloaded by DOI into /cache on the first run.
#   (give the Docker engine 8 GB of memory: Docker Desktop, Settings > Resources; colima start --memory 8)
#   docker build -t sensys27-artifact .
#   docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
# Interactive (JupyterLab on port 8888): add  -p 8888:8888  and append  jupyter lab --ip=0.0.0.0 --no-browser --allow-root
# While the COSMOS record is still a draft, add  -e ZENODO_TOKEN=<token that can read it>
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 SENSYS27_CACHE=/cache MPLBACKEND=Agg
WORKDIR /artifact
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py *.ipynb run_all.sh ./
COPY data/ data/
CMD ["bash", "run_all.sh"]
