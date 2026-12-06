FROM python:3.11

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x ./introspection.sh

EXPOSE 5000

ENTRYPOINT ["python3"]
CMD ["-m", "openapi_server"]
