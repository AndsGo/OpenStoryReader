# Security / 私密安全反馈

Private contact: pending

计划使用 GitHub 私密漏洞报告。仓库公开后才会启用和验证。当前没有已验证的项目收件入口，请勿在公开 Issue、讨论或评论中披露漏洞细节。若已与分发者建立可信私密联系，可先询问报告方式。

GitHub private vulnerability reporting is planned. No verified reporting endpoint is active yet. Once enabled and tested, use Security → Advisories → Report a vulnerability. Keep sensitive details out of public issues and discussions.

## 渠道验收 / Channel verification

仓库公开后按 [GitHub 指引](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository) 启用私密报告。使用非维护者账号提交仅含 OSR-SEC-TEST 的测试报告，确认维护者收到通知、无关账号无法查看、报告者可收到私密回复。验证后更新上方地址和状态。证据留在仓库外。

After publication, enable reporting and test notification, restricted visibility and private replies with a harmless report from a separate account. Replace the pending status and update the instructions only after verification.

## 可复制的报告模板 / Report template

- 版本及安装方式 / Version and distribution (Windows, Docker or source)
- 系统及浏览器大版本 / OS and browser major version
- 所需权限及影响 / Required privileges and impact
- 仅用内置样书和虚构档案的复现步骤 / Minimal reproduction with demos and fictional profiles
- 预期及实际结果 / Expected and observed results
- 可选的私密回复方式 / Optional private reply address

请勿附上儿童姓名、照片、家庭数据库、备份、个人书库、未脱敏日志、IP、PIN、密码、令牌、证书或密钥。Do not send credentials, real family data or private media. Use only your own test instance.

## Handling

Once a monitored channel is active, target acknowledgment within three business days and a triage update within seven. Restrict access to maintainers handling the report. Coordinate fixes and disclosure privately, redact personal information and delete reproductions containing sensitive data after triage. These are planned service targets, not coverage for this offline copy.

## Safe operation

Use a trusted host and private network. HTTP is unencrypted. Set a parent PIN before sharing, enable approval, review devices, lock after use and keep media read-only. Device grants protect learning profiles. Family credentials allow media access. Host or volume access permits credential resets. Never publish the parent listener outside loopback.

Back up the library and both databases before updates. Stop both listeners for raw file copies. Only restore trusted snapshots. Check SHA256SUMS over a trusted channel and verify the Windows publisher and timestamp. Local builds may be unsigned. See /privacy.
