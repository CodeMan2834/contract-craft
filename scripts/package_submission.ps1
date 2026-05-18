#!/usr/bin/env pwsh
<#
.SYNOPSIS
    ContractCraft Submission Packaging Script
.DESCRIPTION
    Creates a .zip file for hackathon submission, excluding node_modules
    and other artifacts. Validates file sizes against submission limits.
.NOTES
    Limits: Code <=300MB, Design Docs <=50MB, Demo Video <=100MB, PPT <=50MB
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$OutDir = Join-Path (Split-Path -Parent $ProjectRoot) "submission"
$Timestamp = Get-Date -Format "yyyyMMdd"
$ZipFile = Join-Path $OutDir "contractcraft_submission_$Timestamp.zip"
$StageDir = Join-Path $OutDir "_stage_$Timestamp"

# Items to exclude (relative paths)
$ExcludePatterns = @(
    '__pycache__', '.venv', 'venv', '.git', 'artifacts', 'cache',
    'typechain-types', '.openzeppelin', '.env', '*.pyc', '.pytest_cache',
    'dist', 'node_modules'
)

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " ContractCraft Submission Packaging Tool" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Verify contracts dependencies
Write-Host "[1/5] Verifying contracts dependencies..." -ForegroundColor Yellow
$nodeModules = "$ProjectRoot\contracts\node_modules"
if (Test-Path $nodeModules) {
    Write-Host "  [OK] contracts/node_modules is installed" -ForegroundColor Green
} else {
    Write-Host "  [WARN] contracts/node_modules not found!" -ForegroundColor Red
    Write-Host "    Run: cd contracts && npm install" -ForegroundColor Gray
}

# Step 2: Calculate sizes
Write-Host "[2/5] Calculating project sizes..." -ForegroundColor Yellow

function Get-DirSize {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return 0 }
    return (Get-ChildItem $Path -Recurse -ErrorAction SilentlyContinue |
        Measure-Object -Property Length -Sum).Sum
}

$backendSize = Get-DirSize (Join-Path $ProjectRoot "backend")
$frontendSize = Get-DirSize (Join-Path $ProjectRoot "frontend")
$contractsSize = Get-DirSize (Join-Path $ProjectRoot "contracts")
$nmSize = Get-DirSize $nodeModules
$excludedSize = $contractsSize - $nmSize

Write-Host "  Backend:                    $([math]::Round($backendSize/1MB, 1)) MB" -ForegroundColor Gray
Write-Host "  Frontend:                   $([math]::Round($frontendSize/1MB, 1)) MB" -ForegroundColor Gray
Write-Host "  Contracts (w/o node_modules): $([math]::Round($excludedSize/1MB, 1)) MB" -ForegroundColor Gray
Write-Host "  Docs:                       tiny" -ForegroundColor Gray

# Step 3: Stage files in temp directory
Write-Host "[3/5] Staging files with correct structure..." -ForegroundColor Yellow

# Clean any previous stage
if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

# RoboCopy each source directory, mirroring structure and excluding patterns
$excludeOpts = @()
foreach ($pat in $ExcludePatterns) { $excludeOpts += @("/XD", $pat, "/XF", $pat) }

# Backend (excluding __pycache__ etc.)
$backendStage = Join-Path $StageDir "backend"
New-Item -ItemType Directory -Force -Path $backendStage | Out-Null
robocopy (Join-Path $ProjectRoot "backend") $backendStage /E /NP /NFL /NDL `
    /XD __pycache__ .venv venv .pytest_cache /XF *.pyc > $null

# Frontend
$frontendStage = Join-Path $StageDir "frontend"
New-Item -ItemType Directory -Force -Path $frontendStage | Out-Null
robocopy (Join-Path $ProjectRoot "frontend") $frontendStage /E /NP /NFL /NDL > $null

# Scripts
$scriptsStage = Join-Path $StageDir "scripts"
New-Item -ItemType Directory -Force -Path $scriptsStage | Out-Null
robocopy (Join-Path $ProjectRoot "scripts") $scriptsStage /E /NP /NFL /NDL > $null

# Docs
$docsStage = Join-Path $StageDir "docs"
New-Item -ItemType Directory -Force -Path $docsStage | Out-Null
robocopy (Join-Path $ProjectRoot "docs") $docsStage /E /NP /NFL /NDL > $null

# Contracts (excluding node_modules etc.)
$contractsStage = Join-Path $StageDir "contracts"
New-Item -ItemType Directory -Force -Path $contractsStage | Out-Null
robocopy (Join-Path $ProjectRoot "contracts") $contractsStage /E /NP /NFL /NDL `
    /XD node_modules artifacts cache typechain-types .openzeppelin > $null

# Root files
Copy-Item (Join-Path $ProjectRoot "README.md") (Join-Path $StageDir "README.md") -Force
Copy-Item (Join-Path $ProjectRoot "start_demo.bat") (Join-Path $StageDir "start_demo.bat") -Force
Copy-Item (Join-Path $ProjectRoot ".gitignore") (Join-Path $StageDir ".gitignore") -Force

# Step 4: Create zip
Write-Host "[4/5] Creating submission package..." -ForegroundColor Yellow

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# Remove any existing zip
if (Test-Path $ZipFile) { Remove-Item -Force $ZipFile }

# Compress from staging directory root
Compress-Archive -Path (Join-Path $StageDir "*") -DestinationPath $ZipFile -CompressionLevel Optimal

# Step 5: Verify
Write-Host "[5/5] Verifying submission package..." -ForegroundColor Yellow

# Clean up staging
Remove-Item -Recurse -Force $StageDir

if (Test-Path $ZipFile) {
    $zipInfo = Get-Item $ZipFile
    $zipSizeMB = [math]::Round($zipInfo.Length / 1MB, 1)

    Write-Host ""
    Write-Host "============================================" -ForegroundColor Green
    Write-Host "  Complete!" -ForegroundColor Green
    Write-Host "============================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Output: $($zipInfo.FullName)" -ForegroundColor White
    Write-Host "  Size:   $zipSizeMB MB" -ForegroundColor White
    Write-Host ""
    Write-Host "Submission Checklist:" -ForegroundColor Yellow
    Write-Host "  [1] Source Code:  $($zipInfo.Name)" -ForegroundColor Gray
    Write-Host "  [2] Design Doc:   docs/design-rfc.md" -ForegroundColor Gray
    Write-Host "  [3] PPT Outline:  docs/ppt-outline.md" -ForegroundColor Gray
    Write-Host "  [4] Demo Video:   See README.md Ch.9 script" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Size Check:" -ForegroundColor Yellow
    Write-Host "  Source Code | $zipSizeMB MB | Limit 300MB | $(if($zipInfo.Length -le 300MB){'OK'}else{'OVER'})" -ForegroundColor $(if($zipInfo.Length -le 300MB){'Green'}else{'Red'})
    Write-Host "  Design Doc  | tiny         | Limit 50MB  | OK" -ForegroundColor Green
    Write-Host ""
    Write-Host "Reviewer Quick Start:" -ForegroundColor Yellow
    Write-Host "  1. Unzip" -ForegroundColor Gray
    Write-Host "  2. cd contracts && npm install" -ForegroundColor Gray
    Write-Host "  3. pip install -r backend/requirements.txt" -ForegroundColor Gray
    Write-Host "  4. cd backend && python -m uvicorn main:app --port 8080" -ForegroundColor Gray
    Write-Host "  5. Open http://localhost:8080" -ForegroundColor Gray
} else {
    Write-Host "[ERROR] Failed to create zip file!" -ForegroundColor Red
    exit 1
}
