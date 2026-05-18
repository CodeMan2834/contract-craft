"""双轨生成引擎 — 决策层：模板匹配 or LLM 自由生成"""
import re
from schemas import IntentResult
from core.template_lib import compile_template
from core.llm_client import chat_completion

CODE_GEN_SYSTEM_PROMPT = """你是一个 Solidity 合约代码生成专家。
用 Solidity ^0.8.20 实现以下需求。

## 安全性规则（必须遵守）
1. 必须使用 import 引入 @openzeppelin/contracts/... 标准库（除非合约极简单）
2. 禁止使用：tx.origin、delegatecall、selfdestruct、assembly
3. 状态变量修改必须在外部调用之前（checks-effects-interactions 模式）
4. 外部函数必须使用 appropriate 可见性（public/external），并考虑是否需要 nonReentrant
5. 所有关键状态变更必须 emit 事件
6. 使用 OpenZeppelin 的 Ownable 做访问控制，必要时用 ReentrancyGuard

## 代码质量规则
7. 必须包含 SPDX-License-Identifier 和 constructor
8. 对外接口函数必须添加 NatSpec 注释（/// @param / @return）
9. require 错误信息要有意义（如 "insufficient balance"），不能为空
10. 代码逻辑用 // 注释说明
11. 当 override 父类函数时，必须使用 override 关键字，且 visibility（public/external）必须与父类一致
12. 输出纯 solidity 代码，不要用 ``` 围栏

## 参考示例
```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

/// @title 示例代币合约
/// @notice 这是一个标准的 ERC20 代币实现
contract ExampleToken is ERC20, Ownable {
    event TokensMinted(address indexed to, uint256 amount);

    constructor() ERC20("Example", "EX") Ownable() {
        _mint(msg.sender, 1000000 * 10 ** decimals());
    }

    /// @notice 铸造新代币
    /// @param to 接收地址
    /// @param amount 铸造数量
    function mint(address to, uint256 amount) external onlyOwner {
        _mint(to, amount);
        emit TokensMinted(to, amount);
    }

    /// @notice 提取合约中的 ETH
    function withdraw() external onlyOwner {
        uint256 balance = address(this).balance;
        (bool ok, ) = payable(msg.sender).call{value: balance}("");
        require(ok, "withdraw failed");
    }
}
```

注意：只输出 solidity 代码，不要有任何解释。不要包含 ``` 围栏。"""


ITERATION_SYSTEM_PROMPT = """你是一个 Solidity 合约代码修改专家。
你收到一个现有 Solidity 合约的完整代码和一个修改需求。

请严格按照以下规则操作：
1. 在现有合约的完整代码基础上进行修改
2. 输出完整的 Solidity 代码，不要只输出 diff
3. 遵循原有代码的风格和命名约定
4. 如果新增 import，请按字母顺序插入
5. 保留原有的 SPDX、pragma、所有已有函数和事件
6. 不要使用 ``` 围栏

## 安全性规则
- 使用 OpenZeppelin 的 Ownable 做访问控制
- 禁止使用 tx.origin、delegatecall、selfdestruct、assembly
- 关键状态变更必须 emit 事件
- require 错误信息不能为空
- 当 override 父类函数时，必须使用 override 关键字，且 visibility 必须与父类一致
"""


async def generate_contract(intent: IntentResult, last_code: str = "", modification_prompt: str = ""):
    """双轨决策：
    - 如果传入了 last_code 和修改需求 → 迭代修改模式
    - 否则：confidence >= 0.8 且 contract_type != 'custom' → 模板模式
    - 否则 → LLM 自由生成
    返回：(code, mode)
    """
    # 迭代修改模式
    if last_code and modification_prompt:
        code = await llm_iterate_code(last_code, modification_prompt)
        return code, "iterated"

    # 首次生成
    if intent.confidence >= 0.8 and intent.contract_type != "custom":
        try:
            code = compile_template(intent.contract_type, intent.params)
            return code, "template"
        except ValueError:
            pass

    code = await llm_generate_code(intent)
    return code, "ai_generated"


async def llm_generate_code(intent: IntentResult) -> str:
    """调用 LLM 生成 Solidity 代码"""
    user_content = intent.custom_logic or str(intent.params)
    if intent.contract_type != "custom":
        user_content = f"合约类型: {intent.contract_type}\n参数: {intent.params}"

    messages = [
        {"role": "system", "content": CODE_GEN_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
    raw = await chat_completion(messages, temperature=0.25, max_tokens=4096)
    code = _strip_code_fence(raw)
    # 后处理校验
    code = _validate_and_fix(code)
    return code


def _strip_code_fence(text: str) -> str:
    """清理 LLM 输出中的 markdown 围栏"""
    text = text.strip()
    m = re.search(r"```(?:solidity)?\s*([\s\S]*?)```", text)
    return m.group(1).strip() if m else text


def extract_contract_name(code: str) -> str:
    """从 Solidity 代码中提取合约名称"""
    m = re.search(r"contract\s+(\w+)", code)
    return m.group(1) if m else "GeneratedContract"


def _validate_and_fix(code: str) -> str:
    """后处理校验与自动修复常见问题"""
    fixes = []

    # 1. 确保 SPDX 头存在
    if "SPDX-License-Identifier" not in code:
        code = "// SPDX-License-Identifier: MIT\n" + code
        fixes.append("add SPDX")

    # 2. 确保 pragma 存在
    if "pragma solidity" not in code:
        code = re.sub(
            r"^(//.*\n)?",
            r"\1pragma solidity ^0.8.20;\n\n",
            code,
            count=1,
        )
        fixes.append("add pragma")

    # 3. 确保 constructor 存在（跳过 interface/abstract/library）
    first_contract = re.search(r"contract\s+(\w+)\s*(is\s+[^{]*)?\s*\{", code)
    if first_contract:
        has_constructor = re.search(r"constructor\s*\(", code)
        is_abstract = re.search(r"\babstract\s+contract\b", code)
        is_interface = re.search(r"\binterface\s+\w+", code)
        is_library = re.search(r"\blibrary\s+\w+", code)
        if not has_constructor and not is_abstract and not is_interface and not is_library:
            # 在第一个合约体内插入空 constructor
            body_start = first_contract.end()
            indent = "    "
            code = code[:body_start] + f"\n{indent}constructor() {{\n{indent}{indent}// TODO: initialize\n{indent}}}\n" + code[body_start:]
            fixes.append("add constructor")

    # 4. 修复 override 可见性问题：external override 父类的 public virtual → public override
    code = _fix_override_visibility(code)

    return code


def _fix_override_visibility(code: str) -> str:
    """修复常见的 override 可见性问题:
    - ERC20Burnable.burnFrom 是 public virtual，AI 常生成 external onlyOwner
    """
    # 匹配 function burnFrom(...) external ... { 模式，将其改为 public
    code = re.sub(
        r'(function\s+burnFrom\s*\([^)]*\))\s+external\s+(override\s+)?(onlyOwner\s+)?\{',
        r'\1 public override \3{',
        code,
    )
    return code


async def llm_iterate_code(last_code: str, modification_prompt: str) -> str:
    """迭代修改：基于现有代码 + 修改需求 → 新代码"""
    messages = [
        {"role": "system", "content": ITERATION_SYSTEM_PROMPT},
        {"role": "user", "content": (
            f"现有合约代码：\n```solidity\n{last_code}\n```\n\n"
            f"修改需求：{modification_prompt}"
        )},
    ]
    raw = await chat_completion(messages, temperature=0.2, max_tokens=4096)
    code = _strip_code_fence(raw)
    code = _validate_and_fix(code)
    return code
