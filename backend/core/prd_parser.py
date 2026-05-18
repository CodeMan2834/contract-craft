"""PRD 文档解析 — 三级 Pipeline：全文 / LLM 提炼 / 关键词提取"""
import os
import re

# ==============================================================
# 一级：全文提取（< 4k chars）
# ==============================================================

def extract_text(file_path: str) -> str:
    """根据扩展名选择解析器"""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".md":
        return _parse_md(file_path)
    elif ext == ".txt":
        return _parse_txt(file_path)
    elif ext == ".docx":
        return _parse_docx(file_path)
    elif ext == ".pdf":
        return _parse_pdf(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")


import locale


def _read_text_with_fallback(path: str) -> str:
    """尝试多种编码读取文本文件，兼容 Windows 中文环境"""
    encodings = ["utf-8", locale.getpreferredencoding(), "gbk", "gb2312", "latin-1"]
    for enc in encodings:
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, LookupError):
            continue
    # 终极保底：latin-1 永远不会解码失败
    with open(path, "r", encoding="latin-1") as f:
        return f.read()


def _parse_md(path: str) -> str:
    return _read_text_with_fallback(path)


def _parse_txt(path: str) -> str:
    return _read_text_with_fallback(path)


def _parse_docx(path: str) -> str:
    from docx import Document
    doc = Document(path)
    paragraphs = [p.text for p in doc.paragraphs]
    return "\n".join(paragraphs)


def _parse_pdf(path: str) -> str:
    from pypdf import PdfReader
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


# ==============================================================
# 三级：关键词提取（无 API Key 时使用）
# ==============================================================

_CONTRACT_KEYWORDS = {
    "erc20": ["erc20", "代币", "token", "通证", "积分", "erc-20"],
    "erc721": ["erc721", "nft", "数字藏品", "藏品", "erc-721"],
    "multisig": ["多签", "multisig", "多人签名", "共同管理"],
    "erc1155": ["erc1155", "多代币", "半同质化", "erc-1155"],
    "vesting": ["线性解锁", "锁仓", "vesting", "分期释放", "归属", "时间锁"],
    "staking": ["质押", "挖矿", "staking", "权益质押", "流动性挖矿"],
}

_FEATURE_KEYWORDS = {
    "mintable": ["增发", "mint", "铸造", "发行"],
    "burnable": ["销毁", "burn", "销毁"],
    "pausable": ["暂停", "pausable", "紧急停止", "熔断"],
    "fee": ["手续费", "fee", "税收", "交易费", "费率"],
    "whitelist": ["白名单", "whitelist", "allowlist"],
    "supply": ["supply", "追踪", "总量追踪", "供应量"],
}


def keyword_summarize_prd(text: str) -> str:
    """通过关键词扫描提取合约相关需求（Tier 3）"""
    text_lower = text.lower()
    lines = text.split("\n")

    # 1. 检测合约类型
    detected_types = []
    for ctype, keywords in _CONTRACT_KEYWORDS.items():
        if any(k in text_lower for k in keywords):
            detected_types.append(ctype)

    # 2. 检测功能特性
    detected_features = []
    for feat, keywords in _FEATURE_KEYWORDS.items():
        if any(k in text_lower for k in keywords):
            detected_features.append(feat)

    # 3. 提取名称（中英文）
    name = None
    name_patterns = [
        r"(?:合约)?名称[：:为是]?\s*['\"]?(\w+)['\"]?",
        r"名字[叫为是]?\s*['\"]?(\w+)['\"]?",
        r"contract\s+name[:\s]*['\"]?(\w+)['\"]?",
        r"name[:\s]*['\"]?(\w+)['\"]?",
        r"symbol[:\s]*['\"]?(\w+)['\"]?",
    ]
    for pat in name_patterns:
        m = re.search(pat, text)
        if m:
            cand = m.group(1)
            if cand and 2 < len(cand) < 30:
                name = cand
                break

    # 4. 提取数字参数
    supply = _extract_number(text, ["总量", "总供应", "supply", "total supply"])
    duration = _extract_number(text, ["时长", "duration", "解锁期", "周期"])
    min_stake = _extract_number(text, ["最低质押", "min stake", "最低金额", "起投"])

    # 5. 构建结构化摘要
    parts = ["[PRD 关键词提取摘要]\n"]

    if detected_types:
        parts.append(f"检测到合约类型: {', '.join(detected_types)}")
    if name:
        parts.append(f"合约名称: {name}")
    if detected_features:
        parts.append(f"功能需求: {', '.join(detected_features)}")
    if supply:
        parts.append(f"代币总量: {supply}")
    if duration:
        parts.append(f"时间参数: {duration}")
    parts.append("")

    # 6. 提取含有合约关键词的原始段落
    relevant_lines = []
    signal_words = set()
    for kw_set in _CONTRACT_KEYWORDS.values():
        signal_words.update(kw_set)
    for kw_set in _FEATURE_KEYWORDS.values():
        signal_words.update(kw_set)
    signal_words.update(["合约", "address", "function", "require", "constructor"])

    for line in lines:
        line_s = line.strip()
        if not line_s:
            continue
        if any(k in line_s.lower() for k in signal_words):
            relevant_lines.append(line_s)

    if relevant_lines:
        parts.append("相关原文段落:")
        parts.extend(relevant_lines[:20])

    return "\n".join(parts)


def _extract_number(text: str, keywords: list[str]) -> str | None:
    """从文本中提取关键词后的数字"""
    text_lower = text.lower()
    for kw in keywords:
        patterns = [
            rf"{kw}[^\d]*?(\d[\d,.]*)\s*(万|亿)?",
        ]
        for pat in patterns:
            m = re.search(pat, text_lower, re.IGNORECASE)
            if m:
                num = m.group(1).replace(",", "")
                unit = m.group(2) if m.lastindex == 2 else ""
                try:
                    val = float(num)
                    if unit == "万":
                        val *= 10000
                    elif unit == "亿":
                        val *= 100000000
                    # 转为易读格式
                    if val >= 1e18:
                        return f"{int(val)} (1e18)"
                    elif val >= 1e6:
                        return str(int(val))
                    elif val >= 1000:
                        return str(int(val))
                    else:
                        return str(val)
                except ValueError:
                    return num
    return None


# ==============================================================
# 二级：LLM 提炼（有 API Key 时使用）
# ==============================================================

PRD_SUMMARIZE_SYSTEM_PROMPT = """你是一个智能合约 PRD 分析助手。
你的任务是从产品需求文档中提取与智能合约相关的关键信息，输出为结构化摘要。

请提取以下信息（如存在）：
1. **合约类型** — ERC20 / ERC721 / ERC1155 / 多签钱包 / 线性解锁 / 质押挖矿 / 自定义
2. **合约名称与符号**
3. **功能需求** — 如增发(mint)、销毁(burn)、暂停(pausable)、手续费(fee)、白名单(whitelist)等
4. **参数** — 总量、解锁时长、质押数量等数字参数
5. **自定义逻辑** — 任何特殊业务规则或需求

输出格式：
```
[PRD 摘要]
合约类型: ...
名称: ...
功能: ...
参数: ...
自定义逻辑: ...
```"""


async def llm_summarize_prd(text: str) -> str:
    """通过 LLM 提炼 PRD 核心需求（Tier 2）"""
    from core.llm_client import chat_completion

    # 截断输入，避免 token 超限（LLM 调用本身也有截断）
    if len(text) > 15000:
        text = text[:7500] + "\n\n...(中间省略)...\n\n" + text[-7500:]

    messages = [
        {"role": "system", "content": PRD_SUMMARIZE_SYSTEM_PROMPT},
        {"role": "user", "content": f"请从以下 PRD 文档中提取智能合约相关需求：\n\n{text}"},
    ]

    try:
        summary = await chat_completion(messages, temperature=0.1, max_tokens=1500)
        return summary.strip()
    except Exception as e:
        # LLM 失败时降级到关键词提取
        print(f"[PRDParser] LLM summary failed: {e}, falling back to keyword extraction")
        return keyword_summarize_prd(text)


# ==============================================================
# 统一入口
# ==============================================================

SMALL_PRD_THRESHOLD = 4000  # 字符


async def smart_summarize_prd(full_text: str, has_api_key: bool = False) -> tuple[str, str]:
    """三级 Pipeline 入口

    Returns:
        (summarized_text, summary_mode)
        summary_mode: "full" / "llm" / "keyword"
    """
    length = len(full_text)

    # Tier 1: 短文档，直接全文保留
    if length < SMALL_PRD_THRESHOLD:
        return full_text, "full"

    # Tier 2: 长文档 + 有 API Key → LLM 提炼
    if has_api_key:
        summary = await llm_summarize_prd(full_text)
        return summary, "llm"

    # Tier 3: 长文档 + 无 API Key → 关键词提取
    summary = keyword_summarize_prd(full_text)
    return summary, "keyword"
