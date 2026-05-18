"""沙箱部署运行器 — 调用 Hardhat 编译部署合约"""
import subprocess
import tempfile
import os
import json
import asyncio
import re
from schemas import DeployResult, TestResult


def _extract_contract_name(code: str) -> str:
    """从 Solidity 代码中提取合约名"""
    m = re.search(r"contract\s+(\w+)", code)
    return m.group(1) if m else "GeneratedContract"


def _build_constructor_args(contract_name: str, code: str) -> list:
    """
    根据合约代码自动生成 mock 构造函数参数。

    1. 优先按已知模板名匹配（多签/Vesting/Staking）
    2. 无匹配时从 Solidity 源码正则解析 constructor 签名，按类型生成 mock 值
    """
    # === 第一步：已知模板名匹配 ===
    name_lower = contract_name.lower()

    if "multi" in name_lower and "sig" in name_lower:
        return [
            ["0x0000000000000000000000000000000000000001",
             "0x0000000000000000000000000000000000000002",
             "0x0000000000000000000000000000000000000003"],
            2,
        ]

    if "vest" in name_lower:
        now = 2000000000
        return [
            "0x0000000000000000000000000000000000000001",
            "0x0000000000000000000000000000000000000002",
            now, 31536000, 0,
        ]

    if "stak" in name_lower or "reward" in name_lower:
        return [
            "0x0000000000000000000000000000000000000001",
            "0x0000000000000000000000000000000000000002",
            "1000000000000000000",
            0,
        ]

    # === 第二步：通用 Solidity 构造函数解析（覆盖 AI 生成代码） ===
    return _parse_constructor_fallback(code)


def _parse_constructor_fallback(code: str) -> list:
    """
    从 Solidity 源码中提取 constructor 签名，按类型生成 mock 值。

    支持的 Solidity 类型:
      address, address[] → mock 地址
      uint* / int*       → 数字
      bool               → false
      string             → "mock"
      bytes*             → "0x"
    """
    # 匹配 constructor 参数列表：constructor(Type1 name1, Type2 name2, ...)
    # 注意排除 constructor() 后的 inheritance initializer 列表
    m = re.search(
        r"constructor\s*\(([^)]*)\)",
        code.replace("\n", " ").replace("\r", ""),
    )
    if not m:
        return []

    params_str = m.group(1).strip()
    if not params_str:
        return []

    # 按逗号分割参数（注意处理泛型中的逗号，如 address[] 不需要特殊处理）
    # 简单分割：Solidity 参数中没有嵌套泛型带逗号的情况
    raw_params = _split_params(params_str)

    args = []
    for raw in raw_params:
        raw = raw.strip()
        if not raw:
            continue
        # 移除变量名，保留类型
        # Solidity 变量名通常在末尾，以小写字母或 _ 开头
        # 类型包括: address, uint*, int*, bool, string, bytes*, byte, 以及数组后缀 []
        parts = raw.split()
        type_parts = []
        for p in parts:
            if p in ("memory", "calldata"):
                continue  # skip data location specifiers
            # 判断是否是变量名（小写/下划线开头、非类型关键字、不在类型关键字列表中）
            if p.startswith("_") or (
                p[0].islower()
                and not any(p.startswith(k) for k in ("address", "uint", "int", "bool", "string", "bytes", "byte"))
            ):
                continue  # skip variable name
            type_parts.append(p)

        solidity_type = " ".join(type_parts).strip()
        args.append(_mock_for_type(solidity_type))

    return args


def _split_params(params_str: str) -> list[str]:
    """智能分割构造参数，处理 address[] 等含逗号的类型"""
    parts = []
    depth = 0
    current = ""
    for ch in params_str:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    if current.strip():
        parts.append(current)
    return parts


def _mock_for_type(solidity_type: str) -> any:
    """为 Solidity 类型生成 mock 值"""
    t = solidity_type.strip()

    # address[]
    if t == "address[]":
        return [
            "0x0000000000000000000000000000000000000001",
            "0x0000000000000000000000000000000000000002",
        ]

    # uint[] / int[]
    if t.endswith("[]"):
        return [1, 2]

    # address
    if t == "address":
        return "0x0000000000000000000000000000000000000001"

    # bool
    if t == "bool":
        return False

    # string
    if t == "string":
        return "mock"

    # bytes32 / bytes
    if t.startswith("bytes"):
        return "0x0000000000000000000000000000000000000000000000000000000000000000"

    # uint256, uint64, uint128, uint8, int256, etc.
    if t.startswith("uint") or t == "uint":
        return 1
    if t.startswith("int") or t == "int":
        return -1

    # 未知类型 — 用 null，Solidity 会报错，但至少尝试了
    return 1


def _normalize_oz_imports(code: str) -> str:
    """将 OZ v5 语法和路径重写为 v4.x 兼容（项目安装的是 v4.9.6）"""
    # 路径重写
    path_fixes = [
        ("@openzeppelin/contracts/utils/ReentrancyGuard.sol",
         "@openzeppelin/contracts/security/ReentrancyGuard.sol"),
    ]
    for old, new in path_fixes:
        code = code.replace(old, new)

    # 语法重写：OZ v5 的 Ownable(msg.sender) → v4 的 Ownable()
    code = re.sub(r"Ownable\s*\(\s*msg\.sender\s*\)", "Ownable()", code)

    return code


async def run_deploy(
    solidity_code: str,
    contracts_dir: str | None = None,
    timeout: int = 45,
) -> DeployResult:
    """
    运行沙箱部署

    Args:
        solidity_code: 合约 Solidity 代码
        contracts_dir: Hardhat 项目目录（默认 ../contracts）
        timeout: 部署超时秒数

    Returns:
        DeployResult: 部署结果
    """
    if contracts_dir is None:
        # 默认路径: backend/core/../../contracts/
        _back = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        contracts_dir = os.path.join(_back, "contracts")

    if not os.path.isdir(contracts_dir):
        return DeployResult(success=False, error="contracts/ 目录不存在")

    contract_name = _extract_contract_name(solidity_code)
    sol_filename = f"{contract_name}.sol"

    # 修正 OZ v5 → v4 import 路径（兼容 AI 生成的代码）
    solidity_code = _normalize_oz_imports(solidity_code)

    # 写入合约文件到 contracts/src/
    target_dir = os.path.join(contracts_dir, "src")
    os.makedirs(target_dir, exist_ok=True)

    # 清理 src/ 中旧的 .sol 文件，避免编译冲突
    for old_sol in os.listdir(target_dir):
        if old_sol.endswith(".sol"):
            os.remove(os.path.join(target_dir, old_sol))

    sol_path = os.path.join(target_dir, sol_filename)
    with open(sol_path, "w") as f:
        f.write(solidity_code)

    script_path = os.path.join(contracts_dir, "scripts", "deploy.js")
    if not os.path.isfile(script_path):
        return DeployResult(
            success=False,
            error=f"部署脚本不存在: {script_path}",
            test_results=[TestResult(name="编译", status="fail")],
        )

    # 调用 Hardhat deploy
    try:
        constructor_args = _build_constructor_args(contract_name, solidity_code)
        args_json = json.dumps(constructor_args)
        proc = await asyncio.create_subprocess_exec(
            "node", script_path, sol_path, contract_name, args_json,
            cwd=contracts_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)

        if proc.returncode != 0:
            # 优先从 stdout 的 JSON 中提取错误（deploy.js 输出 JSON 到 stdout）
            _raw_out = stdout.decode("utf-8", errors="replace") if stdout else ""
            _raw_err = stderr.decode("utf-8", errors="replace") if stderr else ""
            out_text = _raw_out[:2000] if _raw_out else ""
            err_text = _raw_err[:1000] if _raw_err else ""
            err_msg = ""
            # 1. 从 stdout 提取 JSON 错误
            if out_text:
                try:
                    for line in reversed(out_text.split("\n")):
                        line = line.strip()
                        if line.startswith("{") and '"error"' in line:
                            err_data = json.loads(line)
                            err_msg = err_data.get("error", "")
                            break
                except (json.JSONDecodeError, IndexError):
                    pass
            # 2. 从 stderr 提取 Hardhat 编译错误
            if not err_msg and err_text:
                # 提取 "Error: " 之后的内容，或取前 300 字符
                err_match = re.search(r"(?:Error|error)[:\s]+(.+?)(?:\n|$)", err_text)
                if err_match:
                    err_msg = err_match.group(1).strip()[:300]
                else:
                    err_msg = err_text.strip()[:300]
            # 3. 回退到原始输出
            if not err_msg:
                err_msg = (out_text.strip()[:200] or err_text.strip()[:200] or "未知错误")
            return DeployResult(
                success=False,
                error=err_msg,
                test_results=[TestResult(name="编译", status="fail")],
            )

        # 解析部署结果（处理 Windows GBK 编码）
        try:
            output = stdout.decode("utf-8").strip()
        except UnicodeDecodeError:
            output = stdout.decode("gbk", errors="replace").strip()
        # 取最后一行 JSON
        for line in reversed(output.split("\n")):
            line = line.strip()
            if line.startswith("{"):
                try:
                    data = json.loads(line)
                    return DeployResult(
                        success=True,
                        address=data.get("address"),
                        gas_used=data.get("gas_used"),
                        test_results=[
                            TestResult(name="编译", status="pass"),
                            TestResult(name="部署", status="pass", gas=data.get("gas_used")),
                        ],
                    )
                except json.JSONDecodeError:
                    continue

        # 无法解析
        return DeployResult(
            success=False,
            error=f"无法解析部署输出: {output[:300]}",
            test_results=[TestResult(name="编译", status="pass"), TestResult(name="部署", status="fail")],
        )

    except asyncio.TimeoutError:
        return DeployResult(
            success=False,
            error=f"部署超时 (>{timeout}s)",
            test_results=[TestResult(name="编译", status="pass"), TestResult(name="部署", status="fail", gas="timeout")],
        )
    except FileNotFoundError:
        return DeployResult(
            success=False,
            error="Node.js 未安装或 hardhat 未配置",
            test_results=[TestResult(name="环境检查", status="fail")],
        )
    except Exception as e:
        return DeployResult(
            success=False,
            error=str(e)[:500],
            test_results=[TestResult(name="部署", status="fail")],
        )
