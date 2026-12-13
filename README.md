# jarvis-checkin

jarvisai.to（贾维斯公益站）每日自动签到，领当天额度。

- 账号 uid `1351`，首次签到 $300，连签递增 $300 → $420（断签重置）
- 每天 **00:05 北京时间** 跑一次（`cron: 5 16 * * *` UTC）

## 它做什么

1. `POST /api/v1/auth/refresh` 用 refresh token 换 access token
2. `POST /perks/api/checkin`（`Authorization: Bearer <access_token>`）领当天额度
3. `GET /perks/api/status` 打印连签天数 / 今天金额 / 明天金额
4. 服务端**每次刷新都会轮换 refresh token**，脚本用 `GH_PAT` 把新的写回 Actions secret
   `JARVIS_REFRESH_TOKEN`，否则第二天就刷不动了

## 需要的 secret

- `JARVIS_REFRESH_TOKEN`：`rt_` 开头的 refresh token（脚本会自动轮换更新）
- `GH_PAT`：classic PAT，勾 `repo` + `workflow`（用来读 public key、写回 secret）

## 手动跑一次

Actions → jarvis-checkin → Run workflow，或：

```bash
gh workflow run checkin.yml -R btpp03/jarvis-checkin
gh run watch -R btpp03/jarvis-checkin
```

## 注意

- 站点登录强制 Cloudflare Turnstile，`/api/v1/auth/login` 没法纯 HTTP 调，所以**不用密码**，只吃 refresh token
- `password_reset` 站点侧是关的（`forgot-password` 回 500 `Password reset is not configured`），token 断了只能重新浏览器登录取一次
- refresh token 是一次性的：**任何地方手动刷新一次，仓库里的 secret 就作废**，要用新的重设
