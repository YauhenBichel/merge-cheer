FROM python:3.15-alpine
COPY src/celebrate.py /pipe/celebrate.py
ENV ACTION_PATH=/pipe
ENTRYPOINT ["python3", "/pipe/celebrate.py"]
