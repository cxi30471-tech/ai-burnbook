# 🔥 BurnBook · AI 账本

**你的 AI 订阅正在烧钱，把账记下来。**

把所有 AI 订阅、免费试用、中转站/API 余额、绑定的卡和续费日期，记在
一本本地账本里。BurnBook 告诉你：下一次扣款是什么时候、哪个试用马上
要转正、哪个中转余额快见底、你这一年 AI 到底要花多少钱。

[English](README.md) · MIT · Python 3.10+ · 零依赖 · 本地优先

```console
$ burnbook demo
Active subscriptions : 6
Monthly burn         : $66.00
Yearly projection    : $792.00
Relay/API balances   : ¥42.50 + $21.95
Low balances: Relay A (Claude/GPT) $3.20

Coming up:
2026-12-17  🪫 low bal.   Relay A (Claude/GPT)              $3.20  today
2026-12-19  ⚠️ trial ends  Gemini                           $19.99  in 2d card ••1234
2026-12-22  🔁 renews     ChatGPT                          $20.00  in 5d card ••1234
```

## 为什么做这个

额度监控工具告诉你烧了多少 token，却没人管**钱**这一侧：周五就转正的
免费试用、绑在某张忘了的卡上的年付计划、任务做到一半见底的中转余额、
五个 $20 订阅悄悄变成一年 $792。BurnBook 就是这本账。

- ⏰ **试用与续费雷达** — 未来 30 天什么到期、扣哪张卡
- 🪫 **中转站 / API 余额** — 手动记录，或从 NewAPI / sub2api 风格的
  余额接口自动刷新（Key 只放环境变量，永不落盘）
- 💳 **绑卡记录** — 只存标签 + 尾号四位，完整卡号直接拒绝
- 🔥 **月烧钱与年投影** — 周/月/季/年付统一折算，按卡、按类别分组
- 🧾 **付款日志** — 今年实际付了多少，不只是投影
- 📅 **日历导出** — `.ics` 文件，每个试用到期/续费提前 3 天提醒
- 🖼️ **可分享报告卡** — 单个 HTML 文件，截图就能发
- 🌐 **本地看板** — `burnbook serve`，浏览器里加订阅
- 🔒 **本地优先** — 一个 JSON 文件在你自己机器上，无账号、无遥测、
  不抓登录凭据

## 安装

```bash
pip install git+https://github.com/cxi30471-tech/ai-burnbook.git
# PyPI 版随后发布，在此之前直接从 GitHub 安装。
```

源码运行：

```bash
git clone https://github.com/cxi30471-tech/ai-burnbook.git
cd ai-burnbook
PYTHONPATH=src python3 -m ai_burnbook demo
```

## 快速开始

```bash
burnbook demo                                   # 虚构数据，先看效果
burnbook add ChatGPT --plan Plus --price 20 --renew 2026-12-22 \
  --card-label Infini --card-last4 1234
burnbook add Gemini --plan Advanced --price 19.99 --trial-end 2026-12-19
burnbook add-balance "中转A" --balance 3.20 --low 5 \
  --base-url https://relay.example.com --key-env RELAY_A_KEY
burnbook due                                    # 未来 30 天
burnbook summary                                # 月烧钱、按卡汇总
burnbook report -o report.html                  # 可分享报告卡
burnbook ics -o burnbook.ics                    # 日历提醒
burnbook serve                                  # http://127.0.0.1:8765
```

刷新中转余额（Key 从你指定的环境变量读，永不存储）：

```bash
export RELAY_A_KEY=sk-...
burnbook fetch-balance "中转A"
```

账本在 `~/.burnbook/ledger.json`（可用 `--file` 或 `$BURNBOOK_FILE`
改路径），纯 JSON，自己备份、同步、用 Git 管理都行。

## 隐私规则（代码强制）

- 完整卡号**直接拒绝**，只存标签 + 尾号四位。
- API Key **永不写入**账本，只存环境变量名。
- 不抓登录、不读 Cookie、无遥测。唯一的网络请求是你主动刷新余额时，
  用你自己的 Key 请求你自己记录的地址。

## 路线图

- [ ] 常见服务预设（ChatGPT / Claude / Gemini / Cursor / Midjourney…）一键添加
- [ ] 更多余额接口（OpenRouter、DeepSeek、硅基流动…）
- [ ] 订阅涨价追踪
- [ ] 年度「AI Wrapped」报告卡
- [ ] Agent Skill 打包（Claude Code / Codex 里直接问到期情况）
- [ ] Windows 托盘 / macOS 菜单栏伴侣

欢迎 Issue 和 PR，尤其欢迎你常用中转站的余额接口格式、和你所在地区的
服务预设。

## 许可证

MIT

## 社区

- [LINUX DO](https://linux.do) —— 感谢 LINUX DO 社区的反馈与支持。
