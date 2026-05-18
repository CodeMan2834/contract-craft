"""LLM API 客户端 — 支持 OpenAI 兼容接口 + Mock 模式"""
import os
import json
import httpx

# ==============================================================
# LLM 提供商预设
# ==============================================================
LLM_PROVIDERS = {
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "api_key": "",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_key": "",
    },
    "siliconflow": {
        "label": "SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Pro/deepseek-ai/DeepSeek-V3",
        "api_key": "",
    },
}

# ==============================================================
# 运行时可修改的配置（通过 /api/llm/config 更新）
# ==============================================================
_config = {
    "provider": "deepseek",
    "base_url": os.getenv("LLM_BASE_URL", LLM_PROVIDERS["deepseek"]["base_url"]),
    "model": os.getenv("LLM_MODEL", LLM_PROVIDERS["deepseek"]["model"]),
    "api_key": os.getenv("LLM_API_KEY", ""),
}


def get_llm_config() -> dict:
    """获取当前 LLM 配置（不暴露完整 api_key）"""
    key = _config["api_key"]
    masked = key[:4] + "****" + key[-4:] if len(key) > 8 else ("已设置" if key else "")
    return {
        "provider": _config["provider"],
        "base_url": _config["base_url"],
        "model": _config["model"],
        "api_key_masked": masked,
        "ready": bool(_config["api_key"]),
    }


def update_llm_config(provider: str, api_key: str, base_url: str | None = None, model: str | None = None) -> dict:
    """更新 LLM 配置，返回新配置"""
    if provider in LLM_PROVIDERS:
        p = LLM_PROVIDERS[provider]
        _config["provider"] = provider
        _config["api_key"] = api_key if api_key is not None else _config["api_key"]
        _config["base_url"] = base_url or p["base_url"]
        _config["model"] = model or p["model"]
    else:
        # 自定义 provider
        _config["provider"] = "custom"
        _config["api_key"] = api_key if api_key is not None else _config["api_key"]
        if base_url:
            _config["base_url"] = base_url
        if model:
            _config["model"] = model
    return get_llm_config()


def _use_mock() -> bool:
    return not bool(_config["api_key"])

# ==============================================================
# 真实 LLM 调用
# ==============================================================

async def chat_completion(
    messages: list[dict],
    temperature: float = 0.3,
    max_tokens: int = 4096,
) -> str:
    """调用 LLM API 获取回复"""
    if _use_mock():
        return await mock_chat_completion(messages, temperature=temperature, max_tokens=max_tokens)

    api_key = _config["api_key"]
    base_url = _config["base_url"]
    model = _config["model"]

    async with httpx.AsyncClient(timeout=60) as client:
        try:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            # API 失败时降级到 mock
            print(f"[LLM] API call failed: {e}, falling back to mock")
            return await mock_chat_completion(messages, temperature=temperature, max_tokens=max_tokens)


# ==============================================================
# Mock 模式（API Key 不可用时使用）
# ==============================================================

async def mock_chat_completion(
    messages: list[dict],
    temperature: float = 0.3,
    max_tokens: int = 4096,
) -> str:
    """Mock LLM 回复 — 根据用户输入关键词返回固定结构化数据"""
    last_msg = messages[-1]["content"] if messages else ""
    system_role = messages[0]["content"] if messages else ""

    # 判断当前是意图解析还是代码生成
    if "意图解析器" in system_role or "parse_intent" in system_role.lower():
        return mock_intent_response(last_msg)
    elif "Solidity" in system_role or "合约代码生成" in system_role:
        return mock_code_response(last_msg)
    elif "PRD 分析助手" in system_role or "PRD 文档" in system_role:
        return mock_prd_summary(last_msg)
    else:
        return mock_intent_response(last_msg)


def mock_intent_response(prompt: str) -> str:
    """Mock 意图解析结果"""
    p = prompt.lower()
    # 注意：检查顺序 = 优先级，更具体的类型排在前面
    if any(k in p for k in ["erc1155", "1155", "多代币", "半同质化", "多重资产", "multi-token"]):
        name = extract_name(prompt) or "MultiToken"
        features = []
        if any(k in p for k in ["supply", "追踪", "总量"]):
            features.append("supply")
        if any(k in p for k in ["burn", "销毁"]):
            features.append("burnable")
        return json.dumps({
            "contract_type": "erc1155",
            "params": {"name": name, "uri": "https://example.com/token/{id}.json", "features": features},
            "custom_logic": "",
            "confidence": 0.90,
        })
    elif any(k in p for k in ["erc20", "代币", "token", "通证", "积分"]):
        name = extract_name(prompt) or "MyToken"
        symbol = (name[:6].upper() if name else "MTK")
        features = []
        if any(k in p for k in ["增发", "mint", "铸造"]):
            features.append("mintable")
        if any(k in p for k in ["销毁", "burn", "销毁"]):
            features.append("burnable")
        if any(k in p for k in ["暂停", "pausable", "紧急"]):
            features.append("pausable")
        if any(k in p for k in ["手续费", "fee", "税收"]):
            features.append("fee")
        return json.dumps({
            "contract_type": "erc20",
            "params": {"name": name, "symbol": symbol, "total_supply": 1000000, "features": features},
            "custom_logic": "",
            "confidence": 0.95,
        })
    elif any(k in p for k in ["nft", "erc721", "藏品", "721", "数字藏品"]):
        name = extract_name(prompt) or "MyNFT"
        features = []
        if any(k in p for k in ["白名单", "whitelist", "allowlist"]):
            features.append("whitelist")
        if any(k in p for k in ["mint", "铸造"]):
            features.append("mintable")
        if any(k in p for k in ["揭晓", "reveal", "盲盒"]):
            features.append("revealable")
        return json.dumps({
            "contract_type": "erc721",
            "params": {"name": name, "symbol": name[:6].upper() if name else "NFT", "features": features},
            "custom_logic": "",
            "confidence": 0.90,
        })
    elif any(k in p for k in ["多签", "multisig", "多人", "共同管理"]):
        # 从用户输入中提取管理员数和签名数
        owners = 3
        required = 2
        import re
        # 中文: "5 个管理员", 英文: "5 owners"
        m_owners = re.search(r"(\d+)\s*个?管理员", prompt) or re.search(r"(\d+)\s*owners?\b", p)
        if m_owners:
            owners = int(m_owners.group(1))
        # 中文: "至少3个", "3个人签名", "3个人确认"
        # 英文: "3 confirmations", "3 signatures", "3 required"
        m_req = (
            re.search(r"至少\s*(\d+)\s*个", prompt)
            or re.search(r"(\d+)\s*个人?签名", prompt)
            or re.search(r"(\d+)\s*个人?确认", prompt)
            or re.search(r"(\d+)\s*confirmations?\b", p)
            or re.search(r"(\d+)\s*required\b", p)
            or re.search(r"(\d+)\s*signatures?\b", p)
        )
        if m_req:
            required = int(m_req.group(1))
        # required 不能超过 owners，也不能小于 1
        required = max(1, min(required, owners))
        return json.dumps({
            "contract_type": "multisig",
            "params": {"owners": owners, "required": required},
            "custom_logic": "",
            "confidence": 0.85,
        })
    elif any(k in p for k in ["vesting", "线性解锁", "锁仓", "分期释放", "归属", "时间锁", "悬崖"]):
        name = extract_name(prompt) or "VestingWallet"
        duration = 31536000  # 默认 365 天
        cliff = 0
        import re
        m_dur = re.search(r"(\d+)\s*天", prompt)
        if m_dur:
            duration = int(m_dur.group(1)) * 86400  # 天→秒
        m_cliff = re.search(r"悬崖\s*(\d+)\s*天", prompt) or re.search(r"锁定\s*(\d+)\s*天", prompt)
        if m_cliff:
            cliff = int(m_cliff.group(1)) * 86400
        return json.dumps({
            "contract_type": "vesting",
            "params": {"name": name, "beneficiary": "address(this)", "duration": duration, "cliff": cliff},
            "custom_logic": "",
            "confidence": 0.85,
        })
    elif any(k in p for k in ["staking", "质押", "挖矿", "权益质押", "流动性挖矿", "收益"]):
        name = extract_name(prompt) or "StakingRewards"
        return json.dumps({
            "contract_type": "staking",
            "params": {"name": name, "reward_rate": 1000000000000000000, "min_stake": 0},
            "custom_logic": "",
            "confidence": 0.85,
        })
    else:
        return json.dumps({
            "contract_type": "custom",
            "params": {},
            "custom_logic": prompt,
            "confidence": 0.3,
        })


def mock_code_response(prompt: str) -> str:
    """Mock 代码生成 — 返回简单合约代码"""
    p = prompt.lower()
    if "erc20" in p or "代币" in p or "token" in p:
        return _MOCK_ERC20_CODE
    elif "nft" in p or "erc721" in p or "藏品" in p or "721" in p:
        return _MOCK_ERC721_CODE
    elif "多签" in p or "multisig" in p:
        return _MOCK_MULTISIG_CODE
    elif "erc1155" in p or "1155" in p or "多代币" in p:
        return _MOCK_ERC1155_CODE
    elif "vesting" in p or "线性解锁" in p or "锁仓" in p or "归属" in p:
        return _MOCK_VESTING_CODE
    elif "staking" in p or "质押" in p or "挖矿" in p or "权益" in p:
        return _MOCK_STAKING_CODE
    else:
        return _MOCK_CUSTOM_CODE


def mock_prd_summary(prompt: str) -> str:
    """Mock PRD 摘要 — 返回结构化的合约需求摘要"""
    p = prompt.lower()
    parts = ["[PRD 摘要]"]

    # 合约类型
    if any(k in p for k in ["erc20", "代币", "token", "通证", "积分"]):
        parts.append("合约类型: ERC20")
        name = extract_name(prompt) or "MyToken"
        parts.append(f"名称: {name} / {name[:6].upper()}")
        features = []
        if any(k in p for k in ["增发", "mint", "铸造"]):
            features.append("增发(mint)")
        if any(k in p for k in ["销毁", "burn"]):
            features.append("销毁(burn)")
        if any(k in p for k in ["暂停", "pausable", "熔断"]):
            features.append("暂停(pausable)")
        if any(k in p for k in ["手续费", "fee", "费率"]):
            features.append("手续费(fee)")
        if features:
            parts.append(f"功能: {', '.join(features)}")
        parts.append("参数: 总量 1000000")
    elif any(k in p for k in ["nft", "erc721", "藏品", "721"]):
        parts.append("合约类型: ERC721")
        name = extract_name(prompt) or "MyNFT"
        parts.append(f"名称: {name}")
        features = []
        if any(k in p for k in ["白名单", "whitelist"]):
            features.append("白名单(whitelist)")
        if features:
            parts.append(f"功能: {', '.join(features)}")
    elif any(k in p for k in ["多签", "multisig"]):
        parts.append("合约类型: 多签钱包")
        parts.append("参数: 管理员数 3, 确认数 2")
    elif any(k in p for k in ["erc1155", "1155", "多代币"]):
        parts.append("合约类型: ERC1155")
        name = extract_name(prompt) or "MultiToken"
        parts.append(f"名称: {name}")
    elif any(k in p for k in ["vesting", "线性解锁", "锁仓", "归属"]):
        parts.append("合约类型: 线性解锁钱包")
        parts.append("参数: 解锁期 365 天")
    elif any(k in p for k in ["staking", "质押", "挖矿"]):
        parts.append("合约类型: 质押挖矿")
    else:
        parts.append("合约类型: 自定义")
        parts.append(f"自定义逻辑: {prompt[:200]}")

    parts.append("")
    return "\n".join(parts)


def extract_name(prompt: str) -> str | None:
    """从 prompt 中提取合约名称"""
    import re
    # 匹配 "名字叫 XXX" 或 "name: XXX" 或 "名为 XXX"
    patterns = [
        r"名字[叫为是]?\s*['\"]?(\w+)['\"]?",
        r"名称[为是]?\s*['\"]?(\w+)['\"]?",
        r"name[:\s]*['\"]?(\w+)['\"]?",
        r"symbol[:\s]*['\"]?(\w+)['\"]?",
    ]
    for pat in patterns:
        m = re.search(pat, prompt)
        if m:
            return m.group(1)
    return None


# ==============================================================
# Mock Solidity 代码样本
# ==============================================================

_MOCK_ERC20_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";

contract MyToken is ERC20, Ownable, ERC20Burnable {
    constructor() ERC20("MyToken", "MTK") {
        _mint(msg.sender, 1000000 * 10 ** decimals());
    }

    function mint(address to, uint256 amount) external onlyOwner {
        _mint(to, amount);
    }

    function decimals() public view virtual override returns (uint8) {
        return 18;
    }
}"""

_MOCK_ERC721_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

contract MyNFT is ERC721, Ownable {
    uint256 private _tokenIdCounter;
    string private _baseTokenURI;

    constructor() ERC721("MyNFT", "NFT") {}

    function _baseURI() internal view virtual override returns (string memory) {
        return _baseTokenURI;
    }

    function setBaseURI(string calldata uri) external onlyOwner {
        _baseTokenURI = uri;
    }

    function mint(address to) external onlyOwner {
        uint256 tokenId = _tokenIdCounter++;
        _safeMint(to, tokenId);
    }
}"""

_MOCK_MULTISIG_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract MultiSigWallet {
    address[] public owners;
    mapping(address => bool) public isOwner;
    uint256 public required;

    struct Transaction {
        address to;
        uint256 value;
        bytes data;
        bool executed;
    }
    Transaction[] public transactions;
    mapping(uint256 => mapping(address => bool)) public confirmations;

    event Deposited(address sender, uint256 amount);
    event Submitted(uint256 indexed txId);
    event Confirmed(uint256 indexed txId, address indexed owner);
    event Executed(uint256 indexed txId);

    modifier onlyOwner() {
        require(isOwner[msg.sender], "not owner");
        _;
    }

    constructor(address[] memory _owners, uint256 _required) {
        require(_owners.length > 0, "owners required");
        require(_required > 0 && _required <= _owners.length, "invalid required");
        for (uint256 i; i < _owners.length; i++) {
            require(_owners[i] != address(0), "invalid owner");
            require(!isOwner[_owners[i]], "duplicate owner");
            isOwner[_owners[i]] = true;
            owners.push(_owners[i]);
        }
        required = _required;
    }

    receive() external payable { emit Deposited(msg.sender, msg.value); }

    function submit(address _to, uint256 _value, bytes calldata _data) external onlyOwner {
        transactions.push(Transaction({to: _to, value: _value, data: _data, executed: false}));
        emit Submitted(transactions.length - 1);
    }

    function confirm(uint256 _txId) external onlyOwner {
        require(_txId < transactions.length, "tx not exist");
        require(!transactions[_txId].executed, "tx executed");
        require(!confirmations[_txId][msg.sender], "already confirmed");
        confirmations[_txId][msg.sender] = true;
        emit Confirmed(_txId, msg.sender);
        if (getConfirmationsCount(_txId) >= required) {
            execute(_txId);
        }
    }

    function execute(uint256 _txId) internal {
        Transaction storage t = transactions[_txId];
        t.executed = true;
        (bool success,) = t.to.call{value: t.value}(t.data);
        require(success, "tx failed");
        emit Executed(_txId);
    }

    function getConfirmationsCount(uint256 _txId) public view returns (uint256) {
        uint256 count;
        for (uint256 i; i < owners.length; i++) {
            if (confirmations[_txId][owners[i]]) count++;
        }
        return count;
    }
}"""

_MOCK_CUSTOM_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract CustomContract {
    string public name;
    address public owner;

    event ActionPerformed(address indexed performer, string action);

    constructor() {
        owner = msg.sender;
        name = "CustomContract";
    }

    function setName(string calldata _name) external {
        require(msg.sender == owner, "only owner");
        name = _name;
        emit ActionPerformed(msg.sender, "setName");
    }
}"""

_MOCK_ERC1155_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

contract MultiToken is ERC1155, Ownable {
    constructor() ERC1155("https://example.com/token/{id}.json") Ownable() {}

    function mint(address to, uint256 tokenId, uint256 amount, bytes memory data)
        external onlyOwner
    {
        _mint(to, tokenId, amount, data);
    }

    function mintBatch(address to, uint256[] memory tokenIds, uint256[] memory amounts, bytes memory data)
        external onlyOwner
    {
        _mintBatch(to, tokenIds, amounts, data);
    }

    function setURI(string memory newuri) external onlyOwner {
        _setURI(newuri);
    }
}"""

_MOCK_VESTING_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

contract VestingWallet is ReentrancyGuard {
    IERC20 public immutable token;
    address public immutable beneficiary;
    uint64 public immutable start;
    uint64 public immutable duration;
    uint64 public immutable cliff;
    uint64 private _released;

    event TokensReleased(address indexed beneficiary, uint256 amount);

    constructor(address _token, address _beneficiary, uint64 _start, uint64 _duration, uint64 _cliff) {
        token = IERC20(_token);
        beneficiary = _beneficiary;
        start = _start;
        duration = _duration;
        cliff = _cliff;
    }

    function released() public view returns (uint256) { return _released; }

    function vestedAmount(uint64 timestamp) public view returns (uint256) {
        return _vestingSchedule(uint256(timestamp));
    }

    function releasable() public view returns (uint256) {
        return vestedAmount(uint64(block.timestamp)) - _released;
    }

    function release() external nonReentrant {
        uint256 amount = releasable();
        require(amount > 0, "nothing to release");
        require(block.timestamp >= start + cliff, "cliff not reached");
        _released += uint64(amount);
        emit TokensReleased(beneficiary, amount);
        require(token.transfer(beneficiary, amount), "transfer failed");
    }

    function _vestingSchedule(uint256 totalAllocation) internal view returns (uint256) {
        if (block.timestamp < start + cliff) return 0;
        if (block.timestamp >= start + duration) return totalAllocation;
        return (totalAllocation * (block.timestamp - start)) / duration;
    }
}"""

_MOCK_STAKING_CODE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

contract StakingRewards is Ownable, ReentrancyGuard {
    using SafeERC20 for IERC20;

    IERC20 public immutable stakingToken;
    IERC20 public immutable rewardToken;
    uint256 public rewardRate;
    uint256 public lastUpdateTime;
    uint256 public rewardPerTokenStored;
    uint256 private _totalSupply;

    mapping(address => uint256) private _balances;
    mapping(address => uint256) private _userRewardPerTokenPaid;
    mapping(address => uint256) private _rewards;

    event Staked(address indexed user, uint256 amount);
    event Withdrawn(address indexed user, uint256 amount);
    event RewardPaid(address indexed user, uint256 amount);

    constructor(address _stakingToken, address _rewardToken, uint256 _rewardRate)
        Ownable()
    {
        stakingToken = IERC20(_stakingToken);
        rewardToken = IERC20(_rewardToken);
        rewardRate = _rewardRate;
        lastUpdateTime = block.timestamp;
    }

    modifier updateReward(address account) {
        rewardPerTokenStored = rewardPerToken();
        lastUpdateTime = block.timestamp;
        if (account != address(0)) {
            _rewards[account] = earned(account);
            _userRewardPerTokenPaid[account] = rewardPerTokenStored;
        }
        _;
    }

    function rewardPerToken() public view returns (uint256) {
        if (_totalSupply == 0) return rewardPerTokenStored;
        return rewardPerTokenStored + ((block.timestamp - lastUpdateTime) * rewardRate * 1e18) / _totalSupply;
    }

    function earned(address account) public view returns (uint256) {
        return (_balances[account] * (rewardPerToken() - _userRewardPerTokenPaid[account])) / 1e18 + _rewards[account];
    }

    function stake(uint256 amount) external nonReentrant updateReward(msg.sender) {
        require(amount > 0, "amount too low");
        _totalSupply += amount;
        _balances[msg.sender] += amount;
        stakingToken.safeTransferFrom(msg.sender, address(this), amount);
        emit Staked(msg.sender, amount);
    }

    function withdraw(uint256 amount) public nonReentrant updateReward(msg.sender) {
        require(_balances[msg.sender] >= amount, "insufficient balance");
        _totalSupply -= amount;
        _balances[msg.sender] -= amount;
        stakingToken.safeTransfer(msg.sender, amount);
        emit Withdrawn(msg.sender, amount);
    }

    function getReward() public nonReentrant updateReward(msg.sender) {
        uint256 reward = _rewards[msg.sender];
        if (reward > 0) {
            _rewards[msg.sender] = 0;
            rewardToken.safeTransfer(msg.sender, reward);
            emit RewardPaid(msg.sender, reward);
        }
    }

    function exit() external { withdraw(_balances[msg.sender]); getReward(); }
}"""
