"""LLM API 配置管理路由"""
from fastapi import APIRouter
from pydantic import BaseModel
from core.llm_client import get_llm_config, update_llm_config, LLM_PROVIDERS

router = APIRouter()


class LLMConfigRequest(BaseModel):
    provider: str          # deepseek / openai / siliconflow / custom
    api_key: str = ""
    base_url: str | None = None
    model: str | None = None


@router.get("/api/llm/config")
def get_config():
    """获取当前 LLM 配置（不暴露完整 API Key）"""
    cfg = get_llm_config()
    cfg["providers"] = {
        k: {"label": v["label"], "base_url": v["base_url"], "model": v["model"]}
        for k, v in LLM_PROVIDERS.items()
    }
    return cfg


@router.put("/api/llm/config")
def set_config(req: LLMConfigRequest):
    """更新 LLM 配置"""
    cfg = update_llm_config(
        provider=req.provider,
        api_key=req.api_key,
        base_url=req.base_url,
        model=req.model,
    )
    return cfg
