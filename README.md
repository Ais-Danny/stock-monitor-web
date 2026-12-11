# A股监控 Web · Stock Monitor

参考本地 Tkinter 版 `StockMonitor` 的功能重写的 Web 版本。后端复用原来的数据源与业务口径，
前端用 Vue 3 + TypeScript + ECharts 重新设计，信息呈现更直观：

- **自选行情**：批量实时行情、红涨绿跌、涨跌幅/距涨停进度条、实时迷你走势、涨停/跌停整行高亮、
  梯队标记（3板 / 首板 / N天M板 / 炸）、列头排序、拖动调整顺序、CSV 导出。
- **连板梯队**：连板按高度分层、首板、炸板池；实时封单、封成比、开板 / 回封状态；
  情绪面板（涨停 / 连板 / 首板 / 最高板 / 炸板率 / 晋级率 / 首封分布）；板块热度过滤。
- **个股详情**：分时（含 VWAP 均价线、成交量、涨停/跌停/昨收参考线）、日K（MA5/10/20）、
  1分K、5分K；五档盘口（封单 / 委比 + 深度条）；最近成交（红买绿卖、百万大单星标）。
- **昨日涨停 · 今日竞价**：昨日涨停池今日表现、红绿盘、抢筹/核按钮、涨幅分布、红盘率仪表盘。
- **历史复盘**：缓存中任意交易日的只读梯队、行业过滤。
- **情绪周期**：涨停家数 / 炸板率 / 最高板 / 晋级率四维趋势图，可回看当日复盘。
- **市场异动**：全市场 5 分钟涨速榜，5 秒刷新。
- **股票搜索**：按名称/代码搜索 A 股，加入自选或直接查看详情。
- **多用户与登录**：管理员创建账号（可选普通用户 / 管理员），每用户独立自选；首次管理员 `admin / admin` 登录后强制改密；
  管理员可新增、禁用、启用、重置密码、调整角色。
- **导入同花顺自选**：自选页「导入」支持同花顺账号同步「我的自选」，也支持粘贴代码；
  预览后选择追加或覆盖。同花顺密码不保存，登录 Cookie 仅在服务端内存缓存 24 小时。
- **共享行情缓存**：服务端按活跃用户自选并集统一刷新行情，客户端只读缓存；分时/逐笔/K线/
  涨速榜/搜索也共享 TTL 缓存，多客户端不会按人数放大上游请求。
- **移动端**：自选改为卡片列表，**长按上下拖动排序、左右滑动露出删除按钮**；详情页可展开盘口/成交；全站响应式布局。

> 数据仅用于学习与研究，不构成任何投资建议。

## 界面预览

| 自选行情 | 连板梯队 |
| --- | --- |
| ![自选行情](shots/watchlist.png) | ![连板梯队](shots/ladder.png) |

| 个股详情 · 分时 | 情绪周期 |
| --- | --- |
| ![个股详情](shots/detail-minute.png) | ![情绪周期](shots/emotion.png) |

| 昨日竞价 | 历史复盘 |
| --- | --- |
| ![昨日竞价](shots/auction.png) | ![历史复盘](shots/history.png) |

| 用户管理 | 新增用户（选择角色） |
| --- | --- |
| ![用户管理](shots/admin-users.png) | ![新增用户](shots/admin-create-user.png) |

| 导入自选（同花顺账号） | 粘贴代码导入 |
| --- | --- |
| ![导入自选](shots/import-watchlist.png) | ![粘贴导入](shots/import-watchlist-paste.png) |

## 移动端

宽度 ≤720px 时自动切换为手机布局：

- **自选卡片列表**：点击卡片打开详情；**长按 420ms 后上下拖动排序**；**左右滑动露出删除按钮**。
- 排序仅在「默认顺序」下可用；改成涨幅/量比/距涨停排序后，长按会提示先恢复默认顺序。
- **手机详情页**：默认同时展示图表、五档盘口与最近成交——上方图表，下方盘口与成交左右并排，一屏可见；
  分时与日K/1分/5分都适用，也可「收起盘口」让图表全屏。头部统计、Tab、图表按手机宽度重新排版。
- 连板梯队、竞价、历史复盘、情绪趋势、涨速榜的面板标题、统计卡片、日期列表、TOP3 卡片均做了移动端重排，页面无横向溢出。
- 已用 **390×844** 与 **360×800** 移动视口 + Playwright 验证：长按拖动排序、左右滑动删除、卡片点击、盘口展开、手机搜索、全部页面无横向溢出。

| 手机 · 自选卡片 | 手机 · 长按拖动 | 手机 · 左滑删除 |
| --- | --- | --- |
| ![手机自选](shots/mobile-watchlist.png) | ![长按拖动](shots/mobile-watchlist-drag.png) | ![左滑删除](shots/mobile-watchlist-swipe.png) |

| 手机 · 个股详情（分时） | 手机 · 日K+盘口+成交 |
| --- | --- |
| ![手机详情](shots/mobile-detail.png) | ![手机日K盘口成交](shots/mobile-detail-day.png) |

### 手机访问

服务默认监听 `0.0.0.0:8000`，同一局域网内的手机可以直接访问，无需额外参数：

1. 手机与电脑连接同一个 Wi-Fi / 局域网；
2. 电脑执行 `ipconfig`，找到当前网卡的 IPv4 地址（如 `192.168.1.23`）；
3. 手机浏览器打开 `http://192.168.1.23:8000`。

Windows 防火墙需要允许 Python（或 8000 端口）入站。
服务已接入登录认证，手机首次访问需使用管理员创建的账号登录。

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.13 · FastAPI · Uvicorn · requests · SQLAlchemy 2 · Alembic · pwdlib/Argon2 · cryptography |
| 前端 | Vue 3（组合式 API）· TypeScript · Vite 6 · Pinia · Vue Router · ECharts 5 |
| 数据 | 腾讯行情 / 腾讯分时 / 腾讯逐笔 / 新浪 K 线 / 东方财富涨停池、炸板池、涨速榜、搜索 |
| 存储 | Docker 默认 MySQL 8（命名卷）· 本地/测试 SQLite（`data/stockmonitor.db`）· `cache/zt_YYYYMMDD.json` 梯队日缓存 |

平台支持 Windows / Linux / macOS。后端与前端均为跨平台实现，只有一键启动脚本区分
`.bat` 与 `.sh`；A 股缓存日期、15:05 终结判断、交易时段与顶栏时钟统一按北京时间。

## 快速开始

```bat
START.bat
```

首次运行会自动：

1. 创建 `.venv` 并安装 `requirements.txt`（清华镜像）
2. 若 `frontend/dist` 不存在，执行 `npm install` + `npm run build`
3. 执行 `alembic upgrade head`，启动并监听 `0.0.0.0:8000`（本机自动打开 `http://127.0.0.1:8000`）

首次启动会创建初始管理员 **`admin / admin`**，登录后强制修改密码。管理员可在「用户管理」页创建其他账号，
创建时明确选择「普通用户 / 管理员」角色；每个用户拥有独立自选，新用户默认只有 1 只自选
（贵州茅台 `sh600519`），其余由用户自行添加。

已经构建好前端时，也可以手动启动：

```bash
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

数据默认保存在 `data/stockmonitor.db`（已 gitignore）。通过 `DATABASE_URL` 可切换数据库。

### Linux / macOS

```bash
bash start.sh
```

首次会自动创建虚拟环境、安装依赖；如果 `frontend/dist` 不存在，还会用 npm 构建前端。

- 需要 Python 3.10+ 与 `curl`；构建前端还需要 Node.js 18+。
  Debian/Ubuntu 可执行：`sudo apt install python3-venv curl`（前端构建再装 nodejs/npm）。
- 从 Windows 拷贝整个目录也可以：脚本会忽略 Windows 的 `.venv` 并自动使用 `.venv-linux`；
  `node_modules` 可以删除，已构建的 `frontend/dist` 可直接复用。
- 脚本默认设置 `TZ=Asia/Shanghai`，与后端缓存日期、前端交易时段保持一致。
- 服务监听 `0.0.0.0:8000`；服务器防火墙需放行 8000（如 `sudo ufw allow 8000`）。
- 仅启动服务：`bash run_server.sh`；后台运行：
  `nohup bash run_server.sh > stockmonitor.log 2>&1 &`
- 中文界面若显示为方块，请安装 `fonts-noto-cjk`（浏览器端字体）。

### systemd 常驻部署（示例）

仓库内提供 `deploy/stockmonitorweb.service`，默认以 `/opt/stockmonitorweb` 为目录、监听 `18080`：

```bash
sudo mkdir -p /opt/stockmonitorweb
sudo tar -xzf stockmonitorweb.tar.gz -C /opt/stockmonitorweb   # 或直接复制项目文件
cd /opt/stockmonitorweb
sudo python3 -m venv .venv
sudo .venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
sudo mkdir -p data
sudo cp deploy/stockmonitorweb.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now stockmonitorweb.service
curl http://127.0.0.1:18080/api/health
```

- 单元已包含 `ExecStartPre=alembic upgrade head`、`--workers 1` 与 SQLite 路径；
  首次启动自动创建 `admin / admin`（登录后强制改密）。
- Debian 最小系统需先安装：`sudo apt install python3-venv curl`。
- 日志：`journalctl -u stockmonitorweb.service -f`。
- 更新代码：替换 `/opt/stockmonitorweb/backend`、`frontend/dist` 与 `migrations`，保留
  `config.json` / `cache/` / `data/`，然后 `sudo systemctl restart stockmonitorweb.service`。
- 单元默认 `User=root`；若改用普通用户，请同步调整目录写权限。
- 多 worker 会让进程内 Quote Hub 与 TTL 缓存分裂，必须保持 `--workers 1`；横向扩展需 Redis/独立 Hub。

### Docker 部署（默认 MySQL）

仓库根目录提供 `Dockerfile`、`docker-compose.yml`、`.dockerignore` 与
`deploy/docker.env.example`。Docker Compose 默认启动 **MySQL 8 + 应用**，
本地开发 / pytest 仍使用 SQLite。

前置：Docker 24+、Docker Compose v2。

```bash
# 1. 准备环境变量（.env 已被 gitignore，不要提交）
cp deploy/docker.env.example .env
# 编辑 .env，至少填入 MySQL 密码；可用 openssl rand -hex 24 生成
chmod 600 .env

# 2. 建好持久化目录
mkdir -p data cache export

# 3. 构建并启动（MySQL 健康后应用才启动）
docker compose up -d --build

docker compose ps
curl http://127.0.0.1:18080/api/health
docker compose logs -f --tail=100
```

`deploy/docker.env.example` 默认使用 DaoCloud 镜像站：

```env
NODE_IMAGE=docker.m.daocloud.io/library/node:22-alpine
PYTHON_IMAGE=docker.m.daocloud.io/library/python:3.13-slim
MYSQL_IMAGE=docker.m.daocloud.io/library/mysql:8.0
```

首次启动会自动执行 `alembic upgrade head` 并创建初始管理员 `admin / admin`，
登录后强制修改密码。

- **MySQL 持久化**：使用命名卷 `mysql_data`；`docker compose down` 保留数据，
  `docker compose down -v` 会删除数据库卷。
- **应用目录**：`./cache`（梯队日缓存）、`./export` 挂载到容器；`./data` 用于放置
  待迁移的 SQLite 文件或备份，不再作为 Docker 的数据库目录。
- **从旧 SQLite 迁移**：
  ```bash
  # 将旧库放到 ./data/legacy.db（建议先停止旧服务，或用 SQLite .backup）
  docker compose up -d mysql
  docker compose run --rm app \
    python -m backend.scripts.migrate_sqlite_to_mysql \
    --source /app/data/legacy.db
  docker compose up -d
  ```
  迁移会保留用户 ID、密码哈希、自选顺序和登录会话；如果目标库已启动过应用并
  创建了初始管理员，加 `--replace` 清空业务表后重新导入。
- **MySQL 备份**：
  ```bash
  docker compose exec -T mysql sh -c \
    'exec mysqldump --single-transaction -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' \
    > backup.sql
  ```
- **旧配置导入**：如需把旧 `config.json` 导入初始管理员，确保项目根目录存在该文件后，
  取消 `docker-compose.yml` 中 `./config.json:/app/config.json:ro` 的注释再启动；
  仅在数据库还没有用户时生效。
- **更新**：`git pull && docker compose up -d --build`；MySQL 卷与应用目录不受影响。
- **HTTPS 反向代理**：Nginx/Caddy 终止 TLS 后，把 `COOKIE_SECURE` 改为 `"1"` 并重启容器。
- **单 worker**：容器 `CMD` 固定 `--workers 1`，不要改成多 worker；进程内 Quote Hub 与
  TTL 缓存需要单进程，横向扩展需 Redis/独立 Hub。
- **同花顺导入**：容器需要能访问 `auth.10jqka.com.cn`、`upass.10jqka.com.cn`、
  `t.10jqka.com.cn`。

### 开发模式

```bash
# 终端 1：后端（8000，监听所有网卡）
.venv\Scripts\python.exe -m uvicorn backend.app:app --host 0.0.0.0 --port 8000

# 终端 2：前端（5173，/api 自动代理到 8000）
cd frontend
npm install
npm run dev
```

生产构建：

```bash
cd frontend
npm run build
```

## 目录结构

```
backend/
├── app.py                    FastAPI 工厂 / lifespan / 静态托管 / 路由注册
├── settings.py               环境变量配置（DATABASE_URL / Cookie / Hub 参数）
├── timeutil.py               北京时间与交易时段
├── validation.py             股票代码校验与归一化
├── config_store.py           旧 JSON 配置（仅保留 DEFAULT_STOCKS 作为迁移来源）
├── paths.py                  项目路径
├── db/                       SQLAlchemy 模型 / 仓储 / 连接
├── auth/                     密码哈希 / Cookie 会话 / 限流 / 认证依赖
├── api/                      auth / admin / config / market / charts / zt 路由
├── scripts/bootstrap.py       初始管理员与旧 config.json 导入
├── scripts/migrate_sqlite_to_mysql.py  SQLite → MySQL 数据迁移
└── services/
    ├── quote_hub.py           活跃用户自选并集 + 指数 + 临时需求的共享行情 Hub
    ├── cache.py               有界 TTL 缓存 + 按键单飞
    ├── stock_service.py       腾讯批量行情 + 五档盘口
    ├── zt_service.py          东财涨停池/炸板池 + 日缓存 + 情绪统计
    ├── kline_service.py       日K / 5分 / 1分（新浪主源 + 东财备源）
    ├── chart_service.py       分时（腾讯 proxy 主源 + 东财备源）
    ├── trade_service.py       最近成交（腾讯逐笔主源 + 东财备源）
    ├── ranking_service.py     全市场涨速榜
    ├── search_service.py      股票搜索（curl 主路径）
    └── ths_service.py         同花顺账号登录与「我的自选」同步
migrations/                    Alembic 迁移
tests/                         后端 pytest（认证/隔离/Hub/缓存）
frontend/
├── src/
│   ├── api/                  类型与请求封装（Cookie / 401 / 管理 API）
│   ├── stores/               auth / session / config / quotes / ladder / ui
│   ├── composables/          usePolling / useClock / useMediaQuery
│   ├── components/           表格、手机卡片列表、情绪面板、图表、盘口、逐笔、用户菜单等
│   ├── views/                登录 / 改密 / 自选 / 梯队 / 竞价 / 历史 / 情绪 / 异动 / 用户管理
│   └── utils/                格式化、交易时段、ECharts 配置
├── scripts/shots.mjs         桌面视觉验收（Playwright）
├── scripts/mobile-shots.mjs  手机手势与布局验收（390×844）
├── scripts/e2e-auth.mjs      双用户登录/改密/管理/隔离验收
└── public/favicon.svg
cache/                        历史梯队快照（运行时生成；本地已预置 27 个交易日，已 gitignore）
data/                         本地 SQLite 数据库 / Docker 迁移用 legacy.db（已 gitignore）
config.json                   旧自选配置（仅首次迁移导入，已 gitignore）
shots/                        验收截图
CHANGELOG.md                  版本日志（当前版本号保持 1.0.0）
Dockerfile                    多阶段构建（Node 前端 + Python 运行时）
docker-compose.yml            Docker 默认 MySQL + 应用
deploy/docker-entrypoint.sh   容器入口：Alembic 重试 + 降权运行
deploy/docker.env.example     Docker 环境变量示例（复制为 .env）
deploy/stockmonitorweb.service Linux systemd 示例（本地/测试 SQLite，18080）
```

## API 一览

除 `/api/health` 与登录相关接口外，所有接口都需要 Cookie 会话登录；未完成首次改密前业务接口返回
`403 password_change_required`。

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 登录，设置 HttpOnly Cookie |
| POST | `/api/auth/logout` | 退出登录 |
| GET | `/api/auth/me` | 当前用户 |
| POST | `/api/auth/change-password` | 修改密码（首登强制） |
| GET | `/api/admin/users` | 用户列表（管理员） |
| POST | `/api/admin/users` | 创建用户（管理员） |
| PATCH | `/api/admin/users/{id}` | 启用/禁用/角色（管理员） |
| POST | `/api/admin/users/{id}/reset-password` | 重置密码（管理员） |
| GET | `/api/config` | 当前用户自选配置 |
| PUT | `/api/config` | 更新刷新间隔 / 排序 / 自选 |
| POST | `/api/config/add` | 添加自选 |
| POST | `/api/config/remove` | 删除自选 |
| POST | `/api/config/reorder` | 调整顺序 |
| POST | `/api/config/import/ths` | 同花顺账号同步「我的自选」 |
| POST | `/api/config/import` | 批量导入代码（追加 / 覆盖） |
| GET | `/api/quotes?codes=...&force=` | 共享行情缓存（自选与指数自动包含，codes 为梯队/详情额外代码） |
| GET | `/api/indices` | 四大指数缓存 |
| GET | `/api/search?q=` | 股票搜索（共享 TTL 缓存） |
| GET | `/api/zt/snapshot?force=` | 连板梯队快照 + 统计 |
| GET | `/api/zt/emotion?date=` | 晋级率（昨日涨停→今日续板） |
| GET | `/api/zt/previous?date=` | 上一交易日快照（竞价页） |
| GET | `/api/zt/history/dates` | 已缓存交易日 |
| GET | `/api/zt/history/{qdate}` | 指定交易日快照 |
| GET | `/api/zt/trend` | 情绪周期序列 |
| GET | `/api/minute?code=` | 分时（共享 TTL 缓存） |
| GET | `/api/kline?code=&period=&limit=` | 日K / 1分 / 5分（共享 TTL 缓存） |
| GET | `/api/trades?code=&limit=` | 最近成交（共享 TTL 缓存） |
| GET | `/api/ranking?limit=` | 涨速榜（共享 TTL 缓存） |
| GET | `/api/health` | 健康检查（公开，不返回用户数据） |

## 关键实现说明

### 多用户与登录

- 初始管理员 `admin / admin`，登录后强制修改密码；管理员创建其他账号并选择「普通用户 / 管理员」角色，
  普通用户不开放注册。
- HttpOnly Cookie 会话，数据库只保存 token 的 SHA-256；密码使用 Argon2；登录失败按 IP+用户名限流。
- 每个用户有独立的 `watchlist_items` 与 `user_preferences`；旧 `config.json` 在首次初始化时导入管理员。
- 管理员可新增、禁用/启用、重置密码，并可在用户列表中「设为管理员 / 设为普通用户」；
  禁用或重置会立即回收该用户的会话。
- 前端有 `/login`、`/change-password`、`/admin/users` 路由与全局 401 处理。

### 导入同花顺自选

- 自选页点击「导入」，可选择「同花顺账号」或「粘贴代码」。
- 同花顺账号同步调用其移动端登录与「我的自选」接口（`auth.10jqka.com.cn` /
  `upass.10jqka.com.cn` / `t.10jqka.com.cn`），拉取当前账号的自选代码；
  自定义分组暂不支持。
- 同花顺密码只用于当次登录，不写入数据库、不记录日志；登录 Cookie 仅在服务端内存缓存
  24 小时，服务重启后需重新登录。同步接口有频率限制。
- 同花顺接口非官方公开接口，可能变更或触发验证码/风控；失败时可切换到「粘贴代码」，
  支持 `600519`、`sh600519`、`600519.SH`、`600519.SS`，逗号/空格/换行分隔。
- 导入前可预览代码数量与列表，并选择「追加到现有自选」或「覆盖现有自选」。

### 数据库（Docker 默认 MySQL）

- Docker Compose 默认启动 MySQL 8，`DATABASE_URL` 形如
  `mysql+pymysql://user:pass@mysql:3306/stockmonitor?charset=utf8mb4`；
  `requirements.txt` 已包含 `pymysql`。
- 本地开发与 pytest 继续使用 SQLite（`DATABASE_URL=sqlite:///./data/stockmonitor.db`），
  不依赖 MySQL。
- MySQL 连接启用 `pool_pre_ping`、`pool_recycle=3600`；字符集固定 `utf8mb4`。
- 从旧 SQLite 迁移使用
  `python -m backend.scripts.migrate_sqlite_to_mysql --source /app/data/legacy.db`，
  保留用户 ID、密码哈希、自选顺序和登录会话。
- 对空库执行 `alembic upgrade head` 即可建表；Docker 入口脚本会自动执行迁移。
- SQLite 启用 WAL、`busy_timeout=15s`；systemd / 本地启动脚本自动执行迁移。

### 服务端 Quote Hub 与共享缓存

- 登录用户每次请求只更新内存活跃时间；登录/首次请求时从数据库加载自选并注册。
- 后台线程每 2 秒（交易时段）/30 秒（休市）合并：
  所有活跃用户自选 + 四大指数 + 梯队/详情临时需求，按 60 只/批请求腾讯一次。
- `/api/quotes` 只读缓存；请求的额外代码登记为 30 秒临时需求。缓存缺失/过期时由一个
  leader 单飞刷新，其他并发请求等待并复用；手动 `force` 在 1 秒内合并，多个客户端不会各打一次上游。
- 响应带 `X-Cache: HIT/MISS/STALE`、`age_ms`、`stale`、`missing`，便于确认缓存状态。
- 分时、逐笔、K 线、涨速榜、搜索使用有界 `TTLCache` + 按 key 单飞；缓存 key 不含用户标识，
  市场数据可安全共享。建议 TTL：分时/逐笔 3s，K线 30-60s，涨速榜 5s，搜索 60-300s。
- 进程内 Hub/TTL 缓存要求 **单 worker**；多 worker 需 Redis/独立 Hub 进程。

### 涨停池的三个坑

与参考项目一致，改 `zt_service.py` 前务必注意：

1. 非交易日返回 `data={"tc":0,...,"pool":[]}`，不是 `data:null`；
2. `data.qdate` 恒等于服务端最新交易日，数据归属日必须用请求参数 `date`；
3. 越界日期会静默返回最新交易日数据，判空只能看 `tc/pool`。

另外：`p/ztp` 是千分之一元；`fbt/lbt` 是 `92500` 这样的整数；炸板池没有 `lbc`；
首板 `lbc=1` 但 `zttj.ct>1` 时必须显示「N天M板」。

### 缓存规则

`cache/zt_{探测日}.json`：历史交易日缓存可直接复用；盘中抓的当日数据会在下次重新拉取；
15:05 之后抓的当日数据视为已终结，当天不再联网。

### 逐笔数据源

参考项目使用东财 `push2.eastmoney.com/api/qt/stock/details/get`，但本机网络对该域名的连接会被
RST（`RemoteDisconnected`）。因此 Web 版把**腾讯逐笔分页接口**作为主源，并缓存每只股票的
“最后一页”页号，盘中每次只多探测一页；东财接口保留为备源。首次打开某只股票约 0.5 秒完成页定位，
之后通常 40ms 左右返回。

### 搜索必须用 curl

同一个搜索 URL、同一个 UA，`curl` 能拿到新版 `QuotationCodeTable` JSON，而 `requests`
会稳定拿到 2023 年的旧 JSONP 缓存。因此 `search_service.py` 主路径用 `subprocess` 调 curl，
失败才回退 requests。

### 时区

- 后端 `zt_service.py` 使用 `Asia/Shanghai`（无 IANA tzdata 时回退固定 UTC+8）生成
  `fetched_for` 缓存日期、`fetched_at` 与 15:05 终结判断，Linux 服务器用 UTC 也不会错位。
- 前端交易时段、轮询降频、顶栏时钟固定按北京时间计算，海外浏览器访问也会得到正确的
  A 股盘中/休市判断。
- `start.sh` / `run_server.sh` 会默认导出 `TZ=Asia/Shanghai`。

### 图表

- 分时：价格线 + 成交量 + VWAP 均价线 + 昨收/涨停/跌停参考线，最新价虚线跟随。
- 日K：蜡烛 + MA5/10/20 + 成交量 + dataZoom；自动补今日未完成蜡烛；均线在完整序列上计算后再切片。
- 5分：跨交易日自动插入空槽，避免把隔夜跳空画成连续蜡烛；横轴跨日时显示 `MM-DD HH:MM`。
- 行情每 2 秒更新会重建图表 option，`BaseChart` 会在重绘前保存并恢复用户的 dataZoom 窗口。

## 验收

后端使用 pytest（临时 SQLite + mock 上游），前端使用 Playwright。

```bash
# 后端测试：认证 / 权限 / 用户隔离 / Quote Hub 单飞 / TTL 缓存
.venv\Scripts\python.exe -m pytest -q tests

# 数据层自测
.venv\Scripts\python.exe -m backend.services.zt_service
.venv\Scripts\python.exe -m backend.services.zt_service --force

# 双用户登录 / 强制改密 / 管理员 / 自选隔离（需要独立测试服务）
cd frontend
E2E_BASE=http://127.0.0.1:8001 node scripts/e2e-auth.mjs

# 视觉验收（先启动服务；脚本会自动登录）
SM_USERNAME=admin SM_PASSWORD=admin SM_NEW_PASSWORD=admin12345 node scripts/shots.mjs
SM_USERNAME=admin SM_PASSWORD=admin12345 node scripts/mobile-shots.mjs
```

- 视觉脚本使用新的登录页面；首次 `admin/admin` 会自动改密为 `SM_NEW_PASSWORD`，请只在测试库上使用。
- `scripts/shots.mjs` 与 `scripts/mobile-shots.mjs` 默认按平台寻找 Chrome；如位置不同设置 `CHROME_PATH`。
- 截图输出至 `../shots/`。

验收覆盖：登录/强制改密/管理员创建用户、双用户自选隔离、Hub 并发单飞、TTL 缓存、自选 36 行、
梯队 56 行、个股详情四个 Tab、竞价 108 行、历史 27 个交易日、情绪趋势 Canvas、涨速榜 60 行、
搜索弹窗；手机端长按拖动排序、左右滑动删除、图表/盘口/成交同屏、盘口收起。

## 已知限制

- 东财历史数据约保留一个月；更早日期会返回空。
- 腾讯 / 东财接口为公开网页接口，可能因网络环境、限流或接口调整而失败；失败时界面保留旧数据。
- 逐笔为 3 秒快照级聚合，不是 Level-2 逐笔。
- 指数没有五档与涨跌停，详情页会自动隐藏右侧盘口。
- 默认管理员为 `admin / admin`，首次登录强制改密；HTTP 局域网传输下 Cookie 未启用 Secure，
  建议仅可信网络使用，后续可加 HTTPS 反向代理并设置 `COOKIE_SECURE=1`。
- Quote Hub 与 TTL 缓存均在单进程内，**必须保持单 worker**；多 worker 需迁移到 Redis/独立 Hub。
- 账号由管理员创建，不开放自助注册；管理员重置密码后用户需重新登录并改密。
