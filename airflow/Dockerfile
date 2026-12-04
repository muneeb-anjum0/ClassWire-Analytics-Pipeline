FROM docker.io/apache/airflow:2.10.5-python3.12
USER root
RUN python -m venv /opt/classwire && chown -R airflow:root /opt/classwire
USER airflow
WORKDIR /opt/classwire-project
COPY --chown=airflow:root pyproject.toml README.md ./
COPY --chown=airflow:root src ./src
COPY --chown=airflow:root dbt ./dbt
RUN /opt/classwire/bin/pip install --no-cache-dir '.[analytics,classwire]'
COPY --chown=airflow:root airflow/dags /opt/airflow/dags
USER root
RUN mkdir -p /opt/airflow-state && chown airflow:root /opt/airflow-state
USER airflow
