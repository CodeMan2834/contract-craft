"""安全审计模块 — 执行层：Slither 静态分析 + 手写规则双引擎

架构：
  1. 优先调用 Slither（工业级静态分析）
  2. Slither 不可用时降级到手写规则引擎（10+ 模式）
  3. 统一评分卡（0-100）
"""

import subprocess
import tempfile
import os
import json
import re
import shutil
import site
from schemas import SecurityReport, RiskItem


# ==============================================================
# 方案 A：Slither 静态分析引擎
# ==============================================================

_SLITHER_CMD = ["python", "-m", "slither"]  # Windows 下用 python -m 确保 PATH 正确

# 查找 solc 编译器位置
_SOLC_DIR = None
try:
    import site
    _user_scripts = os.path.join(site.USER_BASE, "Python311", "Scripts")
    if os.path.isfile(os.path.join(_user_scripts, "solc.exe")):
        _SOLC_DIR = os.path.abspath(_user_scripts)
except Exception:
    pass


def _slither_available() -> bool:
    """检查 Slither 是否已安装"""
    try:
        r = subprocess.run([*_SLITHER_CMD, "--version"], capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


_IMPACT_LEVEL_MAP = {
    "high": "high",
    "medium": "medium",
    "low": "low",
    "informational": "low",
    "optimization": "low",
}


def _run_slither_analysis(code: str) -> dict | None:
    """
    调用 Slither 分析合约代码

    策略：将合约写入 Hardhat 项目 src/ 目录下，
    Slither 运行时可自然解析 node_modules 中的 OpenZeppelin 依赖。
    """
    # 查找 Hardhat 项目根目录
    project_dir = _find_hardhat_project()
    if not project_dir:
        return None

    src_dir = os.path.join(project_dir, "src")
    if not os.path.isdir(src_dir):
        return None

    # 写入临时合约文件
    tmp_sol = os.path.join(src_dir, "_audit_temp.sol")
    json_out = tmp_sol + ".json"
    try:
        with open(tmp_sol, "w", encoding="utf-8") as f:
            f.write(code)

        env = os.environ.copy()
        if _SOLC_DIR:
            env["PATH"] = _SOLC_DIR + os.pathsep + env.get("PATH", "")

        # 预编译 Hardhat 以加速 Slither
        try:
            subprocess.run(
                ["npx", "hardhat", "compile"],
                capture_output=True, timeout=120,
                cwd=project_dir, env=env,
            )
        except Exception:
            pass

        # Slither 语法: slither <project_dir> --json <file> [flags]
        # 使用 --compile-force-framework hardhat 让 Hardhat 处理依赖解析
        result = subprocess.run(
            [
                *_SLITHER_CMD,
                project_dir,  # 项目目录，非单个文件
                "--json", json_out,
                "--exclude-dependencies",
                "--exclude", "naming-convention,pragma-solidity,assembly",
                "--compile-force-framework", "hardhat",
            ],
            capture_output=True, text=True, timeout=90,
            cwd=project_dir, env=env,
        )

        # Slither 有时返回非零但分析成功（找到 issue 也算非零）
        if os.path.exists(json_out):
            with open(json_out, "r", encoding="utf-8") as f:
                return json.load(f)

        return None

    except subprocess.TimeoutExpired:
        return None
    except Exception:
        return None
    finally:
        # 清理临时文件
        _safe_remove(tmp_sol)
        _safe_remove(json_out)
        _safe_remove(tmp_sol + ".json")


def _find_hardhat_project() -> str | None:
    """查找 Hardhat 项目目录（含 hardhat.config.js 和 node_modules）"""
    # 策略 1: 从 CWD 向上查找
    start = os.getcwd()
    for _ in range(5):
        if os.path.isfile(os.path.join(start, "hardhat.config.js")):
            return start
        start = os.path.dirname(start)

    # 策略 2: 查找 project_root/contracts/hardhat.config.js
    for sub in ["contracts", "hardhat"]:
        p = os.path.join(os.getcwd(), sub, "hardhat.config.js")
        if os.path.isfile(p):
            return os.path.dirname(p)

    return None


def _parse_slither_output(slither_json: dict) -> list[RiskItem]:
    """解析 Slither JSON 输出为统一风险列表"""
    risks = []
    for d in slither_json.get("results", {}).get("detectors", []):
        impact = d.get("impact", "low")
        risks.append(RiskItem(
            level=_IMPACT_LEVEL_MAP.get(impact, "low"),
            title=d.get("check", "unknown"),
            message=(d.get("description") or "").strip()[:300],
            lines=d.get("source_mapping", {}).get("lines", []),
        ))
    return risks


# ==============================================================
# 方案 B：手写安全规则引擎（增强版）
# ==============================================================

# --- B1: 高危模式 ---
_HIGH_RISK_PATTERNS = [
    (r"tx\.origin", "禁止使用 tx.origin 做身份验证（钓鱼攻击风险，应使用 msg.sender）"),
    (r"delegatecall", "delegatecall 可被利用执行任意代码，建议避免使用"),
    (r"selfdestruct", "selfdestruct 会永久销毁合约及余额"),
    (r"call\.value\s*\(", "低级别 call.value 转账易受重入攻击"),
    (r"\.call\{value:", "低级别 call{value} 需检查返回值并警惕重入"),
    (r"assembly\s*\{", "使用内联汇编需谨慎审计"),
    (r"receive\s*\(.*\)\s*external\s*payable\s*\{[^}]*call[^}]*\}",
     "receive() 中调用外部合约是典型重入攻击入口"),
]

# --- B2: 中危模式 ---
_MEDIUM_RISK_PATTERNS = [
    (r"gasleft\(\)", "gasleft 使用可能导致条件竞争"),
    (r"block\.timestamp", "block.timestamp 可能被矿工操纵"),
    (r"block\.number", "block.number 在不同链上不一致"),
    (r"\.transfer\s*\(", ".transfer() 限制 2300 gas，推荐使用 call{value}"),
    (r"keccak256\(abiode.encodePacked", "abi.encodePacked 可能产生哈希碰撞，推荐 encode"),
    (r"\bapprove\b", "approve 的 front-running 问题：先改非零值再改零值"),
    (r"\bmsg\.value\b.*\bfor\b", "在循环中使用 msg.value 可能导致逻辑错误"),
]

# --- B3: 低风险 / 代码质量 ---
_LOW_RISK_PATTERNS = [
    (r"require\s*\(\s*[^,]+\)", True, "require 缺少错误消息参数"),
    (r"\bpragma\b", True, "缺少 pragma solidity 版本声明"),
    (r"\babstract\b", True, "缺少 abstract 修饰符可能导致编译警告"),
]

# --- B4: 缺失检查（存在即好评，缺少即风险） ---
_MISSING_CHECKS = [
    (r"SPDX-License-Identifier", "low", "缺少 SPDX License 标识符"),
    (r"\bevent\b", "low", "未定义任何事件（建议关键操作添加事件）"),
    (r"\brevert\b", "low", "未使用 revert/require 做异常处理"),
]


def _pattern_to_readable(pattern: str) -> str:
    """将 regex 模式转为人可读的风险描述"""
    mapping = {
        r"tx\.origin": "使用 tx.origin 做身份验证（钓鱼攻击风险）",
        r"delegatecall": "使用 delegatecall（可被利用执行任意代码）",
        r"selfdestruct": "使用 selfdestruct（将永久销毁合约）",
        r"call\.value\s*\(": "使用低级别 call.value 转账（重入攻击风险）",
        r"\.call\{value:": "使用低级别 call{value}（需检查返回值）",
        r"assembly\s*\{": "使用内联汇编（需谨慎审计）",
        r"receive\s*\(.*\)\s*external\s*payable\s*\{[^}]*call[^}]*\}": "receive() 中调用外部合约（重入攻击入口）",
        r"gasleft\(\)": "使用 gasleft()（可能导致条件竞争）",
        r"block\.timestamp": "依赖 block.timestamp（可能被矿工操纵）",
        r"block\.number": "依赖 block.number（不同链上不一致）",
        r"\.transfer\s*\(": "使用 .transfer()（限制 2300 gas）",
        r"keccak256\(abiode.encodePacked": "使用 abi.encodePacked（哈希碰撞风险）",
        r"\bapprove\b": "使用 approve()（front-running 风险）",
        r"\bmsg\.value\b.*\bfor\b": "在循环中使用 msg.value（逻辑错误风险）",
    }
    if pattern in mapping:
        return mapping[pattern]
    # fallback：截取模式前 40 字符
    return f"检测到风险模式: {pattern[:40]}"


def _basic_security_check(code: str) -> list[RiskItem]:
    """增强版基础安全检查 — 20+ 规则，含行号"""
    risks = []
    lines = code.split("\n")

    def find_lines(pattern: str) -> list[int]:
        """返回匹配模式的所有行号（1-based）"""
        result = []
        for i, line in enumerate(lines, 1):
            if re.search(pattern, line):
                result.append(i)
        return result

    # 高危模式检查
    for pattern, msg in _HIGH_RISK_PATTERNS:
        matched_lines = find_lines(pattern)
        if matched_lines:
            # 用自然语言描述替代 regex 作为标题
            readable_title = _pattern_to_readable(pattern)
            risks.append(RiskItem(
                level="high",
                title=readable_title,
                message=msg,
                lines=matched_lines,
            ))

    # 中危模式检查
    for pattern, msg in _MEDIUM_RISK_PATTERNS:
        matched_lines = find_lines(pattern)
        if matched_lines:
            readable_title = _pattern_to_readable(pattern)
            risks.append(RiskItem(
                level="medium",
                title=readable_title,
                message=msg,
                lines=matched_lines,
            ))

    # 低风险检查
    for pattern, exists_is_bad, msg in _LOW_RISK_PATTERNS:
        matched = find_lines(pattern)
        if (len(matched) > 0) == exists_is_bad:
            risks.append(RiskItem(
                level="low",
                title=msg,
                message=f"模式: {pattern}",
                lines=matched,
            ))

    # 缺失项检查
    for pattern, level, msg in _MISSING_CHECKS:
        matched = find_lines(pattern)
        if not matched:
            risks.append(RiskItem(
                level=level,
                title=msg,
                message=f"代码中未匹配到: {pattern}",
                lines=[],
            ))

    # OpenZeppelin 版本检查
    oz_imports = re.findall(r"@openzeppelin/contracts[^;]+", code)
    if oz_imports:
        risks.append(RiskItem(
            level="info",
            title=f"OpenZeppelin 依赖 ({len(oz_imports)} 个引用)",
            message="检测到 OpenZeppelin 合约引用，编译将验证版本兼容性",
        ))

    # 代码复杂度
    lines = code.split("\n")
    if len(lines) > 300:
        risks.append(RiskItem(
            level="low",
            title="合约过长",
            message=f"合约 {len(lines)} 行，超过 300 行建议拆分",
        ))
    elif len(lines) > 100:
        risks.append(RiskItem(
            level="info",
            title=f"合约行数: {len(lines)}",
            message="中等规模合约，建议保持模块化",
        ))

    # 函数数量
    func_count = len(re.findall(r"function\s+\w+", code))
    if func_count > 20:
        risks.append(RiskItem(
            level="low",
            title=f"函数过多 ({func_count})",
            message="超过 20 个函数，建议拆分合约",
        ))

    # 构造函数检查
    if not re.search(r"constructor\s*\(", code):
        risks.append(RiskItem(
            level="low",
            title="缺少构造函数",
            message="合约未定义 constructor，可能无法正确初始化",
        ))

    return risks


# ==============================================================
# 评分卡
# ==============================================================

def _calculate_score(risks: list[RiskItem]) -> int:
    """计算安全评分（0-100）"""
    score = 100
    for r in risks:
        if r.level == "high":
            score -= 30
        elif r.level == "medium":
            score -= 10
        elif r.level == "low":
            score -= 3
        else:  # info
            score -= 1
    return max(0, score)


# ==============================================================
# 工具函数
# ==============================================================

def _safe_remove(path: str):
    """安全删除文件，忽略不存在的路径"""
    try:
        if os.path.isfile(path):
            os.unlink(path)
        elif os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass


def _truncate(text: str, max_len: int) -> str:
    """截断字符串到指定长度"""
    return text if len(text) <= max_len else text[:max_len] + "..."


# ==============================================================
# 统一入口
# ==============================================================

def run_security_audit(code: str) -> SecurityReport:
    """执行安全审计 — 双引擎策略

    优先级:
      1. Slither 引擎（工业级，需要 slither-analyzer 安装）
      2. 手写规则引擎（20+ 规则，零依赖）
    """
    # 尝试 Slither
    if _slither_available():
        try:
            slither_out = _run_slither_analysis(code)
            if slither_out and slither_out.get("results", {}).get("detectors") is not None:
                risks = _parse_slither_output(slither_out)
                score = _calculate_score(risks)
                return SecurityReport(score=score, risks=risks, mode="slither")
        except Exception:
            pass

    # 保底方案：手写规则引擎
    risks = _basic_security_check(code)
    score = _calculate_score(risks)
    return SecurityReport(score=score, risks=risks, mode="basic")
