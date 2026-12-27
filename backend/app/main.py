"""FastAPI application entry point for Twiggy Genie Commerce API (Phase 4)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.agent import router as agent_router
from app.api.ai_health import router as ai_health_router
from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.dishes import router as dishes_router
from app.api.eval import router as eval_router
from app.api.group_orders import router as group_orders_router
from app.api.health import router as health_router
from app.api.orders import router as orders_router
from app.api.restaurants import router as restaurants_router
from app.api.suggestions import router as suggestions_router
from app.api.users import router as users_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Phase 4 Twiggy Genie Commerce API backed by PostgreSQL. "
            "Includes authentication, dietary profiles, allergen rules, delivery addresses, "
            "carts, secure order confirmation protocol, order lifecycle simulator, and Commerce APIs."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    if settings.cors_origin_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(restaurants_router)
    application.include_router(dishes_router)
    application.include_router(auth_router)
    application.include_router(users_router)
    application.include_router(eval_router)
    application.include_router(cart_router)
    application.include_router(orders_router)
    application.include_router(agent_router)
    application.include_router(ai_health_router)
    application.include_router(suggestions_router)
    application.include_router(group_orders_router)

    return application


app = create_app()
