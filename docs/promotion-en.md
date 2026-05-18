# Show HN: ContractCraft – AI Agent That Generates, Audits, and Deploys Solidity Contracts from Natural Language

I built an AI-powered smart contract development platform over the past 2 days for a hackathon.

**What it does:**
Describe your contract in plain English/Chinese → ContractCraft handles intent parsing, code generation, dual-engine security audit, auto-fix, and local Hardhat deployment — all in one pipeline.

**Why it's different:**
- 🎯 **Dual-track generation**: Standard contracts (ERC20/MultiSig/Vesting) use deterministic templates (<1s). Custom logic uses LLM with safety constraints.
- 🛡️ **Built-in security audit**: 20+ static analysis rules + optional Slither integration. Score card with auto-fix loop.
- 🚀 **Zero-config**: No API key required. Fully functional offline Mock mode with keyword/rule matching.
- 💬 **Conversation memory**: "Add mint function" → iteration mode. "Create new" → fresh generation. No context confusion.
- 📋 **PRD upload**: Drag-and-drop .md/.txt/.docx/.pdf, auto-extract requirements.

**Tech stack:** Python FastAPI backend, Hardhat + OpenZeppelin v4.9.6, vanilla HTML/CSS/JS frontend (no build step), multi-LLM support (DeepSeek/OpenAI/SiliconFlow).

**Try it in 30 seconds:**
```bash
pip install -r backend/requirements.txt
cd contracts && npm install && cd ..
cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8080
```
Open http://localhost:8080

No API key. No blockchain node. No hassle.

**Try these examples:**
- "ERC20 token, total supply 1 million, supports mint and burn"
- "Multi-sig wallet, 10 owners, 5 signatures required"
- "Crowdfunding platform with project creation and refunds"

GitHub: https://github.com/CodeMan2834/contractcraft_hackathon

Would love your feedback!

---

# ContractCraft — Build Smart Contracts in Natural Language

🧵 Thread:

1/ Writing a smart contract shouldn't require:
- 4 weeks learning Solidity
- $10k for a security audit
- 2 days setting up a dev environment

That's why I built ContractCraft — an AI Agent that does it all from one sentence.

2/ The architecture is a 4-stage Agentic Pipeline:

Perception (understand intent) → Decision (template or AI gen) → Execution (audit + fix loop) → Delivery (deploy + display)

3/ The dual-track generation is the key insight:
- High-confidence standard types → f-string templates, <1s, deterministic
- Custom logic → LLM with Solidity safety constraints, 5-15s

Template method pattern in action. Speed and flexibility, not either/or.

4/ Security is built-in, not bolted on:
- 20+ static analysis rules (reentrancy, access control, overflow, etc.)
- Slither integration when available
- Auto-fix loop: fix → re-audit → repeat until score improves
- Score gate: deploy only if score ≥ 50

5/ My favorite detail: non-contract input detection.

If someone types "what's the weather today", the system shows example prompts instead of hallucinating a garbage contract. Small UX detail, big impact on perceived quality.

6/ The project is fully open source (MIT).
No API key needed. Mock mode works offline.

→ https://github.com/CodeMan2834/contractcraft_hackathon

7/ Roadmap:
- Multi-chain deployment
- VSCode extension
- Formal verification (Halmos/Certora)
- Visual contract composer
- Full-stack dApp generation

Star/watch if interested! PRs welcome.
