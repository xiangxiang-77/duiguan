# 对观

知乎黑客松 S3 · 湾区共创季作品原型。赛道：**AI × 知识与探索**。

对观是一个观点对照工作台：把知乎社区里互相冲突的说法分成几种立场，再和全网来源并排放在一起，而不是让模型合成一句「都可以」。

打开页面后会先展示一道演示问题的完整对照板。不配置密钥也能走完主流程。演示材料由项目编写，页面会标明「演示样本」，它们不是知乎实时检索结果。

## 现在就能运行

### Windows（命令提示符或 PowerShell）

在项目目录（例如 `D:\对观`）执行：

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8787
```

若 `python` 不可用，可改用 `py -3`。浏览器打开 http://127.0.0.1:8787 ，点任一演示问题即可走完对照流程。

可选：将 `.env.example` 复制为 `.env` 并填写 `ZHIHU_ACCESS_SECRET`。程序启动时会自动读取 `.env`，不必在终端里手动设置环境变量。不要把 `.env` 发给别人，也不要放进截图或压缩包。

### macOS / Linux

在项目目录执行：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8787
```

浏览器打开 http://127.0.0.1:8787 。不配置密钥也能完整演示。

同样可以将 `.env.example` 复制为 `.env` 后启动，服务会自动读取其中的环境变量。

## 接入知乎开放平台（可选，建议提交前完成）

1. 打开 https://developer.zhihu.com/profile 登录并申请 Access Secret。
2. 复制 `.env.example` 为 `.env`，填写 `ZHIHU_ACCESS_SECRET`。不要把密钥写入前端、截图或仓库。
3. 重新启动服务。Windows 示例：

```bat
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8787
```

macOS / Linux 示例：

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8787
```

配置后，「开始对照」会对任意问题调用官方知乎搜索和全网搜索，页面也可展示热榜议题。若将 `ZHIHU_USE_ZHIDA=1`，可用直答接口辅助润色简报，这会额外消耗直答额度。

官方能力说明见 https://developer.zhihu.com 与赛事发放的 zhihu-cli 文档。调用须带 `Authorization: Bearer` 与秒级 `X-Request-Timestamp`，并遵守频次限制，禁止批量爬取。

## 公网演示

提交需要一条公网可访问的 HTTPS 链接。本仓库尚未绑定已上线的公网地址，不要把 `127.0.0.1` 当作提交链接。推荐用 Render 免费 Web Service 部署，步骤见 `docs/公网部署.md`。密钥只能写在托管平台的环境变量里。

## 目录

- `app/` 服务端：检索、归纳、接口
- `static/` 前端页面
- `data/fixtures/` 原创演示样本（不是抓取的知乎原文）
- `docs/产品说明计划书.md` 提交用计划书
- `docs/演示脚本.md` 录屏与路演步骤
- `docs/提交清单与剩余工作.md`
- `docs/公网部署.md` 公网 Demo 部署步骤
- `Dockerfile` / `render.yaml` 部署辅助文件

队伍名：收心。公开材料不出现队员实名，除非提交表或决赛签到明确要求。
