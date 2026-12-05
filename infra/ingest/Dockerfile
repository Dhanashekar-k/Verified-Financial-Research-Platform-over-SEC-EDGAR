# The ingestion Lambda image (M10, ADR-080): one arm64 image, six handlers (the function's
# `image_config.command` picks one). Python 3.12 on the Lambda base, pinned by digest.
#
# Build context is a staging directory made by scripts/ingest_image.sh:
#   pipelines/        only the packages the handlers import (no Spark)
#   model/            bge-small-en-v1.5 fetched from the pinned Hugging Face revision by
#                     `scripts/stage_model.py download`, which refuses a sha256 other than the one
#                     pinned in pipelines/common/embedding_artifact.py. Never committed (data/).
#   requirements-ingest.txt   pins from uv.lock (infra/ingest/make_requirements.py)
#
#   scripts/ingest_image.sh            builds locally and prints the tag
#   YES=1 scripts/ingest_image.sh      also pushes to ECR (a cloud write)
FROM public.ecr.aws/lambda/python:3.12-arm64@sha256:910c34242c32bd607a61edb86c0aac04488c680e1ae2b9527721ae6e9b93d523

COPY requirements-ingest.txt /tmp/requirements-ingest.txt
RUN pip install --no-cache-dir -r /tmp/requirements-ingest.txt \
 && rm -f /tmp/requirements-ingest.txt

# The model sits in the image, so a cold start reads it from the image layer, not from S3.
COPY model/ /opt/model/
COPY pipelines/ ${LAMBDA_TASK_ROOT}/pipelines/

# fastembed's cache and Hugging Face's must be writable: /tmp is the only writable path in Lambda.
ENV EDGARQA_INGEST_EMBED_MODEL_DIR=/opt/model \
    EDGARQA_EMBED_MODEL_DIR=/opt/model \
    HF_HOME=/tmp/hf \
    FASTEMBED_CACHE_PATH=/tmp/fastembed \
    HF_HUB_OFFLINE=1 \
    PYTHONDONTWRITEBYTECODE=1

# The handler is set per function (image_config.command).
CMD ["pipelines.ingest.handlers.discover"]
