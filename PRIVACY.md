# Privacy / 隐私说明

OpenStoryReader stores profiles, nicknames, reading dates, playback estimates, favorites, saved words, review status, goals and progress in learning.sqlite3. access.sqlite3 stores salted PIN hashes, session digests, browser identifiers, browser descriptions and permissions. The server directory defaults to ~/.openstoryreader or /data in Docker. The browser remembers the selected reader and device key locally and holds a temporary parent token in session storage. Legacy browser records remain until you delete them.

本程序不含遥测、广告或云端学习同步。家长管理页与阅读端连接自己部署的服务。默认关闭 HTTP 访问日志。控制台故障信息、系统日志、离线识别报告和浏览器历史仍可能包含路径或书名。安装软件、下载模型和依赖审计可能访问外部服务。

Only use a trusted private network. Plain HTTP is unencrypted. Family members can see every permitted profile. New browsers may select all readers until approval is enabled. After granting access, review existing devices separately. Protect the host account and data volume. Neither database nor downloaded snapshots are encrypted by the app.

删除档案会删除对应进度、生词、掌握状态、目标和每日记录，不会清除已下载的备份、浏览器旧记录和恢复前快照。清除站点数据会移除本机记录与设备标识。确认同步后再清理。整库备份可包含多个书库的家庭记录，恢复会替换现有数据。请在本机妥善保管，不要上传到问题跟踪系统。

Word lookup, OCR and pronunciation run on your own server. Requested English words appear in local HTTP paths and may be recorded by a proxy. The app does not send them to a translation or speech provider.

点读、查词和 OCR 在自建服务中完成。英文单词会出现在请求路径中，反向代理可能保留记录。生词本随家庭数据库备份，请妥善保管。

## GitHub Pages demo / 在线试读

The public demo serves three fixed stories on GitHub Pages. It has no upload form, analytics script, account or progress database. Your browser requests public assets from GitHub. The hosting provider may process network information under its [privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

在线试读只展示三本固定样书。无需登录，不连接本地书库，不记录个人阅读进度。浏览器会向 GitHub 请求页面、图片和音频。私人绘本请在本地版本中打开。

## Optional model downloads / 可选模型下载

Only the local parent interface can request a model download. The server connects to Hugging Face and its download infrastructure to fetch the chosen public GGML file. They can receive network metadata such as the IP address and model filename. No PDF, narration or profile is sent. Use an existing local model to avoid this request.

仅在本机家长主动下载模型时访问 Hugging Face 及其分发服务。对方可能获得 IP 和模型文件名。绘本、音轨和档案不随请求发送。使用本地模型无需此请求。
