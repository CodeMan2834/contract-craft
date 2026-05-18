const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

/**
 * ContractCraft 部署脚本
 * 用法: node scripts/deploy.js <合约路径> <合约名> [构造参数JSON]
 * 输出: JSON { success, address, gas_used, error }
 */
async function main() {
    const contractPath = process.argv[2];
    const contractName = process.argv[3];
    const constructorArgs = process.argv[4] ? JSON.parse(process.argv[4]) : [];

    if (!contractPath || !contractName) {
        console.log(JSON.stringify({ success: false, error: "用法: node scripts/deploy.js <合约路径> <合约名> [构造参数]" }));
        process.exit(1);
    }

    if (!fs.existsSync(contractPath)) {
        console.log(JSON.stringify({ success: false, error: `合约文件不存在: ${contractPath}` }));
        process.exit(1);
    }

    try {
        // 编译
        await hre.run("compile");

        // 获取签名者
        const [deployer] = await hre.ethers.getSigners();

        // 获取合约工厂并部署（传入构造参数）
        const Factory = await hre.ethers.getContractFactory(contractName);
        const contract = await Factory.deploy(...constructorArgs);
        await contract.waitForDeployment();

        const deployTx = contract.deploymentTransaction();
        const receipt = await deployTx.wait();

        const result = {
            success: true,
            address: await contract.getAddress(),
            deployer: deployer.address,
            gas_used: receipt.gasUsed.toString(),
            block_number: receipt.blockNumber,
        };

        console.log(JSON.stringify(result));
    } catch (e) {
        const errMsg = (e && e.message) ? e.message.substring(0, 500)
            : (e && e.reason) ? e.reason.substring(0, 500)
            : (e && e.code) ? `Error code: ${e.code}`
            : (e && typeof e === 'string') ? e.substring(0, 500)
            : "Unknown error (no message)";
        console.log(JSON.stringify({ success: false, error: errMsg }));
        process.exit(1);
    }
}

main().catch(e => {
    const errMsg = (e && e.message) ? e.message.substring(0, 500)
        : (e && e.reason) ? e.reason.substring(0, 500)
        : (e && e.code) ? `Error code: ${e.code}`
        : (e && typeof e === 'string') ? e.substring(0, 500)
        : "Unknown error (no message)";
    console.log(JSON.stringify({ success: false, error: errMsg }));
    process.exit(1);
});
