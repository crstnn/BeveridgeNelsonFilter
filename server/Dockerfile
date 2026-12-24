FROM python:3.13-slim-bookworm

ENV R_VERSION=4.4.2
ENV R_HOME=/opt/R/${R_VERSION}/lib/R
ENV LD_LIBRARY_PATH=${R_HOME}/lib PATH=/opt/R/${R_VERSION}/bin:${PATH}

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && curl -fsSLo /tmp/r.deb https://cdn.posit.co/r/debian-12/pkgs/r-${R_VERSION}_1_amd64.deb \
    && apt-get install -y --no-install-recommends /tmp/r.deb \
    && rm -rf /tmp/r.deb /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# The base image has no compiled standard library, which slows down every start
RUN python -m compileall -q -j 0 /usr/local/lib/python3.13 /app
RUN useradd --uid 10001 --no-create-home app
USER app

# Gunicorn reads PORT and WEB_CONCURRENCY (the number of workers) from the environment
ENV WEB_CONCURRENCY=2
# OpenBLAS starts a thread per host core, and on a 1-CPU instance they slow each other down
ENV OPENBLAS_NUM_THREADS=1
CMD ["gunicorn", "--threads=4", "--limit-request-line", "8190", "--timeout", "38", "wsgi:app"]
