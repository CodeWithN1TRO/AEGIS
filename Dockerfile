FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/aegis
COPY pyproject.toml README.md ./
COPY aegis/ aegis/
RUN python -m pip install --no-cache-dir . \
    && useradd --uid 10001 --create-home aegis \
    && mkdir -p /var/lib/aegis \
    && chown aegis:aegis /var/lib/aegis
USER aegis
WORKDIR /home/aegis
ENTRYPOINT ["python", "-m", "aegis"]
CMD ["serve", "--no-browser", "--audit-db", "/var/lib/aegis/history.sqlite"]
