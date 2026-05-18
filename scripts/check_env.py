#!/usr/bin/env python3
"""ContractCraft 环境预检查脚本"""
import subprocess, sys, importlib, os

checks = []
all_ok = True


def check(name, fn):
    global all_ok
    try:
        ok = fn()
        print(f"{'✅' if ok else '❌'} {name}")
        all_ok = all_ok and ok
    except Exception as e:
        print(f"❌ {name} ({e})")
        all_ok = False


# Python 版本
check("Python >= 3.10", lambda: sys.version_info >= (3, 10))

# Python 包
for pkg in ["fastapi", "uvicorn", "httpx", "pydantic"]:
    check(pkg, lambda p=pkg: importlib.util.find_spec(p) is not None)

# Slither
check("slither-analyzer", lambda: subprocess.run(["slither", "--version"], capture_output=True).returncode == 0)

# Node.js
try:
    node_v = subprocess.run(["node", "--version"], capture_output=True, text=True)
    npm_v = subprocess.run(["npm", "--version"], capture_output=True, text=True)
    check("Node.js", lambda: node_v.returncode == 0)
    check("npm", lambda: npm_v.returncode == 0)
except Exception:
    check("Node.js/npm", lambda: False)

# Hardhat (在 contracts 目录下)
if os.path.isdir("contracts/node_modules"):
    check("hardhat (node_modules 已安装)", lambda: os.path.isdir("contracts/node_modules/hardhat"))
    check("@openzeppelin/contracts", lambda: os.path.isdir("contracts/node_modules/@openzeppelin/contracts"))
else:
    print("⚠ contracts/node_modules 未安装，请在 contracts/ 目录执行 npm install")

# 环境变量
check("LLM_API_KEY", lambda: bool(os.getenv("LLM_API_KEY")))

print(f"\n{'='*40}")
print(f"所有依赖就绪 ✅" if all_ok else "部分依赖缺失，请安装 ❌")
sys.exit(0 if all_ok else 1)
