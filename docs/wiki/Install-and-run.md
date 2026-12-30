# 安装与运行

Windows 11 / Python 3.13 已完成本机验证。首次安装需要联网；依赖和 Chromium 准备完成后可以离线生成图像。下载源码 ZIP，解压并在含 pyproject.toml 的目录运行：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m analyzer example --out my-strategy.json
```

编辑 JSON 的简繁标题和配置。样例用 `guide.profile.activity` 作为图上标题，`guide.overview` 和 `guide.blocks` 控制格式 1 的摘要与卡片，再运行：

```powershell
.\.venv\Scripts\python.exe -m analyzer validate my-strategy.json
.\.venv\Scripts\python.exe -m analyzer render my-strategy.json --out detailed
```

项目外运行时使用虚拟环境 Python 的绝对路径；无需把作者机器路径写入自己的文件。完整流程见 [README](https://github.com/Xinfei-Li/poe2-strategy-analyzer/blob/main/README.md)。[回到主页](https://github.com/Xinfei-Li/poe2-strategy-analyzer/wiki/Home)
