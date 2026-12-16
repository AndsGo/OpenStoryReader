FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
WORKDIR /app
COPY packaging/runtime.txt /app/packaging/runtime.txt
RUN pip install --no-cache-dir --only-binary=:all: -r packaging/runtime.txt
COPY . .
RUN python packaging/prepare.py && pip install --no-cache-dir --no-deps . && pip check && mkdir -p /library /data && chown 10001:10001 /data && cp -r src/openstoryreader/examples/books /library/
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp OSR_DATA_DIR=/data
USER 10001:10001
EXPOSE 8766 8768
ENTRYPOINT ["openstoryreader", "--share", "--root", "/library"]
