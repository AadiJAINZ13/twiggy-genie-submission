FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8010 \
    TWIGGY_USER_DB=/state/twiggy_users.sqlite3 TWIGGY_CONTAINER=1 \
    GENIE_USE_LLM=0 WEB_CONCURRENCY=1
RUN useradd --create-home --uid 10001 genie && mkdir /state && chown genie:genie /state
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py ./
COPY backend/ ./backend/
COPY twiggy_catalog/ ./twiggy_catalog/
COPY twiggy_search/ ./twiggy_search/
COPY twiggy_auth/ ./twiggy_auth/
COPY twiggy_orders/ ./twiggy_orders/
COPY twiggy_mcp/ ./twiggy_mcp/
COPY twiggy_genie/ ./twiggy_genie/
COPY twiggy_web/ ./twiggy_web/
COPY step10/ ./step10/
COPY step11/ ./step11/
COPY twiggy_meals/ ./twiggy_meals/
COPY twiggy_memory/ ./twiggy_memory/
COPY twiggy_semantic/ ./twiggy_semantic/
COPY twiggy_graph/ ./twiggy_graph/
COPY twiggy_pareto/ ./twiggy_pareto/
COPY twiggy_negotiate/ ./twiggy_negotiate/
COPY twiggy_whatif/ ./twiggy_whatif/
COPY twiggy_feedback/ ./twiggy_feedback/
COPY twiggy_ocr/ ./twiggy_ocr/
COPY twiggy_recovery/ ./twiggy_recovery/
COPY twiggy_cache/ ./twiggy_cache/
COPY twiggy_recommend/ ./twiggy_recommend/
COPY twiggy_guardrails/ ./twiggy_guardrails/
COPY twiggy_alternatives/ ./twiggy_alternatives/
COPY twiggy_perf/ ./twiggy_perf/
COPY twiggy_cartopt/ ./twiggy_cartopt/
COPY twiggy_explain/ ./twiggy_explain/
COPY twiggy_analytics/ ./twiggy_analytics/
COPY twiggy_concurrency/ ./twiggy_concurrency/
COPY twiggy_deploy/ ./twiggy_deploy/
COPY twiggy_security/ ./twiggy_security/
COPY data/*twiggy_genie_v1*.zip ./data/
RUN python -m twiggy_catalog && chmod -R a-w /app
USER genie
EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python","-m","twiggy_deploy.health"]
CMD ["python","-m","twiggy_deploy.launch"]
