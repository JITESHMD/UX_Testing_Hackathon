import uvicorn

from config.settings import get_settings

settings = get_settings()
uvicorn.run("app.main:app", host=settings.host, port=settings.port, log_config=None,
            timeout_graceful_shutdown=5)
