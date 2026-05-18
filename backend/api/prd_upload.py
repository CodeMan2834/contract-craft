"""PRD 文档上传与解析接口"""
import os
import uuid
import tempfile
from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from core.prd_parser import extract_text, smart_summarize_prd
from core.llm_client import get_llm_config

router = APIRouter()

# 临时上传目录
UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "contractcraft_prd")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".md", ".txt", ".docx", ".pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class PRDResponse(BaseModel):
    filename: str
    file_size: int
    content: str       # 提取的文本内容（三级 pipeline 产出）
    full_length: int   # 完整文本长度
    summary_mode: str  # full / llm / keyword
    summary_label: str = ""  # 中文描述


SUMMARY_LABELS = {
    "full": "全文直传（< 4k 字符）",
    "llm": "AI 提炼摘要",
    "keyword": "关键词提取摘要",
}


@router.post("/api/upload/prd", response_model=PRDResponse)
async def upload_prd(file: UploadFile = File(...)):
    """上传 PRD 文档，自动选择最优提炼策略"""

    # 校验扩展名
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"不支持的文件格式: {ext}，仅支持 {', '.join(ALLOWED_EXTENSIONS)}")

    # 保存到临时目录
    safe_name = f"{uuid.uuid4().hex}{ext}"
    save_path = os.path.join(UPLOAD_DIR, safe_name)

    content_bytes = await file.read()
    if len(content_bytes) > MAX_FILE_SIZE:
        raise HTTPException(400, f"文件过大（最大 {MAX_FILE_SIZE//1024//1024}MB）")

    with open(save_path, "wb") as f:
        f.write(content_bytes)

    # 解析文本
    try:
        full_text = extract_text(save_path)
    except Exception as e:
        os.remove(save_path)
        raise HTTPException(400, f"文件解析失败: {str(e)}")

    # 三级 pipeline：根据长度 + API Key 自动选择策略
    cfg = get_llm_config()
    has_api_key = cfg.get("ready", False)

    content, summary_mode = await smart_summarize_prd(full_text, has_api_key=has_api_key)

    return PRDResponse(
        filename=file.filename or "unknown",
        file_size=len(content_bytes),
        content=content,
        full_length=len(full_text),
        summary_mode=summary_mode,
        summary_label=SUMMARY_LABELS.get(summary_mode, ""),
    )
