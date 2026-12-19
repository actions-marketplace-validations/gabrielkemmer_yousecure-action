FROM python:3.12-alpine
LABEL org.opencontainers.image.source="https://github.com/gabrielkemmer/yousecure-action"
LABEL org.opencontainers.image.description="Official Host You Secure Cloud CLI container image"
RUN apk add --no-cache curl && \
    curl -fsSL https://yousecure.io/cli/yousecure.py -o /usr/local/bin/yousecure && \
    chmod +x /usr/local/bin/yousecure
ENTRYPOINT ["yousecure"]
