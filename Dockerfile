FROM python:3.14.5-slim-trixie@sha256:c845af9399020c7e562969a13689e929074a10fd057acd1b1fad06a2fb068e97
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt deploy/constraints.txt ./
RUN --mount=type=cache,id=reclaml-release-pip,target=/root/.cache/pip \
    python -m pip install --timeout 120 --retries 6 --only-binary=:all: -c constraints.txt -r requirements.txt && python -m pip check \
    && groupadd -g 10001 reclaml && useradd -u 10001 -g 10001 -M -s /usr/sbin/nologin reclaml
COPY deploy/models.sha256 deploy/serve.py deploy/init_key.py deploy/ingress.py deploy/weights.py deploy/probe.py ./
COPY --chmod=0444 distribution/classifier.joblib models/
COPY --chmod=0444 distribution/candidate.joblib models/experiments/phase3/
RUN chmod 0555 models models/experiments models/experiments/phase3 && sha256sum -c models.sha256
COPY src/ src/
COPY knowledge/ knowledge/
COPY web/ web/
USER 10001:10001
RUN python -c "from src.ml_service import REGISTRY, Classifier; [Classifier(m) for m in REGISTRY.values()]"
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=12s --retries=3 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=3)"]
CMD ["python","serve.py"]
