"""ContractCraft 数据模型"""
from pydantic import BaseModel
from typing import Optional


class GenerateRequest(BaseModel):
    prompt: str
    prd_context: str = ""  # PRD 文档上下文
    session_id: str = ""   # 会话 ID（对话记忆）


class IntentResult(BaseModel):
    contract_type: str       # erc20 / erc721 / multisig / custom
    confidence: float         # 0.0~1.0
    params: dict              # 提取的参数
    custom_logic: str = ""    # 自定义需求描述


class RiskItem(BaseModel):
    level: str                # high / medium / low
    title: str
    message: str = ""
    lines: list[int] = []


class SecurityReport(BaseModel):
    score: int                # 0-100
    risks: list[RiskItem]
    mode: str = "slither"     # slither / basic


class TestResult(BaseModel):
    name: str
    status: str               # pass / fail
    gas: Optional[str] = None


class DeployResult(BaseModel):
    success: bool
    address: Optional[str] = None
    gas_used: Optional[str] = None
    error: Optional[str] = None
    test_results: list[TestResult] = []


class ConversationTurn(BaseModel):
    prompt: str
    code: str
    mode: str = ""
    score: int = 0
    deploy_addr: str = ""
    gas: str = ""
    elapsed: float = 0


class FixRequest(BaseModel):
    code: str
    prompt: str = ""
    session_id: str = ""
    risks: list[dict] = []


class FixResponse(BaseModel):
    fixed_code: str
    new_security: SecurityReport
    fixes_applied: list[str] = []
    elapsed_seconds: float = 0


class GenerateResponse(BaseModel):
    code: str
    mode: str                 # template / ai_generated
    security: SecurityReport
    deploy: Optional[DeployResult] = None
    intent: IntentResult
    elapsed_seconds: float = 0
    session_id: str = ""      # 会话 ID
    history: list[ConversationTurn] = []  # 对话历史
    guidance: str = ""        # 非合约输入的引导提示
