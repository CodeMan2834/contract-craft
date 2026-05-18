"""意图解析器 — 感知层：NL → 结构化合约意图"""
import json
from core.llm_client import chat_completion
from schemas import IntentResult

SYSTEM_PROMPT = """你是一个智能合约意图解析器。
输入是一段自然语言需求描述。
输出必须是纯 JSON，不要任何其他内容。

输出格式：
{
  "contract_type": "erc20" | "erc721" | "multisig" | "erc1155" | "vesting" | "staking" | "custom",
  "params": { ... },
  "custom_logic": "",
  "confidence": 0.0~1.0
}

已知类型特征：
- erc20：代币、Token、通证、积分、总量、增发、销毁、暂停、手续费
- erc721：NFT、数字藏品、头像、藏品、元数据、白名单
- multisig：多签、多人签名、共同管理、多签钱包、确认数
- erc1155：多代币、半同质化、批量转移、游戏道具、多重资产
- vesting：线性解锁、时间锁、锁仓、分期释放、归属、悬崖释放
- staking：质押挖矿、质押收益、权益质押、流动性挖矿、Staking

参数提取（按合约类型）：
- erc20: name(代币名), symbol(符号), total_supply(总量), features=["mintable","burnable","pausable","fee"]
- erc721: name(合约名), symbol(符号), features=["mintable","whitelist","revealable"]
- multisig: owners(管理员数), required(所需确认数)
- erc1155: name(合约名), uri(元数据URI), features=["supply","burnable"]
- vesting: name(合约名), beneficiary(受益人地址), duration(解锁时长秒), cliff(悬崖期秒)
- staking: name(合约名), reward_rate(每秒奖励数), min_stake(最低质押量)
"""


async def parse_intent(prompt: str) -> IntentResult:
    """感知层：用户自然语言 → 结构化意图"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]

    try:
        raw = await chat_completion(messages, temperature=0.15, max_tokens=1000)
        raw = raw.strip()
        # 清理可能的 markdown 围栏
        if raw.startswith("```"):
            import re
            m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
            if m:
                raw = m.group(1).strip()
        data = json.loads(raw)

        return IntentResult(
            contract_type=str(data.get("contract_type", "custom")),
            confidence=float(data.get("confidence", 0.0)),
            params=data.get("params", {}),
            custom_logic=str(data.get("custom_logic", "")),
        )
    except Exception as e:
        # 解析失败时降级为 custom
        print(f"[IntentParser] parse failed: {e}, falling back to custom")
        return IntentResult(
            contract_type="custom",
            confidence=0.0,
            params={},
            custom_logic=prompt,
        )
