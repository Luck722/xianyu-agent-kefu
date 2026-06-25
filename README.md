# 闲鱼智能客服 · Xianyu Smart 2.0

基于 **Playwright RPA + Coze AI + MySQL + FastAPI** 的闲鱼女装店铺智能客服系统，含 Web 数据看板。

## 在线演示

**看板 Demo**

> https://YOUR_USERNAME.github.io/xianyu-agent-kefu/

部署后把 `YOUR_USERNAME` 和仓库名改成你的 GitHub 地址，写进简历即可点击访问。

演示包含：数据看板、女装对话记录、15 个商品管理（静态示例数据）。

## 功能概览

| 模块 | 说明 |
|------|------|
| RPA 自动回复 | Playwright 监控闲鱼 IM，自动识别买家消息 |
| Coze AI | 接入扣子 Bot，结合商品信息自动回复 |
| Web 控制台 | 看板指标、对话记录、商品 CRUD、RPA 启停 |
| MySQL | 商品、会话、对话历史、服务指标 |

## 技术栈

- Python 3.10+ · Playwright · FastAPI · PyMySQL
- Vue 3 · Element Plus · ECharts
- Coze API

## 本地运行（完整版）

### 1. 安装依赖

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. 配置环境变量

```bash
copy .env.example .env
# 编辑 .env，填入 Coze Token、Bot ID、MySQL 密码
```

### 3. 初始化演示数据（可选）

```bash
python seed_women_shop.py
```

### 4. 启动 Web 控制台

```bash
python -m web.app
# 或双击 start_web.bat
```

浏览器打开 http://localhost:8080

### 5. 启动 RPA（可选）

```bash
python main.py
# 或在 Web 控制台点击「启动 RPA」
```

## 发布 GitHub Pages 看板

1. 在 GitHub 新建仓库（如 `xianyu-agent-kefu`）
2. 推送代码（**不要**提交 `.env`、`browser_data/`）
3. 修改 `docs/index.html` 顶栏里的 GitHub 链接为你的仓库地址
4. 仓库 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**
5. push 到 `main` 分支后自动部署，约 1–2 分钟生效

## 简历写法示例

> **闲鱼智能客服系统** | Python / FastAPI / Vue / Playwright / Coze  
> 为女装闲鱼店铺开发 RPA 自动客服，集成 Coze AI 与 MySQL 商品库，实现消息监控、智能回复与 Web 看板。  
> 在线 Demo：https://YOUR_USERNAME.github.io/xianyu-agent-kefu/

## 项目结构

```
├── main.py              # RPA 主程序
├── message_handler.py   # 消息处理 + Coze 调用
├── xianyu_browser.py    # 浏览器自动化
├── db_manager.py        # 数据库
├── web/                 # FastAPI Web 控制台
├── docs/                # GitHub Pages 静态看板演示
├── seed_women_shop.py   # 女装演示数据
└── .env.example         # 配置模板
```

## 注意事项

- `.env` 含 API Token，**切勿提交到 GitHub**
- `browser_data/` 含登录 Cookie，**切勿提交**
- GitHub Pages 仅展示前端看板；RPA 与 AI 需本地运行

## License

See [LICENSE](LICENSE).
