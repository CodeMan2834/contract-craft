"""ContractCraft API Server — FastAPI 入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from api.routes import router
from api.llm_config import router as llm_router
from api.prd_upload import router as prd_router
import os

app = FastAPI(
    title="ContractCraft",
    description="自然语言驱动的智能合约自动生成与安全审计 Agent",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(llm_router)
app.include_router(prd_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "contractcraft"}


# 挂载前端静态文件（放在路由之后，避免覆盖 API 路径）
_frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
