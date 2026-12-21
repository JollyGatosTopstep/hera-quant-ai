FROM python:3.12-slim
WORKDIR /app
COPY --chmod=644 hera.py rules.json requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -c "import hera" && mkdir /state && chown 65534 /state
USER 65534
ENV HERA_DB=/state/hera.sqlite HERA_KILL=/state/STOP
ENTRYPOINT ["python", "hera.py"]
