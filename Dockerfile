FROM mcr.microsoft.com/playwright/python:v1.55.0-noble
RUN pip install --no-cache-dir playwright==1.55.0
RUN install -d -o pwuser -g pwuser -m 700 /state
USER pwuser
COPY login.py /app/login.py
ENTRYPOINT ["python","-B","/app/login.py"]
COPY alerts.py /app/alerts.py
