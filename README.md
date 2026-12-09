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

## 移动端

宽度 ≤720px 时自动切换为手机布局：

- **自选卡片列表**：点击卡片打开详情；**长按 420ms 后上下拖动排序**；**左右滑动露出删除按钮**。
- 排序仅在「默认顺序」下可用；改成涨幅/量比/距涨停排序后，长按会提示先恢复默认顺序。
- **手机详情页**：分时图下方新增「盘口」按钮，可展开五档盘口与最近成交；头部统计、Tab、图表按手机宽度重新排版。
- 连板梯队、竞价、历史复盘、情绪趋势、涨速榜的面板标题、统计卡片、日期列表、TOP3 卡片均做了移动端重排，页面无横向溢出。
- 已用 **390×844** 与 **360×800** 移动视口 + Playwright 验证：长按拖动排序、左右滑动删除、卡片点击、盘口展开、手机搜索、全部页面无横向溢出。

| 手机 · 自选卡片 | 手机 · 长按拖动 | 手机 · 左滑删除 |
| --- | --- | --- |
| ![手机自选](shots/mobile-watchlist.png) | ![长按拖动](shots/mobile-watchlist-drag.png) | ![左滑删除](shots/mobile-watchlist-swipe.png) |

| 手机 · 个股详情 | 手机 · 展开盘口 |
| --- | --- |
| ![手机详情](shots/mobile-detail.png) | ![手机盘口](shots/mobile-detail-side.png) |

### 手机访问

服务默认监听 `0.0.0.0:8000`，同一局域网内的手机可以直接访问，无需额外参数：

1. 手机与电脑连接同一个 Wi-Fi / 局域网；
2. 电脑执行 `ipconfig`，找到当前网卡的 IPv4 地址（如 `192.168.1.23`）；
3. 手机浏览器打开 `http://192.168.1.23:8000`。

Windows 防火墙需要允许 Python（或 8000 端口）入站。服务没有登录鉴权，
请只在可信局域网中使用；如需恢复仅本机访问，可手动用 `--host 127.0.0.1` 启动。

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.13 · FastAPI · Uvicorn · requests |
| 前端 | Vue 3（组合式 API）· TypeScript · Vite 6 · Pinia · Vue Router · ECharts 5 |
| 数据 | 腾讯行情 / 腾讯分时 / 腾讯逐笔 / 新浪 K 线 / 东方财富涨停池、炸板池、涨速榜、搜索 |
| 存储 | `config.json` 自选配置 · `cache/zt_YYYYMMDD.json` 梯队日缓存 |

平台支持 Windows / Linux / macOS。后端与前端均为跨平台实现，只有一键启动脚本区分
`.bat` 与 `.sh`；A 股缓存日期、15:05 终结判断、交易时段与顶栏时钟统一按北京时间。

## 快速开始

```bat
START.bat
```

首次运行会自动：

1. 创建 `.venv` 并安装 `requirements.txt`（清华镜像）
2. 若 `frontend/dist` 不存在，执行 `npm install` + `npm run build`
3. 启动并监听 `0.0.0.0:8000`（本机自动打开 `http://127.0.0.1:8000`）

已经构建好前端时，也可以手动启动：

```bash
.venv\Scripts\python.exe -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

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
sudo cp deploy/stockmonitorweb.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now stockmonitorweb.service
curl http://127.0.0.1:18080/api/health
```

- Debian 最小系统需先安装：`sudo apt install python3-venv curl`。
- 日志：`journalctl -u stockmonitorweb.service -f`。
- 更新代码：替换 `/opt/stockmonitorweb/backend` 与 `frontend/dist`，保留 `config.json` / `cache/`，
  然后 `sudo systemctl restart stockmonitorweb.service`。
- 单元默认 `User=root`；若改用普通用户，请同步调整目录写权限。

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
├── app.py                    FastAPI 入口与全部 API
├── config_store.py           自选配置读写（线程安全、原子落盘）
├── paths.py                  项目路径
└── services/
    ├── stock_service.py      腾讯批量行情 + 五档盘口
    ├── zt_service.py         东财涨停池/炸板池 + 日缓存 + 情绪统计
    ├── kline_service.py      日K / 5分 / 1分（新浪主源 + 东财备源）
    ├── chart_service.py      分时（腾讯 proxy 主源 + 东财备源）
    ├── trade_service.py      最近成交（腾讯逐笔主源 + 东财备源）
    ├── ranking_service.py    全市场涨速榜
    └── search_service.py     股票搜索（curl 主路径）
frontend/
├── src/
│   ├── api/                  类型与请求封装
│   ├── stores/               Pinia：config / quotes（行情总线）/ ladder / ui
│   ├── composables/          usePolling / useClock / useMediaQuery
│   ├── components/           表格、手机卡片列表、情绪面板、图表、盘口、逐笔、弹窗等
│   ├── views/                自选 / 梯队 / 竞价 / 历史 / 情绪 / 异动
│   └── utils/                格式化、交易时段、ECharts 配置
├── scripts/shots.mjs         桌面视觉验收（Playwright）
├── scripts/mobile-shots.mjs  手机手势与布局验收（390×844）
└── public/favicon.svg
cache/                        历史梯队快照（运行时生成；本地已预置 27 个交易日，已 gitignore）
config.json                   自选股与刷新间隔（运行时生成，已 gitignore；默认列表见 config_store.py）
shots/                        验收截图
START.bat                     一键启动（Windows）
run_server.bat                仅启动 FastAPI 服务（Windows）
start.sh                      一键启动（Linux / macOS）
run_server.sh                 仅启动 FastAPI 服务（Linux / macOS）
deploy/stockmonitorweb.service Linux systemd 示例（/opt/stockmonitorweb，18080）
```

## API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/config` | 自选配置 |
| PUT | `/api/config` | 更新刷新间隔 / 排序 |
| POST | `/api/config/add` | 添加自选 |
| POST | `/api/config/remove` | 删除自选 |
| POST | `/api/config/reorder` | 调整顺序 |
| GET | `/api/quotes?codes=...` | 批量行情（含五档与封单） |
| GET | `/api/indices` | 四大指数 |
| GET | `/api/search?q=` | 股票搜索 |
| GET | `/api/zt/snapshot?force=` | 连板梯队快照 + 统计 |
| GET | `/api/zt/emotion?date=` | 晋级率（昨日涨停→今日续板） |
| GET | `/api/zt/previous?date=` | 上一交易日快照（竞价页） |
| GET | `/api/zt/history/dates` | 已缓存交易日 |
| GET | `/api/zt/history/{qdate}` | 指定交易日快照 |
| GET | `/api/zt/trend` | 情绪周期序列 |
| GET | `/api/minute?code=` | 分时 |
| GET | `/api/kline?code=&period=&limit=` | 日K / 1分 / 5分 |
| GET | `/api/trades?code=&limit=` | 最近成交 |
| GET | `/api/ranking?limit=` | 涨速榜 |

## 关键实现说明

### 行情总线（Web 版 QuoteHub）

前端只有一个全局行情轮询：各视图通过 `useQuotesStore().setDemand(owner, codes)` 注册需求，
总线每轮合并去重后批量请求，避免自选 / 梯队 / 详情同时打开时对腾讯重复发请求。
订阅变化会立即唤醒一轮；交易时段使用配置间隔（默认 2 秒），休市自动降到 30 秒。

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

项目没有自动化单元测试，主要依靠接口自测与 Playwright 视觉验收。

```bash
# 后端自测
.venv\Scripts\python.exe -m backend.services.zt_service          # 打印涨停池分组
.venv\Scripts\python.exe -m backend.services.zt_service --force  # 强制重拉

# 视觉验收（需要先启动服务；npm install 已包含 playwright-core）
cd frontend
node scripts/shots.mjs          # 桌面 1600×1000
node scripts/mobile-shots.mjs   # 手机 390×844：长按拖动、左右滑动删除、盘口展开
```

`scripts/shots.mjs` 与 `scripts/mobile-shots.mjs` 默认按平台寻找 Chrome；
如本机安装位置不同，设置环境变量指定，例如：

```bash
CHROME_PATH=/usr/bin/chromium node scripts/mobile-shots.mjs
```

截图输出至 `../shots/`。

验收覆盖：自选 36 行行情、梯队 56 行、个股详情四个 Tab、竞价 108 行、历史 27 个交易日、
情绪趋势 Canvas、涨速榜 60 行、搜索弹窗；手机端长按拖动排序、左右滑动删除、盘口展开。

## 已知限制

- 东财历史数据约保留一个月；更早日期会返回空。
- 腾讯 / 东财接口为公开网页接口，可能因网络环境、限流或接口调整而失败；失败时界面保留旧数据。
- 逐笔为 3 秒快照级聚合，不是 Level-2 逐笔。
- 指数没有五档与涨跌停，详情页会自动隐藏右侧盘口。
