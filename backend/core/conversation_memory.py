"""对话记忆 — 轻量级进程内会话存储"""
import time
import uuid
from typing import Optional

# ==============================================================
# 数据结构
# ==============================================================

class SessionStore:
    """进程内会话存储"""

    def __init__(self):
        self._sessions: dict[str, dict] = {}

    def create(self) -> str:
        """创建新会话，返回 session_id"""
        sid = uuid.uuid4().hex[:12]
        self._sessions[sid] = {
            "created_at": time.time(),
            "updated_at": time.time(),
            "history": [],       # 对话轮次 [{prompt, code, mode, score, deploy_addr, gas}]
            "last_code": "",     # 上一轮生成的代码
            "last_intent": None, # 上一轮的结构化意图
            "prd_context": "",   # PRD 上下文
        }
        return sid

    def get(self, session_id: str) -> Optional[dict]:
        return self._sessions.get(session_id)

    def get_or_create(self, session_id: str) -> dict:
        if session_id not in self._sessions:
            self._sessions[session_id] = {
                "created_at": time.time(),
                "updated_at": time.time(),
                "history": [],
                "last_code": "",
                "last_intent": None,
                "prd_context": "",
            }
        return self._sessions[session_id]

    def update(self, session_id: str, **kwargs):
        sess = self._sessions.get(session_id)
        if sess:
            sess.update(kwargs)
            sess["updated_at"] = time.time()

    def add_history(self, session_id: str, entry: dict):
        sess = self._sessions.get(session_id)
        if sess:
            sess["history"].append(entry)
            sess["updated_at"] = time.time()

    def clear(self, session_id: str):
        if session_id in self._sessions:
            del self._sessions[session_id]

    def has_code(self, session_id: str) -> bool:
        sess = self._sessions.get(session_id)
        return bool(sess and sess.get("last_code"))


sessions = SessionStore()


# ==============================================================
# 修改意图检测
# ==============================================================

# 明确表示"新建合约"的关键词 — 即使包含修改类关键词也应视为新建
_FORCE_NEW_KEYWORDS = [
    # 中文
    "创建", "生成", "写一个", "写个", "写一份",
    "帮我写", "帮我创建", "帮我生成", "帮我开发",
    "开发一个", "请创建", "请生成", "请写",
    "新建", "重新", "新合约", "新代币",
    "从头", "从零", "另一个",
    # 英文
    "create ", "generate ", "write a ", "new contract",
    "new token", "another ", "start fresh",
]

_MODIFICATION_KEYWORDS = [
    # 中文
    "加上", "添加", "增加", "新增", "再加", "还要",
    "修改", "更改", "改成", "改为", "变更",
    "移除", "删除", "去掉", "去掉",
    "补充", "追加", "加入",
    # 英文
    "add ", "change ", "modify ", "update ",
    "remove ", "delete ",
    "also", "more ", "extra",
]


def is_modification_request(prompt: str) -> bool:
    """判断用户输入是否是修改已有合约的请求

    优先级：
    1. 如果包含"新建"类关键词 → 不是修改（返回 False）
    2. 如果包含"修改"类关键词 → 是修改（返回 True）
    3. 其余返回 False
    """
    p = prompt.lower()
    # 先检查是否明确要求新建（优先级最高）
    if any(kw in p for kw in _FORCE_NEW_KEYWORDS):
        return False
    # 再检查是否包含修改意图
    if any(kw in p for kw in _MODIFICATION_KEYWORDS):
        return True
    return False


# ==============================================================
# 非合约输入检测
# ==============================================================

_CONTRACT_KEYWORDS = [
    # 合约类型
    "erc20", "erc721", "erc1155", "erc777", "erc4626",
    "代币", "token", "通证", "积分",
    "nft", "藏品", "数字藏品", "头像",
    "多签", "multisig", "多人签名", "共同管理",
    "vesting", "线性解锁", "锁仓", "分期释放", "归属", "时间锁", "悬崖释放",
    "staking", "质押", "挖矿", "权益质押", "流动性挖矿", "收益",
    # 合约概念
    "合约", "contract", "solidity",
    "mint", "burn", "铸造", "销毁", "增发",
    "transfer", "balance", "withdraw", "存款", "提现",
    "授权", "approve", "allowance",
    "swap", "兑换", "交易对", "流动性",
    "拍卖", "盲盒", "白名单", "空投",
    "借贷", "lending", "borrow", "保险",
    "dao", "vote", "投票", "治理",
    "签名", "verify", "验签",
]


def is_contract_related(prompt: str) -> bool:
    """判断用户输入是否与智能合约相关"""
    p = prompt.lower()
    return any(kw in p for kw in _CONTRACT_KEYWORDS)


_CONTRACT_GUIDANCE = """请输入智能合约相关的需求，例如：

📦 **代币类**
- "帮我发行一个 MyToken 代币，总量 100 万，支持增发和销毁"
- "创建一个 ERC20 代币，带 2% 交易手续费"

🖼️ **NFT 类**
- "发行一个 NFT 藏品合集，铸造需白名单"
- "做一个 ERC721 盲盒合约"

🔐 **工具类**
- "多签钱包，5 个管理员，至少 3 人签名才能交易"
- "线性解锁合约，锁仓 180 天，悬崖期 30 天"

🏦 **DeFi 类**
- "质押挖矿合约，质押 USDT 挖 MYT"
- "代币兑换合约，支持 ETH/代币互换"

💡 **自定义**
- "帮我写一个拍卖合约，支持竞拍和出价退款"
- "创建代币空投合约，支持批量转账"
"""

def build_iteration_prompt(last_code: str, user_prompt: str) -> str:
    """构建迭代修改的完整提示词"""
    return (
        f"以下是当前合约的完整代码：\n\n"
        f"```solidity\n{last_code}\n```\n\n"
        f"请在此基础上进行修改，需求如下：\n{user_prompt}\n\n"
        f"输出完整的 Solidity 代码，不要只输出 diff。"
    )
