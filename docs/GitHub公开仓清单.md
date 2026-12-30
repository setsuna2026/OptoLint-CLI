# GitHub 公开仓推送前清单

仓库名：`OptoLint-CLI`（与本地目录、README 标题一致，推送时不改名）。
建议描述文案：`嘉立创EDA 光电前端确定性签核与计算工具：链路预算/TIA/LED 物理核 + .eprj3 直读 8 条光电签核规则，零大模型依赖、离线可复跑 #嘉立创EDA AI生态热身赛`

## 检查项

- [ ] 话题：README 含原样话题 `#嘉立创EDA AI生态热身赛`（已确认在 README 第 5 行）；GitHub 仓库 Topics 另加 `easyeda`、`eda`、`optoelectronics`、`lint`。
- [ ] README：中文、含安装步骤、运行命令、预期结果；未实现功能标注「规划中」，合成样本标注非真实工程。
- [ ] 验收表：三层目标验收表在 README 内（目标/路径/复现命令/实测指标）。⚠️ 推送前必须把实测数从 `108 passed` 更新为最新全仓结果（2026-12-30 验收为 155 passed），验收表与正文两处同步改，改完再跑一遍命令核对。
- [ ] 测试命令可复跑：`pip install -r requirements.txt` 后 `python3 -m pytest tests/ -q` 与 `python3 scripts/check_loc.py` 均 EXIT=0；核心零第三方依赖。
- [ ] 无密钥：见下方扫描方法与本次结果；推送前再扫一次工作区 + 全历史。
- [ ] commit 历史连续性：本地 9 个 commit 全部在 2026-12-30 当天、主题连续（骨架→物理核→定名→规则→基准→修复），推送时整段历史原样推，不 squash、不改写；之后保持每日 1–3 个原子 commit，不留 48 小时空窗。
- [ ] `.gitignore` 覆盖 `__pycache__/`、`.pytest_cache/`；仓内无 `.env*`、`*credential*`、`*secret*`、`*.pem`、`*.key` 文件（本次核查：无）。
- [ ] LICENSE 在仓（MIT）；samples 均为合成数据并已标注，无真实工程/个人信息。
- [ ] 推送账号与公开时机由 Miguel 本人决定；未决定前只保留本地仓，不建远端、不推送。

## 无密钥扫描方法

工作区扫描（排除 `.git`）：

```bash
grep -RInE --exclude-dir=.git '(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|xox[baprs]-|-----BEGIN [A-Z ]*PRIVATE KEY-----|(api[_-]?key|secret|password|passwd|token|cookie)\s*[:=]\s*["'"'"'][^"'"'"']{8,}["'"'"'])' .
find . -path ./.git -prune -o -type f \( -name '*.env*' -o -name '*credential*' -o -name '*secret*' -o -name '*.pem' -o -name '*.key' \) -print
```

全历史扫描：

```bash
git log -p --all | grep -nE '(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)'
```

## 本次扫描结果（2026-12-30，WO-J39）

- 工作区疑似密钥字符串：**0 命中**。
- 全 commit 历史 diff 疑似密钥：**0 命中**。
- 敏感文件名（`.env*`/`*credential*`/`*secret*`/`*.pem`/`*.key`）：**无**。
- 工作区干净，9 个 commit，最新 `0bca832`。
