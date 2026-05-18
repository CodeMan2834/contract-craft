#!/usr/bin/env python3
"""ContractCraft 全链路自动化演示脚本"""
import httpx
import json
import sys
import time

BASE = "http://localhost:8080"

TEST_CASES = [
    "帮我写一个 ERC20 代币，名字叫 MyToken，总量 100 万，有增发权限",
    "创建一个 NFT 合约，支持白名单铸造",
    "我要一个多签钱包，3 个人签名需要 2 个确认",
    "写一个带手续费的 ERC20，每次转账收 0.3% 手续费给合约拥有者",  # 自定义 LLM 生成
]


def test_workflow(prompt: str):
    print(f"\n{'='*60}")
    print(f"📝 输入: {prompt[:60]}{'...' if len(prompt) > 60 else ''}")
    print(f"{'='*60}")

    start = time.time()

    try:
        resp = httpx.post(f"{BASE}/api/generate", json={"prompt": prompt}, timeout=120)
        data = resp.json()
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return None

    elapsed = time.time() - start

    print(f"\n⏱ 耗时: {elapsed:.1f}s")
    print(f"📐 生成模式: {'📐 模板生成' if data.get('mode') == 'template' else '🛠️ AI 生成'}")
    print(f"📄 代码: {len(data.get('code', ''))} 字符")

    security = data.get("security", {})
    score = security.get("score", 0)
    risks = security.get("risks", [])
    if score >= 80:
        score_tag = "🟢"
    elif score >= 50:
        score_tag = "🟡"
    else:
        score_tag = "🔴"
    print(f"{score_tag} 安全评分: {score}/100")
    for r in risks:
        level_tag = {"high": "🔴", "medium": "🟡", "low": "ℹ️"}.get(r.get("level", ""), "⚪")
        print(f"   {level_tag} [{r.get('level', 'unknown')}] {r.get('title', '')}")

    deploy = data.get("deploy")
    if deploy:
        if deploy.get("success"):
            print(f"✅ 部署成功: {deploy.get('address', 'N/A')}")
            print(f"⛽ Gas: {deploy.get('gas_used', 'N/A')}")
        else:
            print(f"❌ 部署失败: {deploy.get('error', 'unknown')}")
    else:
        print("⏭ 跳过部署（安全评分过低）")

    return data


if __name__ == "__main__":
    # 检查后端是否运行
    try:
        httpx.get(f"{BASE}/health", timeout=5)
    except Exception:
        print(f"❌ 后端未运行，请先启动: uvicorn backend.main:app --port 8080")
        sys.exit(1)

    print(f"🚀 ContractCraft 全链路演示")
    print(f"后端地址: {BASE}")
    print(f"测试用例: {len(TEST_CASES)} 个")

    for i, prompt in enumerate(TEST_CASES, 1):
        print(f"\n--- 用例 {i}/{len(TEST_CASES)} ---")
        test_workflow(prompt)

    print(f"\n{'='*60}")
    print("✅ 演示完成")
