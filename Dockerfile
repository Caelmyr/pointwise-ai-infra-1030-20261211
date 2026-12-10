FROM python:3.11-slim
WORKDIR /concord
COPY src src
ENV PYTHONPATH=/concord/src CONCORD_DB=/state/reviews.sqlite PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python3", "-m", "concord", "serve", "--host", "0.0.0.0"]
