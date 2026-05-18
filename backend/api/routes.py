"""ContractCraft API 路由"""
import os
import time
from fastapi import APIRouter
from schemas import GenerateRequest, GenerateResponse, FixRequest, FixResponse, IntentResult, SecurityReport, RiskItem, ConversationTurn
from core.intent_parser import parse_intent
from core.dual_generator import generate_contract
from core.security_audit import run_security_audit
from core.deploy_runner import run_deploy
from core.conversation_memory import sessions, is_modification_request, is_contract_related, _CONTRACT_GUIDANCE
from core.fix_agent import fix_contract

router = APIRouter()


@router.post("/api/generate", response_model=GenerateResponse)
async def generate_contract_endpoint(req: GenerateRequest):
    """核心端点：NL → 意图解析 → 双轨生成 → 安全审计 → 沙箱部署"""
    t0 = time.time()

    # Step 0: 非合约输入校验
    if not is_contract_related(req.prompt):
        # 跳过生成，返回引导提示
        elapsed = time.time() - t0
        return GenerateResponse(
            code="",
            mode="",
            security=SecurityReport(score=0, risks=[]),
            intent=IntentResult(contract_type="", confidence=0.0, params={}),
            elapsed_seconds=round(elapsed, 1),
            guidance=_CONTRACT_GUIDANCE,
        )

    # 会话管理
    sid = req.session_id or sessions.create()
    session = sessions.get_or_create(sid)

    # 判断是否迭代修改
    last_code = session.get("last_code", "")
    is_iteration = bool(last_code and is_modification_request(req.prompt))

    # 构造 prompt
    if is_iteration:
        prompt = req.prompt
    else:
        prompt = req.prompt
        if req.prd_context:
            prompt = f"[PRD 文档上下文]\n{req.prd_context}\n\n[用户需求]\n{req.prompt}"

    if is_iteration:
        # 迭代模式：跳过意图解析，直接基于上次代码修改
        from core.dual_generator import llm_iterate_code
        code = await llm_iterate_code(last_code, prompt)
        mode = "iterated"
        intent = session.get("last_intent") or IntentResult(contract_type="custom", confidence=0.0, params={})
    else:
        # Step 1: 感知 — 意图解析
        intent = await parse_intent(prompt)

        # Step 2: 决策 — 双轨生成
        code, mode = await generate_contract(intent)

    # Step 3: 执行 — 安全审计
    security = run_security_audit(code)

    # Step 4: 执行 — 沙箱部署（评分 >= 50 才尝试）
    deploy = None
    if security.score >= 50:
        try:
            deploy = await run_deploy(code)
        except Exception as e:
            from schemas import DeployResult
            deploy = DeployResult(success=False, error=str(e)[:200])

    elapsed = time.time() - t0

    # 更新会话
    sessions.update(sid, last_code=code, last_intent=intent)
    entry = ConversationTurn(
        prompt=req.prompt,
        code=code,
        mode=mode,
        score=security.score,
        deploy_addr=deploy.address if deploy and deploy.success else "",
        gas=deploy.gas_used if deploy and deploy.success else "",
        elapsed=round(elapsed, 1),
    )
    sessions.add_history(sid, entry.dict())

    return GenerateResponse(
        code=code,
        mode=mode,
        security=security,
        deploy=deploy,
        intent=intent,
        elapsed_seconds=round(elapsed, 1),
        session_id=sid,
        history=sessions.get(sid).get("history", []),
    )


@router.post("/api/session/new")
def new_session():
    """创建新会话"""
    sid = sessions.create()
    return {"session_id": sid, "status": "ok"}


@router.get("/api/session/{sid}")
def get_session(sid: str):
    """获取会话状态（含历史）"""
    session = sessions.get(sid)
    if not session:
        return {"status": "not_found", "history": []}
    return {"status": "ok", "history": session.get("history", [])}


@router.delete("/api/session/{sid}/history/{index}")
def delete_history_turn(sid: str, index: int):
    """删除指定轮次的历史记录"""
    session = sessions.get(sid)
    if not session:
        return {"status": "error", "message": "会话不存在"}
    history = session.get("history", [])
    if index < 0 or index >= len(history):
        return {"status": "error", "message": f"索引 {index} 超出范围"}
    removed = history.pop(index)
    # 更新 last_code 为删除后的最后一条
    last = history[-1] if history else {}
    sessions.update(sid, last_code=last.get("code", "") if last else "", last_intent=None)
    return {"status": "ok", "deleted_index": index, "remaining": len(history)}


@router.post("/api/fix", response_model=FixResponse)
async def fix_contract_endpoint(req: FixRequest):
    """安全修复端点：审计风险 → 自动修复 → 重新审计"""
    t0 = time.time()
    fixed_code, fixes_applied = await fix_contract(req.code, req.risks, req.prompt)
    new_security = run_security_audit(fixed_code)
    elapsed = time.time() - t0
    return FixResponse(
        fixed_code=fixed_code,
        new_security=new_security,
        fixes_applied=fixes_applied,
        elapsed_seconds=round(elapsed, 1),
    )
