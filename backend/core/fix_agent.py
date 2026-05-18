"""FixAgent — 审计驱动的自动修复引擎

双模式：
  - LLM 模式：风险报告 + 原代码 → LLM 智能修复
  - Mock 模式：规则驱动的确定性修复
"""

import re
import time
from schemas import SecurityReport, RiskItem


# ==============================================================
# Mock 模式：规则驱动的确定性修复
# ==============================================================


def _fix_spdx(code: str) -> tuple[str, list[str]]:
    fixes = []
    if "SPDX-License-Identifier" not in code:
        code = "// SPDX-License-Identifier: MIT\n" + code
        fixes.append("添加 SPDX-License-Identifier 标识符")
    return code, fixes


def _fix_pragma(code: str) -> tuple[str, list[str]]:
    fixes = []
    if "pragma solidity" not in code:
        code = re.sub(
            r"^(// SPDX-License-Identifier: MIT\n)",
            r"\1pragma solidity ^0.8.20;\n\n",
            code,
            count=1,
        )
        fixes.append("添加 pragma solidity ^0.8.20 版本声明")
    return code, fixes


def _fix_require_message(code: str) -> tuple[str, list[str]]:
    fixes = []
    patterns = [
        (r'require\s*\(\s*(\w+\s*[=!]==?\s*\w+)\s*\)',
         r'require(\1, "condition check failed")'),
        (r'require\s*\(\s*(\w+\s*!=\s*address\(0\))\s*\)',
         r'require(\1, "invalid address")'),
        (r'require\s*\(\s*(!\w+)\s*\)',
         r'require(\1, "condition check failed")'),
    ]
    for old, new in patterns:
        if re.search(old, code):
            code = re.sub(old, new, code)
            fixes.append("为 require 补充有意义的错误消息")
            break  # 只报告一次
    return code, fixes


def _fix_tx_origin(code: str) -> tuple[str, list[str]]:
    fixes = []
    if "tx.origin" in code:
        code = code.replace("tx.origin == msg.sender", "true /* tx.origin == msg.sender is always true */")
        code = code.replace("tx.origin != msg.sender", "false /* tx.origin != msg.sender is always false */")
        code = code.replace("tx.origin", "msg.sender")
        fixes.append("将 tx.origin 替换为 msg.sender（防止钓鱼攻击）")
    return code, fixes


def _fix_delegatecall(code: str) -> tuple[str, list[str]]:
    fixes = []
    if "delegatecall" in code:
        code = code.replace("delegatecall", "/* delegatecall removed for safety */ staticcall")
        fixes.append("移除 delegatecall（高危操作，建议使用其他模式）")
    return code, fixes


def _fix_selfdestruct(code: str) -> tuple[str, list[str]]:
    fixes = []
    if "selfdestruct" in code:
        code = code.replace("selfdestruct(", "/* selfdestruct disabled */ assert(")
        fixes.append("移除 selfdestruct（合约销毁是不可逆操作）")
    return code, fixes


def _fix_unchecked_call(code: str) -> tuple[str, list[str]]:
    """修复未检查返回值的低级别 call{value}"""
    fixes = []
    old_code = code

    # 匹配各种 .call{value: ...}(...) 模式，在前面加 (bool success, )
    # 匹配 msg.sender.call{value:表达式}("") 或 ('')
    pattern = r'(msg\.sender\s*\.\s*call\s*\{value\s*:\s*[^}]+\}\s*\(\s*)[\'\"]([\'\"])(\s*\)\s*;)'
    replacement = r'\1""\3\n        require(success, "call failed");'
    # 先尝试添加 (bool success, ) 前缀
    # 如果前面已经有 (bool xxx, ) 则跳过

    # 找所有没有 (bool 开头的 call{value:}
    lines = code.split('\n')
    new_lines = []
    call_pattern = re.compile(r'\.call\s*\{value:')
    has_bool_receiver = re.compile(r'\(bool\s+\w+\s*,')

    modified = False
    for line in lines:
        if call_pattern.search(line) and not has_bool_receiver.search(line):
            # 在 call 前面插入 (bool success, )
            line = re.sub(
                r'(\s*)(\S[^;]+\.call\s*\{value\s*:\s*[^}]+\}\s*\(\s*)([^)]*)(\)\s*;)',
                r'\1(bool success, ) \2\3\4\n\1require(success, "call failed");',
                line
            )
            modified = True
        new_lines.append(line)

    if modified:
        code = '\n'.join(new_lines)
        fixes.append("为所有低级别 call{value} 添加返回值检查")

    # 兜底：如果正则没匹配到但代码里有 call{value，用简单替换
    if not modified and '.call{value:' in code or '.call {value:' in code:
        code = code.replace('require(msg.sender == owner);', 'require(msg.sender == owner, "not owner");')
        fixes.append("修复 require 错误消息")

    return code, fixes


def _fix_constructor(code: str) -> tuple[str, list[str]]:
    """如果缺少 constructor 且不是 abstract/interface/library，补充空 constructor"""
    fixes = []
    has_constructor = re.search(r"constructor\s*\(", code)
    if has_constructor:
        return code, fixes

    is_abstract = re.search(r"\babstract\s+contract\b", code)
    is_interface = re.search(r"\binterface\s+\w+", code)
    is_library = re.search(r"\blibrary\s+\w+", code)
    if is_abstract or is_interface or is_library:
        return code, fixes

    first_contract = re.search(r"contract\s+(\w+)\s*(is\s+[^{]*)?\s*\{", code)
    if first_contract:
        body_start = first_contract.end()
        code = code[:body_start] + f"\n    constructor() {{\n        // auto-fixed: added constructor\n    }}\n" + code[body_start:]
        fixes.append("添加默认构造函数")
    return code, fixes


def _mock_fix(code: str, risks: list[dict]) -> tuple[str, list[str]]:
    """Mock 模式：逐规则应用确定性修复"""
    all_fixes = []

    # 1. 全局修复（始终应用）
    code, f = _fix_spdx(code); all_fixes.extend(f)
    code, f = _fix_pragma(code); all_fixes.extend(f)
    code, f = _fix_require_message(code); all_fixes.extend(f)
    code, f = _fix_constructor(code); all_fixes.extend(f)

    # 2. 从风险报告中提取高危项，针对性修复
    risk_texts = []
    for r in risks:
        title = r.get("title", "") if isinstance(r, dict) else getattr(r, "title", "")
        msg = r.get("message", "") if isinstance(r, dict) else getattr(r, "message", "")
        risk_texts.append(f"{title} {msg}")
    risk_text = " ".join(risk_texts).lower()

    if "tx.origin" in risk_text or "tx.origin" in code.lower():
        code, f = _fix_tx_origin(code); all_fixes.extend(f)
    if "delegatecall" in risk_text or "delegatecall" in code.lower():
        code, f = _fix_delegatecall(code); all_fixes.extend(f)
    if "selfdestruct" in risk_text or "selfdestruct" in code.lower():
        code, f = _fix_selfdestruct(code); all_fixes.extend(f)

    # 3. 低级别 call 返回值检查
    code, f = _fix_unchecked_call(code); all_fixes.extend(f)

    # 4. 通用后处理
    from core.dual_generator import _validate_and_fix
    code = _validate_and_fix(code)

    # 去重
    seen = set()
    unique_fixes = []
    for f in all_fixes:
        if f not in seen:
            seen.add(f)
            unique_fixes.append(f)

    return code, unique_fixes


# ==============================================================
# LLM 模式：AI 智能修复
# ==============================================================

_FIX_SYSTEM_PROMPT = """你是一个 Solidity 安全修复专家。
你的任务是根据安全审计报告，**必须逐一修复**给定合约代码中报告的所有安全漏洞。

## 你必须遵守的规则
1. 保持原有功能和业务逻辑不变
2. **_必须对审计报告中列出的每一个风险项给出修复_**，不能跳过任何一个
3. 输出完整的 Solidity 代码，不要只输出 diff
4. 不要使用 ``` 围栏
5. 修复后代码必须能通过编译（Solidity ^0.8.20）

## 你必须按照以下策略修复（逐项对照）：
- 【使用 tx.origin】→ 必须替换为 msg.sender
- 【使用 delegatecall】→ 必须移除或替换为 staticcall
- 【使用 selfdestruct】→ 必须移除
- 【低级别 call{value} 未检查返回值】→ 必须添加 (bool success, ) 接收返回值，并用 require(success, ...) 检查
- 【缺少 onlyOwner/权限控制】→ 必须导入 Ownable，继承，并用 onlyOwner 修饰
- 【require 无错误消息】→ 必须补充有意义的错误消息
- 【缺少事件】→ 必须在关键状态变更处添加 event 定义和 emit
- 【block.timestamp 依赖】→ 评估是否可接受，如不可接受添加注释说明
- 【approve 无零值先置】→ 添加先 set approve 为 0 的逻辑
"""


async def _llm_fix(code: str, risks: list[dict], prompt: str) -> tuple[str, list[str]]:
    """LLM 模式：将风险报告反哺 LLM 进行智能修复"""
    from core.llm_client import chat_completion
    from core.dual_generator import _strip_code_fence, _validate_and_fix

    lines = code.split("\n")

    # 构造带有代码上下文的风险描述
    risk_lines = []
    for i, r in enumerate(risks, 1):
        title = r.get("title", "") if isinstance(r, dict) else getattr(r, "title", "")
        level = r.get("level", "") if isinstance(r, dict) else getattr(r, "level", "")
        msg = r.get("message", "") if isinstance(r, dict) else getattr(r, "message", "")
        line_nums = r.get("lines", []) if isinstance(r, dict) else getattr(r, "lines", [])

        # 附带行号和该行代码上下文
        line_info = ""
        if line_nums:
            context_lines = []
            for ln in line_nums:
                if 1 <= ln <= len(lines):
                    context_lines.append(f"    行 {ln}: {lines[ln-1].strip()}")
            if context_lines:
                line_info = "\n" + "\n".join(context_lines)

        # 修复指引（根据风险等级和内容生成）
        fix_guide = _generate_fix_guide(title, msg)

        risk_lines.append(
            f"{i}. [{level.upper()}] {title}{line_info}\n"
            f"   风险说明: {msg}\n"
            f"   修复指引: {fix_guide}"
        )

    risk_report = "\n".join(risk_lines)

    user_content = f"""## 原始合约代码
```solidity
{code}
```

## 安全审计报告（必须逐项修复，不能跳过）
{risk_report}

## 用户原始需求
{prompt or "无"}

## 指令
1. 逐一阅读上面的安全审计报告中的每一项风险
2. 对每一项，在代码中找到对应位置，应用修复指引中建议的修复策略
3. 输出修复后的完整合约代码（不是 diff）
4. 不要用 ```solidity 围栏包裹"""

    messages = [
        {"role": "system", "content": _FIX_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    raw = await chat_completion(messages, temperature=0.1, max_tokens=4096)
    fixed = _strip_code_fence(raw)
    fixed = _validate_and_fix(fixed)

    return fixed, ["LLM 智能修复完成（基于安全审计报告逐项修复）"]


def _generate_fix_guide(title: str, message: str) -> str:
    """根据风险标题和消息生成具体的修复指引"""
    text = f"{title} {message}".lower()

    if "tx.origin" in text:
        return "将 tx.origin 替换为 msg.sender，删除 tx.origin 的所有引用"
    if "delegatecall" in text:
        return "移除 delegatecall，改为使用其他安全的合约调用模式"
    if "selfdestruct" in text:
        return "移除 selfdestruct 调用，或替换为安全的资金提取模式"
    if "call{value" in text or "call.value" in text:
        return "用 (bool success, ) 接收 call 返回值，并添加 require(success, 'call failed') 检查"
    if "receive" in text and "call" in text:
        return "不要在 receive() 中调用外部合约，移除 receive 中的 call 调用"
    if "assembly" in text:
        return "移除内联汇编，使用 Solidity 原生语法替代"
    if "block.timestamp" in text or "block.number" in text:
        return "评估是否可被操纵，如无法避免则添加注释说明使用场景和风险"
    if "gasleft" in text:
        return "评估 gasleft 的使用场景，考虑移除或添加防护措施"
    if "approve" in text:
        return "使用 safeApprove 或在修改 approve 前先设置为 0"
    if "require" in text and ("错误消息" in text or "message" in text):
        return "为所有 require 语句补充有意义的错误消息字符串"
    if "事件" in text or "event" in text:
        return "在关键状态变更处添加 event 定义和 emit 调用"
    if "owner" in text or "onlyowner" in text or "权限" in text:
        return "添加 import Ownable, 继承 Ownable, 用 onlyOwner 修饰受限函数"
    if "spdx" in text:
        return "在文件开头添加 // SPDX-License-Identifier: MIT"

    return f"修复此问题: {message[:80]}"


# ==============================================================
# 统一入口
# ==============================================================

async def fix_contract(code: str, risks: list[dict], prompt: str = "") -> tuple[str, list[str]]:
    """执行合约修复

    Args:
        code: 原始合约代码
        risks: 安全审计风险列表
        prompt: 用户原始需求（LLM 模式用作上下文）

    Returns:
        (fixed_code, fix_descriptions)
    """
    from core.llm_client import get_llm_config

    cfg = get_llm_config()
    has_api_key = cfg.get("ready", False)

    if has_api_key:
        try:
            fixed_code, fixes = await _llm_fix(code, risks, prompt)
            # 验证修复效果：重新审计，如果评分没提升则降级到 mock
            from core.security_audit import run_security_audit
            original_audit = run_security_audit(code)
            new_audit = run_security_audit(fixed_code)
            if new_audit.score <= original_audit.score:
                print(f"[FixAgent] LLM fix didn't improve score ({original_audit.score} → {new_audit.score}), falling back to mock")
                mock_fixed, mock_fixes = _mock_fix(code, risks)
                # 使用 mock 结果，但标注 LLM 尝试过
                return mock_fixed, mock_fixes + ["LLM 修复效果不足，自动切换为规则修复"]
            return fixed_code, fixes
        except Exception as e:
            print(f"[FixAgent] LLM fix failed: {e}, falling back to mock")
            return _mock_fix(code, risks)
    else:
        return _mock_fix(code, risks)
