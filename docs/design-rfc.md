# ContractCraft 设计文档 (RFC)

> **版本**: 1.0.0
> **状态**: Draft
> **更新**: 2026-05-17
> **项目**: 库帕思黑客松 2026 — 数据集团赛题
> **仓库**: [contractcraft_hackathon](../)

---

## 目录

- [1. 团队与项目概览](#1-团队与项目概览)
- [2. 背景与问题陈述](#2-背景与问题陈述)
- [3. 设计目标与决策](#3-设计目标与决策)
- [4. 系统架构](#4-系统架构)
- [5. 核心模块设计](#5-核心模块设计)
  - [5.1 感知层 — 意图解析](#51-感知层--意图解析)
  - [5.2 感知层 — PRD 文档 Pipeline](#52-感知层--prd-文档-pipeline)
  - [5.3 决策层 — 双轨生成引擎](#53-决策层--双轨生成引擎)
  - [5.4 执行层 — 安全审计](#54-执行层--安全审计)
  - [5.5 修复层 — FixAgent 闭环](#55-修复层--fixagent-闭环)
  - [5.6 执行层 — 沙箱部署](#56-执行层--沙箱部署)
- [6. 设计模式应用](#6-设计模式应用)
- [7. API 设计](#7-api-设计)
- [8. 数据模型](#8-数据模型)
- [9. 对话记忆设计](#9-对话记忆设计)
- [10. 优雅降级机制](#10-优雅降级机制)
- [11. 安全考量](#11-安全考量)
- [12. 开发与运行指南](#12-开发与运行指南)
- [13. 未来路线图](#13-未来路线图)

---

## 1. 团队与项目概览

### 项目定位

ContractCraft（合约工坊）是一个 **AI Agent 驱动的智能合约开发平台**。它将自然语言需求转化为经过安全审计、可直接部署的 Solidity 智能合约，覆盖从需求理解到部署验证的全流程。

### 目标用户

- **Web3 创业者**: 快速验证合约想法，无需等待开发团队
- **全栈开发者**: 不熟悉 Solidity 但需要部署合约
- **安全审计人员**: 快速获取合约初稿作为审计起点
- **区块链学习者**: 通过自然语言探索合约实现

### 核心能力

| 能力 | 说明 |
|------|------|
| 自然语言 → 合约 | 一句话生成标准或自定义合约 |
| PRD 文档解析 | 支持 .md/.txt/.docx/.pdf 三级提炼 |
| 安全审计 | 20+ 静态规则 / Slither 双引擎 |
| 自动修复 | AI 或规则驱动的安全漏洞修复 |
| 沙箱部署 | Hardhat Network 一键部署 |
| 对话记忆 | 多轮迭代修改，上下文感知 |
| 零配置可用 | 无 API Key 完整运行 |

---

## 2. 背景与问题陈述

### 智能合约开发的三大壁垒

```yaml
语言门槛:
  问题: 需精通 Solidity + OpenZeppelin + Hardhat 工具链
  成本: 学习周期 2~4 周

审计门槛:
  问题: 依赖第三方审计公司（OpenZeppelin、Consensys 等）
  成本: 数千~数万美元 + 数天~数周

环境门槛:
  问题: 需配置节点、测试网 ETH、调试工具
  成本: 环境搭建 1~2 天
```

### 现有方案缺口

| 方案 | 优势 | 局限 |
|------|------|------|
| ChatGPT + 手工部署 | 灵活 | 无安全审计、无工具链集成、需手动部署 |
| Remix IDE | 在线编辑 + 编译 | 无 NL 生成、无自动审计 |
| OpenZeppelin Wizard | 可视化配置模板 | 仅 3 种模板、无自定义逻辑、无审计 |
| Slither 独立工具 | 工业级审计 | 仅审计、无生成、无修复 |
| Hardhat / Foundry | 专业开发框架 | 学习曲线陡峭、无 NL 接口 |

### 核心洞察

> **用户需要的不是一个更好的编辑器或编译器，而是一个能理解"我要什么"并交付"可用、安全、已部署"合约的智能体。**

---

## 3. 设计目标与决策

### 设计原则

| 原则 | 说明 |
|------|------|
| **Agentic Pipeline** | 模拟人类专家认知流程：理解 → 设计 → 审查 → 交付 |
| **安全内建** | 安全不是附加功能，是生成流水线的固有环节 |
| **双重保险** | 模板 + LLM 双轨策略保证质量与灵活性的平衡 |
| **零摩擦上手** | 无 API Key、无第三方依赖也能完整运行 |
| **闭环反馈** | 审计结果反哺生成器，形成可迭代的修复循环 |

### 关键架构决策

| 决策 | 选择 | 替代方案 | 理由 |
|------|------|---------|------|
| 前端架构 | 原生 HTML+CSS+JS | React/Vue | 零构建步骤、零依赖、直接嵌入 |
| LLM 协议 | OpenAI 兼容接口 | 自研模型 | 生态广泛、可切换提供商 |
| 审计引擎 | 双引擎（内置规则 + Slither） | 仅 Slither | 零依赖可用、Slither 可选增强 |
| 部署环境 | Hardhat Network | Foundry | Hardhat 生态更成熟、部署脚本兼容性更好 |
| 合约库 | OpenZeppelin v4.9.6 | v5.x | 向后兼容性更好、生态支持更广 |

---

## 4. 系统架构

### 总体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户界面 (H5 SPA)                         │
│           原生 HTML + CSS + JS (零构建，FastAPI 托管)             │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP (127.0.0.1:8080)
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI 后端 (Python 3.10+)                   │
│                                                                   │
│  ┌───────┐  ┌──────────┐  ┌──────────┐  ┌───────────┐          │
│  │ Routes │→│ LLM Config│→│ PRD APIs │→│ Session   │          │
│  └───┬───┘  └──────────┘  └──────────┘  └───────────┘          │
│      │                                                          │
│      ▼                                                          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  Core Pipeline                           │  │
│  │                                                         │  │
│  │  Step 1     Step 2      Step 3       Step 4             │  │
│  │  Perception  Decision   Execution    Execution          │  │
│  │  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐       │  │
│  │  │ Intent │  │ Dual   │  │Security│  │ Deploy │       │  │
│  │  │ Parser │→│Generator│→│ Audit  │─→│ Runner │       │  │
│  │  │ PRD    │  │Template│  │FixAgent│  │ Hardhat│       │  │
│  │  │ Parser │  │  Lib   │  │  (闭环) │  │ JS ETH │       │  │
│  │  └────────┘  └────────┘  └────────┘  └────────┘       │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │               Cross-Cutting Services                    │  │
│  │  ┌──────────────┐  ┌──────────────┐                     │  │
│  │  │ LLM Client   │  │ Conversation │                     │  │
│  │  │ (4 providers)│  │ Memory       │                     │  │
│  │  └──────────────┘  └──────────────┘                     │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     合约工具链 (Hardhat)                         │
│                                                                  │
│  ┌──────────┐  ┌────────────┐  ┌──────────┐                   │
│  │ Solidity │→│ Hardhat    │→│ Deploy   │                   │
│  │ Compiler │  │ Network    │  │ Script   │                   │
│  └──────────┘  └────────────┘  └──────────┘                   │
│                                                                  │
│  依赖: OpenZeppelin v4.9.6, ethers v6                          │
└─────────────────────────────────────────────────────────────────┘
```

### 4.1 处理流水线

系统将合约生成分解为 4 个阶段（模仿人类专家的认知流程）：

```
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│  ① 感知   │──▶│  ② 决策   │──▶│  ③ 执行   │──▶│  ④ 交付   │
│ 输入理解   │   │ 方案设计  │   │ 审查部署  │   │ 结果展示  │
│ 50-200ms  │   │  <1s/5s  │   │  <2s     │   │ 即时     │
└──────────┘   └──────────┘   └──────────┘   └──────────┘
```

每个阶段职责清晰、独立可测、可单独降级。

---

## 5. 核心模块设计

### 5.1 感知层 — 意图解析

**文件**: `backend/core/intent_parser.py`

将自然语言输入转换为结构化的 `IntentResult`：

```python
class IntentResult(BaseModel):
    contract_type: str       # erc20 / erc721 / multisig / custom
    confidence: float         # 0.0~1.0
    params: dict              # 提取的参数
    custom_logic: str = ""    # 自定义需求描述
```

**双模式实现**:

```
          ┌──────────────────┐
          │  输入文本         │
          └────────┬─────────┘
                   │
          ┌────────▼────────┐
          │  LLM 模式       │  ← 有 API Key
          │  调用 chat_comp │    特定 system prompt
          │  返回 JSON      │
          └────────┬────────┘
                   │
          ┌────────▼────────┐
          │  Mock 模式      │  ← 无 API Key
          │  关键词匹配      │    正则表达式提取
          │  参数提取        │    支持中英文
          └────────┬────────┘
                   │
          ┌────────▼────────┐
          │  IntentResult   │
          └─────────────────┘
```

**Mock 模式参数提取示例**（正则表达式）:

| 合约类型 | 触发关键词 | 提取参数 |
|---------|-----------|---------|
| ERC20 | token, 代币 | name, symbol, supply |
| Multisig | 多签, 管理员 | owners, required |
| Vesting | 锁仓, 解锁 | duration, cliff |

### 5.2 感知层 — PRD 文档 Pipeline

**文件**: `backend/core/prd_parser.py`

**三级提炼 Pipeline**:

```
PRD 文档上传
    │
    ▼
extract_text()
├── python-docx (.docx)
├── pypdf (.pdf)
└── 直接读取 (.md / .txt)
    │
    ▼
┌─────────────────────────────────────────────┐
│  Tier 判定                                   │
│                                              │
│  全文长度 < 4k 字符?                          │
│      ├── Yes ──▶ Tier 1: 全文直传（无损）      │
│      │          优势: 短文档无信息损失          │
│      │                                        │
│      └── No ──▶ 有 API Key?                   │
│           ├── Yes ──▶ Tier 2: LLM 提炼        │
│           │          生成结构化摘要             │
│           │                                    │
│           └── No ──▶ Tier 3: 关键词扫描        │
│                      零外部依赖                 │
│                      提取合约相关术语           │
└─────────────────────────────────────────────┘
```

### 5.3 决策层 — 双轨生成引擎

**文件**: `backend/core/dual_generator.py` + `backend/core/template_lib.py`

**核心决策逻辑**:

```python
async def generate_contract(intent: IntentResult) -> tuple[str, str]:
    if intent.confidence >= 0.8 and intent.contract_type != "custom":
        # 轨道 A: 模板模式 — f-string 确定性编译
        code = compile_template(intent.contract_type, intent.params)
        return code, "template"
    else:
        # 轨道 B: LLM 自由生成
        code = await llm_generate(intent)
        code = _validate_and_fix(code)     # 后处理校验
        return code, "ai_generated"
```

**模板库** (6 种):

| 模板 | 文件 | 参数 | 复杂度 |
|------|------|------|--------|
| ERC20 | `_erc20_template()` | name, symbol, supply | 低 |
| ERC721 | `_erc721_template()` | name, symbol, baseURI | 中 |
| ERC1155 | `_erc1155_template()` | uri | 中 |
| Multisig | `_multisig_template()` | owners, required | 高 |
| Vesting | `_vesting_template()` | token, duration, cliff | 高 |
| Staking | `_staking_template()` | stakingToken, rewardToken | 高 |

**后处理校验 `_validate_and_fix()`** 保证:

- SPDX 标识符存在
- pragma solidity 版本声明
- 基础语法错误修正（括号匹配、缺少分号等）
- OZ 版本相关修正

### 5.4 执行层 — 安全审计

**文件**: `backend/core/security_audit.py`

**双引擎策略**:

```
         ┌─────────────────────┐
         │ run_security_audit() │
         └────────┬────────────┘
                  │
         ┌────────▼────────┐
         │ Slither 可用?    │
         └──┬──────┬───────┘
          Yes│      │No
             ▼      ▼
     ┌────────────┐  ┌──────────────────┐
     │ Slither    │  │ 内置规则引擎      │
     │ 工业级     │  │ 20+ 静态分析规则  │
     │ JSON 解析  │  │ 行号定位          │
     │ 结果映射   │  │ 可读描述          │
     └─────┬──────┘  └────────┬─────────┘
           │                  │
           └────────┬─────────┘
                    ▼
          ┌──────────────────┐
          │ 评分卡 (0-100)    │
          │                  │
          │ 100 - 高危×30    │
          │     - 中危×10    │
          │     - 低危×3     │
          └──────────────────┘
```

**内置规则分类**:

```
高危 (7 条)         中危 (7 条)         低危 (6 条)
───────────        ───────────        ──────────
tx.origin          gasleft()          缺少 SPDX
delegatecall       block.timestamp    缺少 event
selfdestruct       block.number       缺少 revert
call.value         .transfer()        缺少 pragma
call{value:}       encodePacked       缺少 constructor
assembly           approve()          合约过长
receive+call       msg.value+loop     函数过多
                                       缺少 abstract
```

**可读性改进 (v2)**:

审计报告不再展示 regex 模式，而是使用 `_pattern_to_readable()` 转换为自然语言描述。例如：
- `\.call\{value:` → "使用低级别 call{value}（需检查返回值）"
- `tx\.origin` → "使用 tx.origin 做身份验证（钓鱼攻击风险）"

同时每个风险项附带**精确行号**，便于定位。

### 5.5 修复层 — FixAgent 闭环

**文件**: `backend/core/fix_agent.py`

**设计动机**: 安全审计发现了风险但无法修复 — 这是大多数审计工具的共性缺陷。ContractCraft 通过 FixAgent 完成闭环。

```
         ┌──────────────────┐
         │  安全审计          │
         │  评分 45/100      │
         └────────┬─────────┘
                  │ 风险报告
                  ▼
         ┌──────────────────┐
         │  FixAgent 入口    │
         └────────┬─────────┘
                  │
         ┌────────▼────────┐
         │  有 API Key?     │
         └──┬──────┬───────┘
          Yes│      │No
             ▼      ▼
     ┌──────────┐  ┌──────────┐
     │ LLM 模式  │  │ Mock 模式 │
     │          │  │          │
     │ 风险+代码 │  │ 规则驱动  │
     │ → LLM    │  │ SPDX     │
     │ → 修复   │  │ pragma   │
     │          │  │ require  │
     │ 重新审计  │  │ tx.origin│
     │ 评分提升? │  │ call fix │
     │  ┌──┴──┐ │  │ 等 10+   │
     │ Yes   No│ │  │          │
     │  │    │ │  └─────┬────┘
     │  │    │ │        │
     │  │    └─│─▶ Mock │
     │  │      │  降级   │
     └──┴──────┴────────┘
           │
           ▼
     ┌──────────────────┐
     │  重新审计 + 展示   │
     │  评分 78/100      │
     │  用户可再次修复    │
     └──────────────────┘
```

**Mock 模式修复规则**:

| 规则 | 修复策略 |
|------|---------|
| tx.origin | 替换为 msg.sender |
| delegatecall | 替换为 staticcall |
| selfdestruct | 替换为 assert (禁用) |
| call{value:} 无返回值检查 | 添加 `(bool success,)` + `require(success)` |
| 无 SPDX | 添加 `// SPDX-License-Identifier: MIT` |
| 无 pragma | 添加 `pragma solidity ^0.8.20;` |
| require 无错误消息 | 补充错误消息字符串 |
| 无 constructor | 添加默认构造函数 |

**LLM 修复引导** — 通过 `_generate_fix_guide()` 为每类风险生成具体的修复指引，随风险报告一起发送给 LLM，提高修复准确率。

### 5.6 执行层 — 沙箱部署

**文件**: `backend/core/deploy_runner.py`

**部署流程**:

```
1. 接收合约代码
2. 写入 Hardhat src/ 目录
3. 自动推导构造函数参数
   └── 已知模板: 按参数名匹配类型 (address, uint256...)
   └── AI 生成: 通过 Solidity 类型签名推导
4. OZ v5→v4 兼容修正
   └── import 路径重写 (v5 风格 → v4 风格)
   └── 语法修正 (v5 特定 syntax → v4 兼容)
5. 执行编译 (npx hardhat compile)
6. 执行部署 (npx hardhat run scripts/deploy.js)
7. 返回 {address, gas_used}
```

**安全门槛**: 仅当安全评分 ≥ 50 时才触发部署，防止部署含有高危漏洞的合约。

---

## 6. 设计模式应用

| 模式 | 应用位置 | 实现方式 | 解决的问题 |
|------|---------|---------|-----------|
| **Pipeline** | 4 步处理流水线 | 顺序调用，每步独立 | 将复杂流程分解为可独立测试、降级、扩展的阶段 |
| **Strategy** | 双轨生成引擎 | `template` vs `ai_generated` 动态选择 | 不同场景使用不同算法，互不干扰 |
| **Adapter** | LLM 客户端 | 统一 `chat_completion()` 接口，4 个提供商实现 | 屏蔽多 LLM 提供商差异，运行时切换 |
| **Template Method** | 6 种合约模板 | f-string 参数注入，骨架固定 | 合约结构标准化，参数化差异点 |
| **Facade** | `/api/generate` | 单一端点封装整个流水线 | 对外暴露简洁接口，隐藏内部复杂度 |
| **Graceful Degradation** | 全局降级机制 | 检测 API Key 和依赖可用性 | 无外部依赖时功能完整可用 |
| **Chain of Responsibility** | PRD 三级 Pipeline | 按条件选择处理链 | 根据条件和资源自动选择处理路径 |
| **Observer** | 安全审计 → 修复触发 | 评分 < 80 触发修复机制 | 审计结果自动驱动修复动作 |

---

## 7. API 设计

### 端点一览

| Method | Path | 说明 |
|--------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/api/generate` | 核心: NL → 合约生成 |
| POST | `/api/fix` | 安全修复 |
| POST | `/api/session/new` | 创建新会话 |
| GET | `/api/session/{sid}` | 获取会话历史 |
| DELETE | `/api/session/{sid}/history/{index}` | 删除历史轮次 |
| GET | `/api/ai/config` | 获取 LLM 配置状态 |
| POST | `/api/ai/config` | 更新 LLM 配置 |
| POST | `/api/prd/upload` | 上传解析 PRD 文档 |

### 核心端点: POST /api/generate

**Request**:
```json
{
  "prompt": "多签钱包，10 个管理员，至少 5 人签名",
  "prd_context": "",
  "session_id": ""
}
```

**Response**:
```json
{
  "code": "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n...",
  "mode": "template",
  "security": {
    "score": 85,
    "risks": [
      {"level": "low", "title": "合约行数: 156", "message": "中等规模合约", "lines": []}
    ],
    "mode": "basic"
  },
  "deploy": {
    "success": true,
    "address": "0x5FbD...a3aa",
    "gas_used": "1,718,531",
    "error": null,
    "test_results": []
  },
  "intent": {
    "contract_type": "multisig",
    "confidence": 0.95,
    "params": {"owners": 10, "required": 5},
    "custom_logic": ""
  },
  "elapsed_seconds": 2.3,
  "session_id": "sess_abc123",
  "history": [],
  "guidance": ""
}
```

### 核心端点: POST /api/fix

**Request**:
```json
{
  "code": "contract Vulnerable { ... }",
  "prompt": "",
  "session_id": "sess_abc123",
  "risks": [
    {"level": "high", "title": "使用 tx.origin 做身份验证", "lines": [5]}
  ]
}
```

**Response**:
```json
{
  "fixed_code": "contract Vulnerable { ... }",
  "new_security": {
    "score": 78,
    "risks": [],
    "mode": "basic"
  },
  "fixes_applied": [
    "将 tx.origin 替换为 msg.sender（防止钓鱼攻击）"
  ],
  "elapsed_seconds": 3.2
}
```

---

## 8. 数据模型

详见 `backend/schemas.py`:

```python
GenerateRequest     # {prompt, prd_context, session_id}
GenerateResponse    # {code, mode, security, deploy, intent, elapsed, ...}
FixRequest          # {code, prompt, session_id, risks}
FixResponse         # {fixed_code, new_security, fixes_applied, elapsed}
IntentResult         # {contract_type, confidence, params, custom_logic}
SecurityReport      # {score, risks[], mode}
RiskItem            # {level, title, message, lines[]}
DeployResult        # {success, address, gas_used, error, test_results[]}
ConversationTurn    # {prompt, code, mode, score, deploy_addr, gas, elapsed}
```

---

## 9. 对话记忆设计

**文件**: `backend/core/conversation_memory.py`

### 会话存储

使用内存字典进行会话管理：

```python
sessions = {
    "sess_abc123": {
        "last_code": "...",      # 上次生成的代码
        "last_intent": {...},     # 上次解析的意图
        "history": [...]          # 对话历史列表
    }
}
```

### 迭代 vs 新建判定

关键设计点：避免将"重新生成"错误判定为"迭代修改"。

```python
_FORCE_NEW_KEYWORDS = ["重新生成", "新建", "从头", "另一个", ...]
_MODIFICATION_KEYWORDS = ["修改", "添加", "更新", "加上", "删除", ...]

def is_modification_request(prompt: str) -> bool:
    # 优先检查 force-new 关键词
    for kw in _FORCE_NEW_KEYWORDS:
        if kw in prompt:
            return False
    # 再检查修改关键词
    for kw in _MODIFICATION_KEYWORDS:
        if kw in prompt:
            return True
    return False
```

### 非合约输入引导

当检测到用户输入与合约无关时（如"今天天气怎么样"），跳过生成流程，返回引导提示：

```python
_CONTRACT_GUIDANCE = """## 如何使用 ContractCraft ...

### 支持生成的合约类型
- **代币合约**: ERC20、ERC721(NFT)、ERC1155
- **钱包合约**: 多签钱包
- **锁仓合约**: 线性解锁
- **质押合约**: 质押挖矿
- **自定义合约**: 众筹、拍卖、空投...

### 示例输入
- "ERC20 代币，总量 100 万，符号 MYT"
- "多签钱包，5 个管理员，至少 3 人签名"
- "创建一个众筹平台合约..."
"""
```

---

## 10. 优雅降级机制

### 降级层次

```
                          ┌─────────────────────────┐
                          │  Full Mode              │
                          │  LLM + Slither           │
                          │  AI 生成 + 工业级审计    │
                          └────────┬────────────────┘
                                   │ 无 API Key
                          ┌────────▼────────────────┐
                          │  Mock LLM Mode          │
                          │  Mock 意图 + Mock 生成  │
                          │  规则审计 + 规则修复    │
                          │  功能完整可用            │
                          └────────┬────────────────┘
                                   │ 无 Slither / Hardhat
                          ┌────────▼────────────────┐
                          │  Minimal Mode           │
                          │  Mock 意图 + Mock 生成  │
                          │  内置规则审计            │
                          │  部署不可用              │
                          └─────────────────────────┘
```

### 降级不影响的功能

| 功能 | Full | Mock LLM | Minimal |
|------|------|----------|---------|
| 6 种模板生成 | ✅ | ✅ | ✅ |
| 参数提取 | ✅ | ✅ (正则) | ✅ (正则) |
| 安全审计 | ✅ (Slither) | ✅ (内置规则) | ✅ (内置规则) |
| 自动修复 | ✅ (LLM) | ✅ (规则驱动) | ✅ (规则驱动) |
| 沙箱部署 | ✅ | ✅ | ❌ |
| PRD 解析 | ✅ (LLM 提炼) | ✅ (关键词) | ✅ (关键词) |
| 对话记忆 | ✅ | ✅ | ✅ |

---

## 11. 安全考量

### 审计引擎安全

- **内置规则引擎**: 纯静态分析，不执行代码，无运行时风险
- **Slither 集成**: 在隔离的临时文件中运行，自动清理
- **评分卡**: 宽严相济，高危扣 30 分保证高风险被重视，低危仅扣 3 分避免过度报警

### 部署安全

- **沙箱环境**: Hardhat Network 是本地模拟器，不涉及真实资产
- **评分门槛**: 评分 ≥ 50 才部署，防止高危合约上线
- **临时文件清理**: 使用 `_safe_remove()` 确保每次分析后清理临时文件

### 修复安全

- **LLM 修复验证**: 修复后重新审计，评分未提升则降级到规则修复
- **Mock 修复保守**: 最小化改动，以注释替换代替代码删除
- **可重复修复**: 修复是可逆的、可重复的操作，用户可多次尝试

---

## 12. 开发与运行指南

### 环境要求

| 依赖 | 最低版本 | 说明 |
|------|---------|------|
| Python | 3.10+ | FastAPI 异步支持 |
| Node.js | 18+ | Hardhat 编译要求 |
| npm | 9+ | OZ 依赖管理 |

### 快速启动

```bash
# 1. Python 依赖
pip install -r backend/requirements.txt
pip install python-docx pypdf   # PRD 解析

# 2. 合约工具链
cd contracts && npm install && cd ..

# 3. (可选) LLM API Key
set LLM_API_KEY=sk-your-key

# 4. 启动
cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8080
```

### 项目结构

```
contractcraft_hackathon/
├── backend/
│   ├── main.py                    # FastAPI 入口
│   ├── schemas.py                 # Pydantic 模型
│   ├── requirements.txt           # Python 依赖
│   ├── core/
│   │   ├── llm_client.py          # LLM 客户端 + Mock
│   │   ├── intent_parser.py       # 意图解析
│   │   ├── dual_generator.py      # 双轨生成
│   │   ├── template_lib.py        # 6 种模板
│   │   ├── security_audit.py      # 安全审计
│   │   ├── fix_agent.py           # 自动修复
│   │   ├── deploy_runner.py       # 沙箱部署
│   │   ├── prd_parser.py          # PRD 解析
│   │   └── conversation_memory.py # 对话记忆
│   └── api/
│       ├── routes.py              # API 路由
│       ├── llm_config.py          # LLM 配置
│       └── prd_upload.py          # PRD 上传
├── contracts/                     # Hardhat 项目
│   ├── hardhat.config.js
│   ├── package.json
│   ├── scripts/deploy.js
│   └── src/
├── frontend/
│   └── index.html                 # H5 SPA
├── scripts/
│   ├── check_env.py               # 环境检查
│   └── demo_workflow.py           # 工作流演示
└── docs/
    └── design-rfc.md              # 本文档
```

---

## 13. 未来路线图

### 短期 (1-3 月)

| 方向 | 说明 |
|------|------|
| 多链部署 | BSC、Polygon、Arbitrum 等 EVM 兼容链 |
| 测试生成 | 自动生成 Hardhat 测试脚本，覆盖核心路径 |
| 合约升级 | UUPS / Transparent Proxy 模式 |
| 编辑器集成 | VSCode 插件 |

### 中期 (3-6 月)

| 方向 | 说明 |
|------|------|
| 可视化编排 | 拖拽式合约模块组合 |
| 形式化验证 | Halmos / Certora 集成 |
| 知识库积累 | Solidity 安全最佳实践库 |
| 批量部署 | 多合约工厂模式 |

### 长期 (6-12 月)

| 方向 | 说明 |
|------|------|
| 全栈 dApp | 前端 + 合约 + 后端索引完整生成 |
| 实时协作 | 多人协同 + Git 版本管理 |
| 监控面板 | 链上状态监控 + 异常告警 |
| 跨链互操作 | LayerZero / 跨链桥集成 |

---

> ContractCraft — 让智能合约开发从"专家手艺"变成"标准化流水线"。
