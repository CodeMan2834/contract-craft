# Contributing to ContractCraft

Thanks for your interest in contributing! Here's how you can help.

## Getting Started

1. Fork the repo
2. Clone your fork: `git clone https://github.com/your-username/contract-craft.git`
3. Set up the dev environment:

```bash
pip install -r backend/requirements.txt
cd contracts && npm install && cd ..
```

4. Start the backend: `cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8080`
5. Open http://localhost:8080

## How to Contribute

### Report Bugs
Open an [Issue](https://github.com/CodeMan2834/contract-craft/issues/new?template=bug_report.md) with:
- Steps to reproduce
- Expected vs actual behavior
- Environment info (OS, Python version, etc.)

### Suggest Features
Open an [Issue](https://github.com/CodeMan2834/contract-craft/issues/new?template=feature_request.md) describing:
- What problem you're solving
- Your proposed solution
- Alternative approaches considered

### Submit Code

1. Create a branch: `git checkout -b feat/your-feature-name`
2. Make your changes
3. Test locally:
   - Backend: `cd backend && python -c "from main import app"`
   - Contracts: `cd contracts && npx hardhat compile`
4. Commit: `git commit -m "feat: description of your change"`
5. Push: `git push origin feat/your-feature-name`
6. Open a Pull Request

## Code Style

- **Python**: Keep it simple. No type annotations unless the logic is non-trivial.
- **Solidity**: Follow OpenZeppelin conventions. Use Solidity 0.8.20.
- **Frontend**: Vanilla HTML/CSS/JS. No build step.

## PR Checklist

- [ ] Backend imports successfully (`python -c "from main import app"`)
- [ ] Contracts compile (`cd contracts && npx hardhat compile`)
- [ ] No new warnings introduced
- [ ] PR description explains what and why

## Questions?

Open a [Discussion](https://github.com/CodeMan2834/contract-craft/discussions).
