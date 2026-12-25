<div align="center">
  <img src="docs/assets/icon.png" alt="安全培训 · 学习控制台图标" width="104" />
  <h1>安全培训 · 学习控制台</h1>
  <p><strong>把安全培训的进度，装进一个清晰的界面。</strong></p>
  <p>专为安全生产教育培训平台打造的本地学习控制台：任务总览 · 课件级进度 · 三种学习模式 · 实时日志与回查。</p>

  <p>
    <a href="https://mangodong.github.io/sxj-study-console/"><img alt="项目主页" src="https://img.shields.io/badge/主页-GitHub%20Pages-0ea5e9?style=flat-square&logo=githubpages&logoColor=white" /></a>
    <a href="../../releases"><img alt="Version" src="https://img.shields.io/badge/version-v1.1.1-2563eb?style=flat-square" /></a>
    <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%2F%2011%20x64-0d9488?style=flat-square" />
    <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" />
    <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-059669?style=flat-square" /></a>
  </p>

  <p>
    <a href="https://mangodong.github.io/sxj-study-console/"><strong>🌐 在线主页</strong></a>
    &nbsp;·&nbsp;
    <a href="docs/downloads/SxjStudyConsole.exe"><strong>⬇️ 下载 EXE</strong></a>
    &nbsp;·&nbsp;
    <a href="https://mangodong.github.io/sxj-study-console/#modes"><strong>🎛️ 三种模式</strong></a>
    &nbsp;·&nbsp;
    <a href="../../issues"><strong>🐞 问题反馈</strong></a>
  </p>
</div>

![学习控制台主界面](docs/assets/screenshot-dashboard.png)

> **说明**：截图使用演示身份与演示课程名；实际界面展示的是当前登录账号的真实任务与进度。本项目为非官方开源工具，与培训平台及其运营单位无隶属关系，仅供学习、研究与个人已授权账号的进度管理使用。

## ✨ 功能特性

- **任务一屏总览**：进行中任务、待学课件、已完成数量、待学时长实时统计；进行中 / 全部任务一键切换。
- **课件级精细进度**：逐门课程列出每个课件的总时长、已学时长、完成百分比与状态；支持只勾选其中几门课处理。
- **三种学习模式**：
  | 模式 | 特点 | 适用场景 |
  |---|---|---|
  | ⚡ 直接模式 | 一次报满，约 2 次请求 / 课件，几秒完成 | 想尽快完成，当前任务无随机弹题 |
  | 📈 快速渐进 | 按每片时长累计上报，可自定义片间隔 | 想留下中间学习记录但不想等完整时长 |
  | ⏱️ 拟真渐进 | 按片累计上报，每片按真实观看秒数等待 | 最接近正常播放节奏 |
- **执行前估算与预览**：实时估算几个课件、几次请求、多少片、预计耗时；\`预览计划\` 只读 dry-run，不向服务器写任何数据。
- **真实执行，二次确认**：确认弹窗列出任务、范围、模式、预计执行；后台线程工作，进度条 / 当前课件 / 成功失败计数 / 彩色实时日志同步更新，可随时停止。
- **服务端回查**：每个课件上报后自动回查 \`studySecond\` 与 \`finishCourseWare\`，并把结果写入日志。
- **强制重报**：已完成课件默认跳过；勾选后可补记学时点（接口幂等，已实测）。
- **本地优先**：只监听 \`127.0.0.1\`，不向任何第三方上传数据；账号密码仅用于向平台换取登录态，不落盘不进日志，token 只保存在本机 \`.token\`。
- **两种形态**：单文件免安装 EXE；或纯 Python 标准库源码直接运行（无需 pip install）。

## 📦 下载与安装

### 方式一：单文件 EXE（推荐，免装 Python）

前往项目主页或直接下载：[docs/downloads/SxjStudyConsole.exe](docs/downloads/SxjStudyConsole.exe)

| 项目 | 值 |
|---|---|
| 版本 | **v1.1.1** |
| 运行平台 | Windows 10 / 11 x64 |
| 文件大小 | 11,319,193 字节（约 10.8 MB） |
| 运行环境 | 免安装 Python，单文件绿色版 |
| SHA-256 | \`304bbfcf0ca848285a27f40c67fb78753e31d0e792bde55e5bc5f5de350b0e2a\` |

1. 下载 \`SxjStudyConsole.exe\` 到任意可写目录，双击运行；
2. 弹出小型深色控制窗口，自动打开默认浏览器进入 \`http://127.0.0.1:8787/\`；
3. 使用培训平台账号密码登录，选择任务与课程，先点「预览计划」，再点「开始学习」；
4. 关闭浏览器不影响服务；需要完全退出时点控制窗口「退出服务」或关闭小窗口。

**EXE 行为细节**

- 登录态保存在 exe 同级目录的 \`.token\`，日志在 \`logs/\`；EXE 文件本身不含任何账号、密码、token 或日志，复制到别的电脑首次需登录一次。
- 已在运行时再次双击会直接打开已有控制台；若 8787 被其他程序占用，默认顺延尝试 8788–8806。
- 可选参数：\`--port 9000\` 指定端口；\`--no-browser\` 不自动开浏览器；\`--no-window\` 不显示控制小窗口。
- EXE 未做商业代码签名，个别电脑首次运行可能弹 Windows SmartScreen「未知发布者」，点「更多信息 → 仍要运行」即可。若单位禁用未知 EXE，请用下面的源码方式。
- 登录界面会将平台返回的 \`code=1402\` 转成中文提示「账号或密码错误，请检查手机号（账号）和密码是否正确。」；\`code=1407\` 提示密码过期。错误来自平台登录接口本身。

### 方式二：Python 源码运行

需要 **Python 3.10+**（开发和实测环境为 3.12），只使用标准库，不需要安装任何第三方包。

\`\`\`powershell
git clone https://github.com/MangoDong/sxj-study-console.git
cd sxj-study-console

# 启动图形界面（默认 http://127.0.0.1:8787/，自动打开浏览器）
python sxj_gui.py

# 指定端口 / 不自动开浏览器
python sxj_gui.py --port 9000
python sxj_gui.py --no-browser
\`\`\`

Windows 也可以直接双击 \`启动学习控制台.bat\`：存在 \`dist\SxjStudyConsole.exe\` 时优先启动 EXE，否则回退到 \`python sxj_gui.py\`。

## 🖥️ 界面预览

| 登录界面 | 实时执行与回查 |
|---|---|
| ![登录界面](docs/assets/screenshot-login.png) | 见下方「界面实测」说明 |

界面为单文件 \`webui.html\`（原生 HTML/CSS/JS，无外部 CDN、无框架、无第三方字体），由本地 \`sxj_gui.py\` 提供 HTTP 服务与 API。

### 界面实测记录（2026-12-25）

- **无头 Chrome DevTools Protocol 真实交互回归**：登录态恢复、三种模式切换、勾选课程、强制重报、预览计划、确认提交、实时日志、进度自动刷新全部通过，控制台 **0 个 JS 异常、0 个 console error**。
- **预览计划**：后台 dry-run 完成，状态「预览完成」，生成逐课件计划日志，未向服务器写数据。
- **真实执行（幂等强制重报）**：实际调用 \`addRecord\` 与 \`overtCourseWarePoint\` 返回成功，回查 \`studySecond=1283 / finishCourseWare=1\`，界面显示「任务完成 · 成功 1 · 失败 0」。
- **全新未完成课件实测**：用未学习过的测试账号，5 个课件从 \`studySecond=0, finishCourseWare=0\` 直接模式一次报满全部成功，任务完成状态由「未完成」变为「完成」。
- **EXE 实测**：最终 v1.1.1 在默认 8787 启动，控制窗口标题正确；通过 EXE 的 \`/api/login\` 登录成功；\`/api/study\` 预览与真实强制重报均成功；关闭控制窗口后进程退出、端口释放。

> 不同账号/任务的实际完成情况以平台服务端返回为准；若部分课件开启随机弹题或新增风控，纯接口模式可能无法处理，请以实际回查结果为准。

## 🚀 使用技巧

- **想最快完成**：保持默认「直接模式」+ 勾选待学课程，先预览确认列表，再点开始学习。
- **想更接近正常观看记录**：选择「拟真渐进」，每片 180 秒按真实秒数等待，总耗时约等于剩余视频时长；或「快速渐进」自定义间隔。
- **只处理部分课程**：在中间课程列表取消勾选不需要的课程，右侧范围与预计请求数同步更新。
- **已完成但学时点未记上？** 勾选「强制重报已完成课件」，范围文案会显示「含强制重报 N 个」。
- **运行中**：可点右侧「停止任务」，已成功提交的进度不会回滚；停止后界面会重新拉取真实进度。

## 🧱 项目结构

\`\`\`text
sxj-study-console/
├─ sxj_brush.py              # 核心：登录/任务/课件/上报/回查，命令行入口
├─ sxj_gui.py                # 本地 HTTP 服务 + 后台任务 + EXE 控制小窗口
├─ webui.html                # 单文件前端（HTML/CSS/JS，无外部依赖）
├─ app.ico                   # 应用图标
├─ 启动学习控制台.bat         # Windows 启动器（优先 EXE）
├─ dist/SxjStudyConsole.exe  # 已打包单文件 EXE（v1.1.1）
├─ docs/                     # GitHub Pages 官网（纯静态，可直接绑定自定义域名）
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js
│  ├─ favicon.ico
│  ├─ robots.txt / sitemap.xml
│  ├─ assets/                # 图标、脱敏后的产品截图
│  └─ downloads/             # 官网下载的 EXE（与 dist 同一二进制）
├─ scripts/set_domain.py     # 一行命令写入 CNAME 并同步 canonical / OG / sitemap
├─ .github/workflows/build-windows.yml  # 手动或打 tag 自动构建 EXE
└─ .gitignore
\`\`\`

## 🔐 安全与隐私

- 本仓库**不包含**任何真实账号密码、token、Cookie、抓包记录或日志；截图中的姓名、部门、课程名与任务 ID 均已替换为演示数据。
- 运行时密码仅存在内存中用于登录请求；日志只记录事件类型、任务/课程/课件 ID、秒数与接口结果。
- 登录态 \`.token\`、运行日志 \`logs/\` 已被 \`.gitignore\` 排除；请勿手动提交或分享这些文件。
- 本地服务仅绑定 \`127.0.0.1\`，接口没有对外暴露。不要把端口转发到公网或局域网。
- 请只在你本人已获授权的账号上使用，并遵守所在单位与培训平台的使用规定。

## 🛠️ 从源码构建 EXE

\`\`\`powershell
python -m pip install pyinstaller==6.21.0 pillow
python -m PyInstaller --noconfirm --clean --onefile --windowed \`
  --name SxjStudyConsole --icon app.ico \`
  --add-data "webui.html;." --add-data "app.ico;." \`
  --distpath dist --workpath build --specpath build sxj_gui.py
\`\`\`

- \`Pillow\` 仅用于生成 \`app.ico\`，运行时不需要；打包后的 EXE 也不需要目标机器安装 Python 或任何依赖。
- 修改代码后可在仓库 Actions 页手动运行 **Build Windows EXE** 工作流，或推送 \`v*\` 标签自动构建并附加到 Release。

## 🌐 官网与自定义域名

- 项目官网位于 [\`docs/\`](docs/)，是纯静态站点（无后端、无追踪脚本、无外部 CDN），可直接由 GitHub Pages 托管：
  - 默认地址：<https://mangodong.github.io/sxj-study-console/>
  - 仓库 **Settings → Pages**：Source 选择 \`Deploy from a branch\`，Branch 选择 \`main\` / \`docs\` 即可。
- **绑定自己的域名**：先让域名解析到 GitHub Pages（根域名添加 4 条 A 记录到 \`185.199.108.153 / 109.153 / 110.153 / 111.153\`，或子域名 CNAME 到 \`mangodong.github.io\`），然后一条命令写入 CNAME 并同步全站元数据：

\`\`\`powershell
python scripts/set_domain.py study.example.com
git add docs/CNAME docs/index.html docs/robots.txt docs/sitemap.xml README.md
git commit -m "chore: bind custom domain"
git push
\`\`\`

  再到仓库 **Settings → Pages → Custom domain** 填同一个域名并保存，等待 DNS 检查通过后勾选 **Enforce HTTPS**。

> GitHub Pages 只能托管静态介绍与下载页；由于跨域与本地登录态限制，实际提交学习进度请下载 EXE / 源码在本机运行。

## 🐳 Docker 与 Azure 部署

### 容器化运行

仓库根目录提供 [Dockerfile](Dockerfile)，镜像基于 `python:3.12-slim`，以非 root 用户运行，只包含 `sxj_gui.py`、`sxj_brush.py`、`webui.html`、`app.ico`，不包含 token/日志/EXE。

```bash
docker build -t sxj-study-console:v1.1.1 .
docker run -d --name sxj-study-console -p 8787:8787 \
  -e SXJ_GATE_USER=sxjadmin -e SXJ_GATE_PASS=请换成强密码 \
  -v sxj_data:/data sxj-study-console:v1.1.1
```

- 默认监听容器内 `0.0.0.0:8787`（`PORT`、`SXJ_HOST` 可覆盖）。
- `SXJ_GATE_USER` + `SXJ_GATE_PASS`：启用 HTTP Basic Auth，保护整个界面与 API（仅 `/healthz` 免认证，供容器探针使用）。公网部署务必设置。
- `SXJ_DATA_DIR=/data`：登录态 `.token` 与日志 `logs/` 的存放目录，可挂载持久卷；不挂载时随容器重建失效，重新登录即可。
- `/healthz` 返回 `200 ok`，Dockerfile 已配置 `HEALTHCHECK`。
- 所有访问者共享容器内同一个平台登录态，适合单人实例；多人使用请各自本地运行或拆分实例。

### Azure Container Apps

提供的 [scripts/deploy_azure.ps1](scripts/deploy_azure.ps1) 会创建资源组、Azure Container Registry、Container Apps 环境与容器应用，并以 secrets 注入 Basic Auth 凭据。

- **镜像构建**：`az acr build`（ACR Tasks）在 Azure for Students 订阅上会返回 `TasksOperationsNotAllowed`。因此仓库提供 [.github/workflows/docker-publish.yml](.github/workflows/docker-publish.yml)，由 GitHub Actions 构建 `linux/amd64` 镜像并推送到 ACR；需要在仓库 Actions secrets 中配置 `ACR_USERNAME`、`ACR_PASSWORD`。
- 镜像推送成功后执行：

```powershell
az login
.\scripts\deploy_azure.ps1 -ResourceGroup sxj-study-console-rg -Location eastasia `
  -AcrName <你的ACR名> -AcrResourceGroup sxj-study-console-rg `
  -AppName sxj-study-console -ImageRepository sxj-study-console -SkipBuild
```

- 部署成功后脚本输出 `https://<随机前缀>.<区域>.azurecontainerapps.io/`、Basic 用户名与密码；Azure 自动提供 HTTPS 证书。
- **区域与网络注意**：本项目目标培训平台仅在中国大陆网络可达（实测从 Azure 全球版 East Asia、Japan East 容器出站访问 `www.sxjkaqjypx.com:88` 均连接超时，而本机国内网络正常）。如需部署在 Azure 中国区（由 21Vianet 运营的 `AzureChinaCloud`），必须使用单独的 Azure 中国区账号与订阅；Azure 全球版账号（包括 Azure for Students）无法选择中国北部/东部区域。若仅部署海外区域，界面可以打开，但登录/学习进度请求可能因平台侧网络限制而超时。
- 部署到海外区域会产生 ACR Basic、Container Apps 等少量费用；测试后可用 `az group delete -n <资源组> --yes` 删除。

## ❓ FAQ

<details>
<summary><strong>账号密码会被上传到项目作者的服务器吗？</strong></summary>
<p>不会。官网是纯静态页；本地控制台只在你电脑上运行，账号密码仅用于向培训平台官方登录接口换取登录态，不落盘、不写入日志，登录态仅保存在本机 <code>.token</code>。</p>
</details>

<details>
<summary><strong>三种模式怎么选？</strong></summary>
<p>直接模式最快，一次报满；快速渐进按片上报、短暂等待；拟真渐进按真实观看秒数等待，最接近正常播放。可在官网“三种模式”区域互动预览。</p>
</details>

<details>
<summary><strong>为什么强制重报是安全的？</strong></summary>
<p>它只是对已完成的课件再次提交相同的满时长与 finish=1，并再次上报学时点；已实测多次调用返回成功且进度不倒退。</p>
</details>

<details>
<summary><strong>支持哪些平台？</strong></summary>
<p>EXE 仅支持 Windows 10 / 11 x64；源码运行需 Python 3.10+，当前只在 Windows 上测试过。</p>
</details>

## 📄 License

[MIT](LICENSE) © 2026 MangoDong

<p align="center"><sub>如果这个工具对你有帮助，欢迎在 GitHub 点一个 ⭐ Star</sub></p>
