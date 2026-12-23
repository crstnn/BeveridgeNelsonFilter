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

# Heroku sets PORT, which gunicorn binds to by default
CMD ["gunicorn", "--workers=2", "--threads=3", "--limit-request-line", "8190", "--timeout", "21", "wsgi:app"]
