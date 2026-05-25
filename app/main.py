import logging

from sanic import Sanic, response

from app.config.settings import settings
from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.payments import payments_bp
from app.routes.users import user_bp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = Sanic("PaymentSystemAPI")

app.config.CORS_ORIGINS = (
    [o.strip() for o in settings.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]
    or "*"
)
app.config.CORS_METHODS = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"]
app.config.CORS_ALLOW_HEADERS = ["Authorization", "Content-Type"]

app.blueprint(auth_bp)
app.blueprint(user_bp)
app.blueprint(admin_bp)
app.blueprint(payments_bp)


@app.middleware("response")
async def security_headers(request, resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    if settings.is_production:
        resp.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )


@app.get("/health")
async def health_check(request):
    return response.json({"status": "healthy"})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8000,
        debug=settings.DEBUG,
        access_log=settings.DEBUG,
    )
