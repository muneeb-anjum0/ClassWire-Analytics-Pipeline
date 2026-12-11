FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir '.[analytics,dashboard]' && useradd --create-home --uid 10001 reviewer
COPY dbt ./dbt
COPY dashboard ./dashboard
COPY .streamlit ./.streamlit
RUN chown -R reviewer:reviewer /app
USER reviewer
