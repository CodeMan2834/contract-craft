<p align="center">
  <h1 align="center">⚒️ ContractCraft · 合约工坊</h1>
  <p align="center">
    <em>AI Agent-powered Smart Contract Development Platform</em>
    <br/>
    <em>自然语言 → 智能合约 · 安全审计 · 一键部署</em>
  </p>
  <p align="center">
    <a href="https://github.com/CodeMan2834/contractcraft_hackathon/blob/master/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"></a>
    <img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="Python">
    <img src="https://img.shields.io/badge/solidity-%5E0.8.20-orange" alt="Solidity">
    <img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs Welcome">
    <img src="https://img.shields.io/badge/offline%20demo-ready-success" alt="Offline Demo">
  </p>
</p>

<p align="center">
  <b>English</b> · <a href="#quick-start">Quick Start</a> · <a href="#features">Features</a> · <a href="#architecture">Architecture</a>
  <br/>
  <b>中文</b> · <a href="#快速开始">快速开始</a> · <a href="#核心功能">核心功能</a> · <a href="#架构">架构</a>
</p>

---

Describe your smart contract in natural language → ContractCraft handles the rest: **intent parsing, code generation, security audit, auto-fix, and sandbox deployment** — all in one pipeline.

用自然语言描述你的合约需求 → ContractCraft 自动完成 **意图解析、代码生成、安全审计、自动修复、沙箱部署** 全流程。

> 🏆 Kupasi Hackathon 2026 — Data Group Challenge
>
> 🚀 **No API key required** — Mock mode works fully offline with zero configuration.
> **无需 API Key** — Mock 模式下无需任何配置即可完整运行。

---

## Quick Start

```bash
git clone https://github.com/CodeMan2834/contractcraft_hackathon.git
cd contractcraft_hackathon

# Install backend deps
pip install -r backend/requirements.txt

# Install Hardhat & OpenZeppelin
cd contracts && npm install && cd ..

# Start the server
cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8080
```

Open **http://localhost:8080** in your browser. No API key, no blockchain node, no hassle.

### Try these examples

| Input | Contract Type | Mode |
|-------|--------------|------|
| "ERC20 token, total supply 1 million, supports mint and burn" | ERC20 | Template <1s |
| "Multi-sig wallet, 10 owners, 5 signatures required" | MultiSig | Template <1s |
| "NFT collection with whitelist minting" | ERC721 | Template <1s |
| "Linear vesting, 180-day lockup, 30-day cliff" | Vesting | Template <1s |
| "Staking USDT to earn MYT tokens" | Staking | Template <1s |
| "Crowdfunding platform with project creation and refunds" | Custom | AI 5-15s |

---

## Features

### 🎯 Natural Language → Contract

Type what you want in plain English/Chinese. The intent parser understands 7 contract types and extracts parameters automatically.

### 📋 PRD Document Upload

Upload `.md / .txt / .docx / .pdf` files. The 3-tier parser passes through short docs, LLM-summarizes long docs, or keyword-extracts when offline.

### 🛡️ Built-in Security Audit

20+ static analysis rules covering reentrancy, access control, integer overflow, gas wastes, and more. Dual engine: **Slither** (industrial) + **built-in rules** (always available). Score card with risk breakdown.

### 🔄 Auto-Fix Loop

Score too low? One click to auto-fix. The fix agent addresses each risk, re-audits, and iterates until the score improves.

### 🚀 Sandbox Deploy

Zero-config deployment on local Hardhat network. Automatic constructor argument derivation, OZ v4/v5 compatibility handling.

### 💬 Conversation Memory

"Add a mint function" → detects as **iteration**, modifies existing code. "Create a new one" → detects as **fresh generation**. No context confusion.

### 🔌 Multi-LLM Support

DeepSeek (default), OpenAI, SiliconFlow, or any OpenAI-compatible provider. Switch at runtime. **Zero config = Mock mode**, fully functional.

---

## Architecture

```
User Input (NL / PRD Doc)
        │
   ┌─────▼──────────────────────────────┐
   │  Perception Layer                   │
   │  Intent Parser + PRD Parser         │
   │  NL → structured IntentResult      │
   └─────────────┬──────────────────────┘
                 │
   ┌─────────────▼──────────────────────┐
   │  Decision Layer                     │
   │  Dual Generator                     │
   │                                     │
   │  confidence ≥ 0.8 ──Yes──▶ Template │
   │                     └No───▶ LLM Gen │
   └─────────────┬──────────────────────┘
                 │
   ┌─────────────▼──────────────────────┐
   │  Execution Layer — Audit           │
   │  Security Audit (Slither + 20 rules)│
   │  Score + Risk Breakdown            │
   └─────────────┬──────────────────────┘
                 │
   ┌─────────────▼──────────────────────┐
   │  Execution Layer — Deploy          │
   │  Hardhat Sandbox Deployment        │
   │  Address + Gas + Test Results      │
   └────────────────────────────────────┘
```

### Key Design Patterns

| Pattern | Where | Why |
|---------|-------|-----|
| **Pipeline** | 4-stage flow | Decoupled, testable, extensible |
| **Strategy** | Template vs AI gen | Speed vs flexibility balance |
| **Adapter** | 4 LLM providers | Unified interface, hot-swappable |
| **Graceful Degradation** | Mock fallback | Zero-config, always works |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python FastAPI |
| Contracts | Hardhat v2.19 + ethers v6 |
| Contract Lib | OpenZeppelin v4.9.6 |
| Generation | F-string templates / LLM (OpenAI-compatible) |
| Audit | Custom 20+ rules + Slither |
| Frontend | Vanilla HTML + CSS + JS (single page, no build) |
| Docs Parsing | python-docx / pypdf |

---

## Project Structure

```
├── backend/                  # FastAPI server
│   ├── main.py               # Entry point
│   ├── core/                 # Core engine modules
│   │   ├── intent_parser.py  # NL → structured intent
│   │   ├── dual_generator.py # Template + AI generation
│   │   ├── template_lib.py   # 6 contract templates
│   │   ├── security_audit.py # 20+ audit rules
│   │   ├── fix_agent.py      # Auto-fix engine
│   │   ├── deploy_runner.py  # Sandbox deploy
│   │   ├── prd_parser.py     # PRD document parser
│   │   └── conversation_memory.py
│   └── api/                  # API endpoints
├── contracts/                # Hardhat project
│   ├── src/                  # Generated contracts
│   └── scripts/deploy.js
├── frontend/                 # SPA frontend
│   └── index.html
└── docs/                     # Documentation
```

---

## LLM Configuration

| Provider | Default Model | API Address |
|----------|--------------|-------------|
| DeepSeek | `deepseek-chat` | `https://api.deepseek.com/v1` |
| OpenAI | `gpt-4o-mini` | `https://api.openai.com/v1` |
| SiliconFlow | `Pro/deepseek-ai/DeepSeek-V3` | `https://api.siliconflow.cn/v1` |
| Custom | Any OpenAI-compatible | User-defined |

Set via environment variables (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`) or the UI settings panel.

---

## Roadmap

- **Short term**: Multi-chain deployment, automated test generation, VSCode extension
- **Mid term**: Visual contract composer, formal verification (Halmos/Certora), batch deployment
- **Long term**: Full-stack dApp generation, real-time collaboration, cross-chain interoperability

---

## Contributing

PRs welcome! Feel free to open issues for bugs, features, or questions.

---

<p align="center">
  <i>ContractCraft — Turning smart contract development from a craft into a pipeline.</i>
  <br/>
  <i>让智能合约开发从"专家手艺"变成"标准化流水线"</i>
</p>
