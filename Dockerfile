# One image for all four services; compose.yaml picks which one each container runs.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.lock .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.lock

RUN useradd --uid 10001 --create-home app && mkdir /data && chown app /data

COPY common/ common/
COPY claims_management/ claims_management/
COPY document_store/ document_store/
COPY policy_admin/ policy_admin/
COPY gateway/ gateway/

# No secrets are built in: they arrive as environment variables when a container starts.
USER app
