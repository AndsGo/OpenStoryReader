# Security / 私密安全反馈

Private contact: https://github.com/AndsGo/OpenStoryReader/security/advisories/new

请登录 GitHub，通过[私密报告入口](https://github.com/AndsGo/OpenStoryReader/security/advisories/new)报告 1.x 漏洞。请勿在公开 Issue、讨论或评论中披露漏洞细节。

Sign in to GitHub and use Security → Advisories → Report a vulnerability for 1.x. Keep sensitive details out of public issues and discussions.

## 可复制的报告模板 / Report template

- 版本及安装方式 / Version and distribution (Windows, Docker or source)
- 系统及浏览器大版本 / OS and browser major version
- 所需权限及影响 / Required privileges and impact
- 仅用内置样书和虚构档案的复现步骤 / Minimal reproduction with demos and fictional profiles
- 预期及实际结果 / Expected and observed results
- 可选的私密回复方式 / Optional private reply address

请勿附上儿童姓名、照片、家庭数据库、备份、个人书库、未脱敏日志、IP、PIN、密码、令牌、证书或密钥。Do not send credentials, real family data or private media. Use only your own test instance.

## Handling

We aim to acknowledge reports within three business days and provide a triage update within seven. Restrict access to maintainers handling the report. Coordinate fixes and disclosure privately, redact personal information and delete reproductions containing sensitive data after triage. These are response targets.

## Safe operation

Use a trusted host and private network. Use [HTTPS](docs/guide.md#family-https-recording) on the LAN, verify the exact host and certificate, and never share the private key. If the key leaks, remove trust in the old home CA on all devices, replace certificates and rotate credentials. HTTP is unencrypted. Set a parent PIN before sharing, enable approval, review devices, lock after use and keep media read-only. Device grants protect learning profiles. Family credentials allow media access. Host or volume access permits credential resets. Never publish the parent listener outside loopback.

Back up the library and both databases before updates. Stop both listeners for raw file copies. Only restore trusted snapshots. Check SHA256SUMS over a trusted channel and verify the Windows publisher and timestamp. Local builds may be unsigned. See /privacy.
