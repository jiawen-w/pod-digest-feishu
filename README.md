# pod-digest-feishu · 小宇宙 + YouTube 播客每日自动追踪与飞书推送

自动监控你关注的小宇宙播客和 YouTube 科技访谈频道：每天检测新更单集，抓取简介/字幕，调用任意 OpenAI 兼容模型提炼「半手观点、核心论据与反直觉金句」，归档成每日 Markdown 笔记，并通过飞书机器人 Webhook 推送卡片到你的群或个人工作台。

## 核心特点

- **双平台统一监控**：支持小宇宙播客主页链接与 YouTube 频道 RSS（`channel_id`）
- **断点与防重**：本地 `state.json` 记录已推送单集 ID，绝不重复轰炸
- **去 AI 味提炼模板**：聚焦嘉宾原话、具体数字与反常识判断，拒绝空洞套话
- **零服务器运行**：内置 GitHub Actions 定时工作流，配好 Secrets 即可每天自动跑

## 快速开始

```bash
git clone https://github.com/jiawen-w/pod-digest-feishu.git
cd pod-digest-feishu
python3 -m pip install -r requirements.txt
cp channels.example.json channels.json
```

通过环境变量配置密钥（切勿写入代码或提交到仓库）：

```bash
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_API_KEY="sk-..."
export LLM_MODEL="gpt-4.1-mini"
export FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/..."

# 干跑验证（不调 LLM、不发飞书）
python3 -m pod_digest --config channels.json --dry-run

# 正式运行
python3 -m pod_digest --config channels.json
```

## License

MIT
