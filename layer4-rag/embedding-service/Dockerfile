# Self-hosted embedding model for KEYSAI (Lambda container image, x86_64).
# Stage 1 downloads BAAI/bge-small-en-v1.5 (ONNX export, ~130 MB) from Hugging Face.
# Stage 2 is the Lambda Python base image with only ONNX Runtime + tokenizers.

FROM python:3.12-slim AS model
ARG MODEL_ID=BAAI/bge-small-en-v1.5
# Behind a TLS-inspecting proxy (Cloudflare WARP), pass a CA bundle that includes
# the proxy's root certificate: --secret id=ca_bundle,src=<bundle.pem>. It is
# mounted only for the download steps and is not stored in the image. Optional.
RUN --mount=type=secret,id=ca_bundle \
    if [ -s /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle SSL_CERT_FILE=/run/secrets/ca_bundle REQUESTS_CA_BUNDLE=/run/secrets/ca_bundle; fi \
 && pip install --no-cache-dir "huggingface_hub>=0.25,<3" \
 && python -c "from huggingface_hub import snapshot_download; snapshot_download('${MODEL_ID}', local_dir='/model', allow_patterns=['onnx/model.onnx', 'tokenizer.json', 'tokenizer_config.json', 'config.json', 'special_tokens_map.json'])"

FROM public.ecr.aws/lambda/python:3.12
COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN --mount=type=secret,id=ca_bundle \
    if [ -s /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi \
 && pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt
COPY --from=model /model ${LAMBDA_TASK_ROOT}/model
COPY app.py embedder.py qdrant_store.py chunking.py lexical.py hybrid.py ${LAMBDA_TASK_ROOT}/
ENV MODEL_DIR=${LAMBDA_TASK_ROOT}/model \
    MODEL_NAME=BAAI/bge-small-en-v1.5
CMD ["app.handler"]
