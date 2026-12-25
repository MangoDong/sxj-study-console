#requires -Version 5.1
<#
.SYNOPSIS
  将 安全培训 · 学习控制台 以 Docker 镜像部署到 Azure Container Apps（无需本地安装 Docker）。

.DESCRIPTION
  1. 创建/复用资源组与 Azure Container Registry（Basic）
  2. 使用 az acr build 在 Azure 云端根据 Dockerfile 构建镜像
  3. 创建 Container Apps 环境并部署单个容器（外部 HTTPS 入口，目标端口 8787）
  4. 通过 Container Apps secrets 注入 SXJ_GATE_USER / SXJ_GATE_PASS，启用 HTTP Basic Auth 访问保护
  5. 输出公网 HTTPS 地址与登录凭据

.EXAMPLE
  az login
  .\scripts\deploy_azure.ps1 -Location eastasia
#>
param(
  [string]$ResourceGroup = 'sxj-study-console-rg',
  [string]$Location = 'eastasia',
  [string]$AppName = 'sxj-study-console',
  [string]$AcrName = '',
  [string]$ImageTag = 'v1.1.1',
  [string]$GateUser = 'sxjadmin',
  [string]$GatePass = '',
  [string]$AcrResourceGroup = '',
  [string]$ImageRepository = '',
  [switch]$SkipBuild
)
$ErrorActionPreference = 'Continue'
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $AcrResourceGroup) { $AcrResourceGroup = $ResourceGroup }
if (-not $ImageRepository) { $ImageRepository = $AppName }

function New-RandomPassword([int]$Length = 24) {
  $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
  $bytes = New-Object byte[] $Length
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) { throw '未找到 Azure CLI（az）。请先安装：https://learn.microsoft.com/cli/azure/install-azure-cli' }
$account = az account show --output json 2>$null | ConvertFrom-Json
if (-not $account) { throw '尚未登录 Azure，请先运行：az login' }
Write-Host ("Azure 订阅: {0} ({1})" -f $account.name, $account.id) -ForegroundColor Cyan

if (-not $AcrName) { $AcrName = 'sxjstudy' + (Get-Random -Minimum 100000 -Maximum 999999) }
$AcrName = $AcrName.ToLower() -replace '[^a-z0-9]', ''
if (-not $GatePass) { $GatePass = New-RandomPassword 24 }

# 允许自动安装 containerapp 扩展（首次使用会提示）
az config set extension.use_dynamic_install=yes_without_prompt --only-show-errors | Out-Null
az config set extension.dynamic_install_allow_preview=true --only-show-errors | Out-Null

Write-Host "[0/6] 注册所需 Azure 资源提供程序（首次使用需要，通常 30~90 秒）..." -ForegroundColor Yellow
$providers = @('Microsoft.App', 'Microsoft.ContainerRegistry', 'Microsoft.OperationalInsights')
foreach ($ns in $providers) {
  $state = az provider show --namespace $ns --query registrationState --output tsv 2>$null
  if ($state -ne 'Registered') {
    Write-Host "      注册 $ns ..."
    az provider register --namespace $ns --only-show-errors | Out-Null
  }
}
for ($i = 0; $i -lt 80; $i++) {
  $pending = @()
  foreach ($ns in $providers) {
    $state = az provider show --namespace $ns --query registrationState --output tsv 2>$null
    if ($state -ne 'Registered') { $pending += $ns }
  }
  if ($pending.Count -eq 0) { break }
  Start-Sleep -Seconds 3
}
if ($pending.Count -gt 0) { throw ('资源提供程序尚未注册完成: ' + ($pending -join ', ')) }
Write-Host '      提供程序已就绪。'

Write-Host "[1/6] 创建/复用资源组 $ResourceGroup ($Location)..." -ForegroundColor Yellow
az group create --name $ResourceGroup --location $Location --output none
if ($LASTEXITCODE -ne 0) { throw '创建资源组失败' }

Write-Host "[2/6] 创建/复用 Azure Container Registry $AcrName..." -ForegroundColor Yellow
az acr show --name $AcrName --resource-group $AcrResourceGroup --output none 2>$null | Out-Null
$acrExists = ($LASTEXITCODE -eq 0)
if (-not $acrExists) {
  az acr create --resource-group $AcrResourceGroup --name $AcrName --sku Basic --admin-enabled true --location $Location --output none
  if ($LASTEXITCODE -ne 0) { throw '创建 ACR 失败' }
} else {
  az acr update --name $AcrName --admin-enabled true --output none
}

if ($SkipBuild) {
  Write-Host "[3/6] 跳过云端构建，使用已推送的镜像（GitHub Actions 构建）..." -ForegroundColor Yellow
  az acr repository show-tags --name $AcrName --repository $ImageRepository --output tsv 2>$null
} else {
  Write-Host "[3/6] 在 Azure 云端构建 Docker 镜像（az acr build，无需本机 Docker）..." -ForegroundColor Yellow
  Push-Location $repoRoot
  try {
    az acr build --registry $AcrName --image ("{0}:{1}" -f $ImageRepository, $ImageTag) --file Dockerfile --platform linux/amd64 . --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'az acr build 失败（Azure for Students 订阅不支持 ACR Tasks，请改用 -SkipBuild，由 GitHub Actions 构建并推送镜像）' }
  } finally { Pop-Location }
}

Write-Host "[4/6] 创建/复用 Container Apps 环境 $AppName-env..." -ForegroundColor Yellow
$envName = "$AppName-env"
az containerapp env show --name $envName --resource-group $ResourceGroup --output none 2>$null | Out-Null
$envExists = ($LASTEXITCODE -eq 0)
if (-not $envExists) {
  az containerapp env create --name $envName --resource-group $ResourceGroup --location $Location --logs-destination none --output none
  if ($LASTEXITCODE -ne 0) { throw '创建 Container Apps 环境失败' }
}

Write-Host "[5/6] 部署容器应用 $AppName（外部 HTTPS 入口，目标端口 8787）..." -ForegroundColor Yellow
$acrServer = "$AcrName.azurecr.io"
$acrUser = az acr credential show --name $AcrName --query username --output tsv
$acrPass = az acr credential show --name $AcrName --query 'passwords[0].value' --output tsv
$image = "{0}/{1}:{2}" -f $acrServer, $ImageRepository, $ImageTag
az containerapp show --name $AppName --resource-group $ResourceGroup --output none 2>$null | Out-Null
$appExists = ($LASTEXITCODE -eq 0)
if (-not $appExists) {
  az containerapp create --name $AppName --resource-group $ResourceGroup --environment $envName --image $image --target-port 8787 --ingress external --transport http --min-replicas 1 --max-replicas 1 --cpu 0.25 --memory 0.5Gi --registry-server $acrServer --registry-username $acrUser --registry-password $acrPass --secrets "sxj-gate-user=$GateUser" "sxj-gate-pass=$GatePass" --env-vars "SXJ_GATE_USER=secretref:sxj-gate-user" "SXJ_GATE_PASS=secretref:sxj-gate-pass" "SXJ_DATA_DIR=/data" "SXJ_HOST=0.0.0.0" "PORT=8787" --output none
  if ($LASTEXITCODE -ne 0) { throw '创建 Container App 失败' }
} else {
  az containerapp secret set --name $AppName --resource-group $ResourceGroup --secrets "sxj-gate-user=$GateUser" "sxj-gate-pass=$GatePass" --output none
  az containerapp update --name $AppName --resource-group $ResourceGroup --image $image --set-env-vars "SXJ_GATE_USER=secretref:sxj-gate-user" "SXJ_GATE_PASS=secretref:sxj-gate-pass" "SXJ_DATA_DIR=/data" "SXJ_HOST=0.0.0.0" "PORT=8787" --min-replicas 1 --max-replicas 1 --output none
  if ($LASTEXITCODE -ne 0) { throw '更新 Container App 失败' }
}

Write-Host "[6/6] 读取访问地址..." -ForegroundColor Yellow
$fqdn = az containerapp show --name $AppName --resource-group $ResourceGroup --query 'properties.configuration.ingress.fqdn' --output tsv
if (-not $fqdn) { throw '部署完成但未能获取 FQDN，请到 Azure Portal 查看容器应用状态' }
Write-Host ''
Write-Host '================ 部署完成 ================' -ForegroundColor Green
Write-Host ("访问地址 : https://{0}/" -f $fqdn)
Write-Host ("Basic 用户: {0}" -f $GateUser)
Write-Host ("Basic 密码: {0}" -f $GatePass)
Write-Host ("镜像     : {0}" -f $image)
Write-Host ("资源组   : {0} / 区域 {1}" -f $ResourceGroup, $Location)
Write-Host '首次打开浏览器会弹出登录框，输入上面的 Basic 用户和密码。'
Write-Host '==========================================' -ForegroundColor Green
