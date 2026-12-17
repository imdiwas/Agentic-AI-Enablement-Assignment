# KEYSAI agent for Amazon Bedrock AgentCore Runtime.
# AgentCore Runtime runs ARM64 containers: build with
#   docker buildx build --platform linux/arm64 --provenance=false ...
# (scripts/build_images.py does this and pushes to ECR.)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DOCKER_CONTAINER=1 \
    AGENT_OBSERVABILITY_ENABLED=true \
    OTEL_PYTHON_DISTRO=aws_distro \
    OTEL_PYTHON_CONFIGURATOR=aws_configurator

WORKDIR /app
COPY requirements.txt .
# Behind a TLS-inspecting proxy (Cloudflare WARP), pass a CA bundle that includes
# the proxy's root certificate: --secret id=ca_bundle,src=<bundle.pem>. It is
# mounted only for this step and is not stored in the image. Optional.
RUN --mount=type=secret,id=ca_bundle \
    if [ -s /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi \
 && pip install --no-cache-dir -r requirements.txt

COPY keysai/ ./keysai/

RUN useradd --uid 1000 --create-home keysai
USER keysai

EXPOSE 8080
# opentelemetry-instrument (ADOT) sends traces of each invocation (Bedrock, Gateway,
# DynamoDB calls) to CloudWatch / X-Ray.
CMD ["opentelemetry-instrument", "python", "-m", "keysai.app"]
