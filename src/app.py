from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from src.core.errors import register_error_handlers
from src.modules.auth.router import router as auth_router
from src.modules.catalog.router import categories_router, products_router
from src.modules.orders.router import router as orders_router

app = FastAPI(title='FastAPI E-commerce API')

register_error_handlers(app)


@app.get('/')
def index() -> str:
    return 'Hello World'


@app.get('/home')
def render_home() -> FileResponse:
    return FileResponse(path=Path(__file__).parent / 'static' / 'index.html')


for router in (auth_router, categories_router, products_router, orders_router):
    app.include_router(router)
