"""Solidity 模板编译器 — 6 个标准合约模板"""
import re


def sanitize_name(name: str, default: str = "MyToken") -> str:
    """清理合约名，确保合法"""
    if not name or not isinstance(name, str):
        return default
    name = name.strip()
    name = re.sub(r'[^a-zA-Z0-9_]', '', name)
    if not name or name[0].isdigit():
        return default
    return name


# ==============================================================
# ERC20 模板
# ==============================================================

def compile_erc20(params: dict) -> str:
    name = sanitize_name(params.get("name", "MyToken"), "MyToken")
    symbol = sanitize_name(params.get("symbol", name[:6].upper()), name[:6].upper())
    supply = int(params.get("total_supply", 1000000))
    features = [f.lower() for f in params.get("features", [])]

    imports = ["@openzeppelin/contracts/token/ERC20/ERC20.sol"]
    inherits = ["ERC20"]
    body_parts = []
    constructor_parts = []

    if "mintable" in features:
        imports.append("@openzeppelin/contracts/access/Ownable.sol")
        inherits.append("Ownable")
        body_parts.append(f"""    function mint(address to, uint256 amount) external onlyOwner {{
        _mint(to, amount);
    }}""")

    if "burnable" in features:
        imports.append("@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol")
        inherits = [i if i != "ERC20" else "ERC20Burnable" for i in inherits]

    if "pausable" in features:
        imports.append("@openzeppelin/contracts/security/Pausable.sol")
        inherits.append("Pausable")
        body_parts.append(f"""    function pause() external onlyOwner {{
        _pause();
    }}

    function unpause() external onlyOwner {{
        _unpause();
    }}

    function _beforeTokenTransfer(address from, address to, uint256 amount)
        internal virtual override
    {{
        super._beforeTokenTransfer(from, to, amount);
        require(!paused(), "token transfer paused");
    }}""")

    if "fee" in features:
        imports.append("@openzeppelin/contracts/access/Ownable.sol")
        if "Ownable" not in inherits:
            inherits.append("Ownable")
        body_parts.append(f"""    uint256 public feeRate = 30; // 0.3% = 30 basis points
    address public feeCollector;

    function setFeeCollector(address _collector) external onlyOwner {{
        feeCollector = _collector;
    }}

    function _transfer(address from, address to, uint256 amount)
        internal virtual override
    {{
        if (feeCollector != address(0) && feeRate > 0) {{
            uint256 fee = (amount * feeRate) / 10000;
            super._transfer(from, feeCollector, fee);
            amount -= fee;
        }}
        super._transfer(from, to, amount);
    }}""")

    # 构建输出
    imports_str = "\n".join(f'import "{imp}";' for imp in sorted(set(imports)))
    inherits_str = ", ".join(inherits)
    body_str = "\n\n".join(body_parts) if body_parts else ""

    inherit_initializers = [f"ERC20(\"{name}\", \"{symbol}\")"]
    inherits_str_final = ", ".join(inherits)
    init_str = ", ".join(inherit_initializers)

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

{imports_str}

contract {name} is {inherits_str_final} {{
    constructor() {init_str} {{
        _mint(msg.sender, {supply} * 10 ** decimals());
    }}

{body_str}
}}"""


# ==============================================================
# ERC721 模板
# ==============================================================

def compile_erc721(params: dict) -> str:
    name = sanitize_name(params.get("name", "MyNFT"), "MyNFT")
    symbol = sanitize_name(params.get("symbol", name[:6].upper()), name[:6].upper())
    features = [f.lower() for f in params.get("features", [])]

    imports = ["@openzeppelin/contracts/token/ERC721/ERC721.sol"]
    inherits = ["ERC721"]
    body_parts = []
    extra_vars = []

    constructor_parts = []

    if "mintable" in features or True:  # ERC721 默认有 mint
        imports.append("@openzeppelin/contracts/access/Ownable.sol")
        inherits.append("Ownable")
        extra_vars.append("    uint256 private _tokenIdCounter;")
        body_parts.append(f"""    function safeMint(address to) external onlyOwner {{
        uint256 tokenId = _tokenIdCounter++;
        _safeMint(to, tokenId);
    }}""")

    if "whitelist" in features:
        imports.append("@openzeppelin/contracts/utils/cryptography/MerkleProof.sol")
        extra_vars.append("    bytes32 public merkleRoot;")
        body_parts.append(f"""    function setMerkleRoot(bytes32 _root) external onlyOwner {{
        merkleRoot = _root;
    }}

    function whitelistMint(bytes32[] calldata proof) external {{
        require(
            MerkleProof.verify(proof, merkleRoot, keccak256(abi.encodePacked(msg.sender))),
            "not in whitelist"
        );
        uint256 tokenId = _tokenIdCounter++;
        _safeMint(msg.sender, tokenId);
    }}""")

    # 加 baseURI 管理
    extra_vars.append("    string private _baseTokenURI;")
    body_parts.append(f"""    function _baseURI() internal view virtual override returns (string memory) {{
        return _baseTokenURI;
    }}

    function setBaseURI(string calldata uri) external onlyOwner {{
        _baseTokenURI = uri;
    }}""")

    vars_str = "\n".join(extra_vars)
    imports_str = "\n".join(f'import "{imp}";' for imp in sorted(set(imports)))
    inherits_str = ", ".join(inherits)
    body_str = "\n\n".join(body_parts)

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

{imports_str}

contract {name} is {inherits_str} {{
{vars_str}

    constructor() ERC721(\"{name}\", \"{symbol}\") {{
        // constructor body
    }}

{body_str}
}}"""


# ==============================================================
# 多签钱包模板
# ==============================================================

def compile_multisig(params: dict) -> str:
    n_owners = int(params.get("owners", 3))
    required = int(params.get("required", 2))

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract MultiSigWallet {{
    address[] public owners;
    mapping(address => bool) public isOwner;
    uint256 public required;

    struct Transaction {{
        address to;
        uint256 value;
        bytes data;
        bool executed;
    }}
    Transaction[] public transactions;
    mapping(uint256 => mapping(address => bool)) public confirmations;

    event Deposited(address sender, uint256 amount);
    event Submitted(uint256 indexed txId);
    event Confirmed(uint256 indexed txId, address indexed owner);
    event Executed(uint256 indexed txId);

    modifier onlyOwner() {{
        require(isOwner[msg.sender], "not owner");
        _;
    }}

    constructor(address[] memory _owners, uint256 _required) {{
        require(_owners.length > 0, "owners required");
        require(_required > 0 && _required <= _owners.length, "invalid required");
        for (uint256 i; i < _owners.length; i++) {{
            require(_owners[i] != address(0), "invalid owner");
            require(!isOwner[_owners[i]], "duplicate owner");
            isOwner[_owners[i]] = true;
            owners.push(_owners[i]);
        }}
        required = _required;
    }}

    receive() external payable {{ emit Deposited(msg.sender, msg.value); }}

    function submit(address _to, uint256 _value, bytes calldata _data) external onlyOwner {{
        transactions.push(Transaction({{
            to: _to, value: _value, data: _data, executed: false
        }}));
        emit Submitted(transactions.length - 1);
    }}

    function confirm(uint256 _txId) external onlyOwner {{
        require(_txId < transactions.length, "tx not exist");
        require(!transactions[_txId].executed, "tx executed");
        require(!confirmations[_txId][msg.sender], "already confirmed");
        confirmations[_txId][msg.sender] = true;
        emit Confirmed(_txId, msg.sender);
        if (getConfirmationsCount(_txId) >= required) {{
            execute(_txId);
        }}
    }}

    function execute(uint256 _txId) internal {{
        Transaction storage t = transactions[_txId];
        t.executed = true;
        (bool success,) = t.to.call{{value: t.value}}(t.data);
        require(success, "tx failed");
        emit Executed(_txId);
    }}

    function getConfirmationsCount(uint256 _txId) public view returns (uint256) {{
        uint256 count;
        for (uint256 i; i < owners.length; i++) {{
            if (confirmations[_txId][owners[i]]) count++;
        }}
        return count;
    }}
}}"""


# ==============================================================
# ERC1155 多代币模板
# ==============================================================

def compile_erc1155(params: dict) -> str:
    name = sanitize_name(params.get("name", "MultiToken"), "MultiToken")
    uri = params.get("uri", "https://example.com/token/{id}.json")
    features = [f.lower() for f in params.get("features", [])]

    imports = [
        "@openzeppelin/contracts/token/ERC1155/ERC1155.sol",
        "@openzeppelin/contracts/access/Ownable.sol",
    ]
    inherits = ["ERC1155", "Ownable"]
    body_parts = []
    extra_vars = []

    # supply tracking — 可选的 ERC1155Supply
    if "supply" in features:
        imports.append("@openzeppelin/contracts/token/ERC1155/extensions/ERC1155Supply.sol")
        inherits.append("ERC1155Supply")
        extra_vars.append("""    // ERC1155 + ERC1155Supply dual inheritance requires explicit override
    function _beforeTokenTransfer(
        address operator,
        address from,
        address to,
        uint256[] memory ids,
        uint256[] memory amounts,
        bytes memory data
    ) internal virtual override(ERC1155, ERC1155Supply) {
        super._beforeTokenTransfer(operator, from, to, ids, amounts, data);
    }""")

    # mint
    body_parts.append(f"""    function mint(address to, uint256 tokenId, uint256 amount, bytes memory data)
        external onlyOwner
    {{
        _mint(to, tokenId, amount, data);
    }}

    function mintBatch(address to, uint256[] memory tokenIds, uint256[] memory amounts, bytes memory data)
        external onlyOwner
    {{
        _mintBatch(to, tokenIds, amounts, data);
    }}""")

    if "burnable" in features:
        body_parts.append(f"""    function burn(address from, uint256 tokenId, uint256 amount)
        external
    {{
        _burn(from, tokenId, amount);
    }}""")

    # URI management
    body_parts.append(f"""    function setURI(string memory newuri) external onlyOwner {{
        _setURI(newuri);
    }}""")

    imports_str = "\n".join(f'import "{imp}";' for imp in sorted(set(imports)))
    inherits_str = ", ".join(inherits)
    body_str = "\n\n".join(body_parts)
    vars_str = "\n".join(extra_vars)

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

{imports_str}

contract {name} is {inherits_str} {{
{vars_str}

    constructor() ERC1155(\"{uri}\") Ownable() {{
        // constructor body
    }}

{body_str}
}}"""


# ==============================================================
# VestingWallet 线性解锁模板
# ==============================================================

def compile_vesting(params: dict) -> str:
    name = sanitize_name(params.get("name", "VestingWallet"), "VestingWallet")
    beneficiary = params.get("beneficiary", "address(this)")
    start_time = params.get("start_time", "block.timestamp")
    duration = params.get("duration", "86400 * 365")  # 1 year
    cliff = params.get("cliff", "0")

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import \"@openzeppelin/contracts/token/ERC20/IERC20.sol\";
import \"@openzeppelin/contracts/security/ReentrancyGuard.sol\";

contract {name} is ReentrancyGuard {{
    IERC20 public immutable token;
    address public immutable beneficiary;
    uint64 public immutable start;
    uint64 public immutable duration;
    uint64 public immutable cliff;
    uint64 private _released;

    event TokensReleased(address indexed beneficiary, uint256 amount);

    error AlreadyReleased();
    error CliffNotReached();
    error NothingToRelease();

    constructor(
        address _token,
        address _beneficiary,
        uint64 _start,
        uint64 _duration,
        uint64 _cliff
    ) {{
        token = IERC20(_token);
        beneficiary = _beneficiary;
        start = _start;
        duration = _duration;
        cliff = _cliff;
    }}

    function released() public view returns (uint256) {{
        return _released;
    }}

    function vestedAmount(uint64 timestamp) public view returns (uint256) {{
        return _vestingSchedule(uint256(timestamp));
    }}

    function releasable() public view returns (uint256) {{
        return vestedAmount(uint64(block.timestamp)) - _released;
    }}

    function release() external nonReentrant {{
        uint256 amount = releasable();
        if (amount == 0) revert NothingToRelease();
        if (block.timestamp < start + cliff) revert CliffNotReached();
        _released += uint64(amount);
        emit TokensReleased(beneficiary, amount);
        require(token.transfer(beneficiary, amount), "transfer failed");
    }}

    function _vestingSchedule(uint256 totalAllocation) internal view returns (uint256) {{
        if (block.timestamp < start + cliff) return 0;
        if (block.timestamp >= start + duration) return totalAllocation;
        return (totalAllocation * (block.timestamp - start)) / duration;
    }}
}}"""


# ==============================================================
# StakingRewards 质押挖矿模板
# ==============================================================

def compile_staking(params: dict) -> str:
    name = sanitize_name(params.get("name", "StakingRewards"), "StakingRewards")
    reward_rate = params.get("reward_rate", "1e18")  # tokens per second
    min_stake = params.get("min_stake", "0")

    return f"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import \"@openzeppelin/contracts/token/ERC20/IERC20.sol\";
import \"@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol\";
import \"@openzeppelin/contracts/access/Ownable.sol\";
import \"@openzeppelin/contracts/security/ReentrancyGuard.sol\";

contract {name} is Ownable, ReentrancyGuard {{
    using SafeERC20 for IERC20;

    IERC20 public immutable stakingToken;
    IERC20 public immutable rewardToken;
    uint256 public rewardRate;
    uint256 public minStakeAmount;
    uint256 private _totalSupply;
    uint256 public rewardPerTokenStored;
    uint256 public lastUpdateTime;

    mapping(address => uint256) private _balances;
    mapping(address => uint256) private _userRewardPerTokenPaid;
    mapping(address => uint256) private _rewards;

    event Staked(address indexed user, uint256 amount);
    event Withdrawn(address indexed user, uint256 amount);
    event RewardPaid(address indexed user, uint256 amount);

    constructor(
        address _stakingToken,
        address _rewardToken,
        uint256 _rewardRate,
        uint256 _minStakeAmount
    ) Ownable() {{
        stakingToken = IERC20(_stakingToken);
        rewardToken = IERC20(_rewardToken);
        rewardRate = _rewardRate;
        minStakeAmount = _minStakeAmount;
        lastUpdateTime = block.timestamp;
    }}

    modifier updateReward(address account) {{
        rewardPerTokenStored = rewardPerToken();
        lastUpdateTime = block.timestamp;
        if (account != address(0)) {{
            _rewards[account] = earned(account);
            _userRewardPerTokenPaid[account] = rewardPerTokenStored;
        }}
        _;
    }}

    function rewardPerToken() public view returns (uint256) {{
        if (_totalSupply == 0) return rewardPerTokenStored;
        return rewardPerTokenStored +
            ((block.timestamp - lastUpdateTime) * rewardRate * 1e18) / _totalSupply;
    }}

    function earned(address account) public view returns (uint256) {{
        return (_balances[account] *
            (rewardPerToken() - _userRewardPerTokenPaid[account])) / 1e18
            + _rewards[account];
    }}

    function stake(uint256 amount) external nonReentrant updateReward(msg.sender) {{
        require(amount >= minStakeAmount, "below minimum stake");
        _totalSupply += amount;
        _balances[msg.sender] += amount;
        stakingToken.safeTransferFrom(msg.sender, address(this), amount);
        emit Staked(msg.sender, amount);
    }}

    function withdraw(uint256 amount) public nonReentrant updateReward(msg.sender) {{
        require(_balances[msg.sender] >= amount, "insufficient balance");
        _totalSupply -= amount;
        _balances[msg.sender] -= amount;
        stakingToken.safeTransfer(msg.sender, amount);
        emit Withdrawn(msg.sender, amount);
    }}

    function getReward() public nonReentrant updateReward(msg.sender) {{
        uint256 reward = _rewards[msg.sender];
        if (reward > 0) {{
            _rewards[msg.sender] = 0;
            rewardToken.safeTransfer(msg.sender, reward);
            emit RewardPaid(msg.sender, reward);
        }}
    }}

    function exit() external {{
        withdraw(_balances[msg.sender]);
        getReward();
    }}

    function setRewardRate(uint256 _rate) external onlyOwner {{
        rewardRate = _rate;
    }}

    function totalSupply() public view returns (uint256) {{
        return _totalSupply;
    }}

    function balanceOf(address account) public view returns (uint256) {{
        return _balances[account];
    }}

    receive() external payable {{}}
}}"""


# ==============================================================
# 统一入口
# ==============================================================

def compile_template(contract_type: str, params: dict) -> str:
    """根据合约类型调用对应模板编译器"""
    if contract_type == "erc20":
        return compile_erc20(params)
    elif contract_type == "erc721":
        return compile_erc721(params)
    elif contract_type == "multisig":
        return compile_multisig(params)
    elif contract_type == "erc1155":
        return compile_erc1155(params)
    elif contract_type == "vesting":
        return compile_vesting(params)
    elif contract_type == "staking":
        return compile_staking(params)
    else:
        raise ValueError(f"Unsupported template: {contract_type}")


TEMPLATE_NAMES = {
    "erc20": "ERC20 代币",
    "erc721": "ERC721 NFT",
    "multisig": "多签钱包",
    "erc1155": "ERC1155 多代币",
    "vesting": "线性解锁钱包",
    "staking": "质押挖矿",
}
