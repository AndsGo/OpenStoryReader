# Privacy / 隐私说明

OpenStoryReader stores profiles, nicknames, reading dates, playback estimates, favorites, saved words, review status, goals and progress in learning.sqlite3. access.sqlite3 stores salted PIN hashes, session digests, browser identifiers, browser descriptions and permissions. The server directory defaults to ~/.openstoryreader or /data in Docker. The browser remembers the selected reader and device key locally and holds a temporary parent token in session storage. Legacy browser records remain until you delete them.

本程序不含遥测、广告或云端学习同步。家长管理页与阅读端连接自己部署的服务。默认关闭 HTTP 访问日志。控制台故障信息、系统日志、离线识别报告和浏览器历史仍可能包含路径或书名。安装软件、下载模型和依赖审计可能访问外部服务。

Only use a trusted private network. Plain HTTP is unencrypted. Family members can see every permitted profile. New browsers may select all readers until approval is enabled. After granting access, review existing devices separately. Protect the host account and data volume. Neither database nor downloaded snapshots are encrypted by the app.

删除档案会删除对应进度、生词、掌握状态、目标和每日记录，不会清除已下载的备份、浏览器旧记录和恢复前快照。清除站点数据会移除本机记录与设备标识。确认同步后再清理。整库备份可包含多个书库的家庭记录，恢复会替换现有数据。请在本机妥善保管，不要上传到问题跟踪系统。

Word lookup, OCR and pronunciation run on your own server. Requested English words appear in local HTTP paths and may be recorded by a proxy. The app does not send them to a translation or speech provider.

点读、查词和 OCR 在自建服务中完成。英文单词会出现在请求路径中，反向代理可能保留记录。生词本随家庭数据库备份，请妥善保管。

## Story dictation / 情景听写

The family server and backups store pending items per reader using a book ID, page route, sentence index, a short text fingerprint and the target word (empty for full sentences). These references can reveal reading choices. The browser grades answers locally and sends item references and outcomes. Typed answers are never submitted. Keep backups private. Independent success removes the pending item. Changed or unavailable pages are skipped during review.

家庭服务器和备份按读者保存待复习题目的书号、页位置、句序、原文短指纹和目标词（整句题为空）。这些信息会反映阅读偏好，请妥善保存备份。浏览器本地判分，只提交题目标识及结果。独立答对后移出复习，原页不可用或原句变化时跳过。

## Word dictation / 单词听写

The browser checks spelling locally. It sends the target word and result to the household server for sync. The learning database and its backups include per-reader words, attempt and mistake counts and review status. Skips count as mistakes. Typed responses are shown temporarily for correction and are not submitted, logged or stored by the app. Dictation uses local speech synthesis without microphone access. Device keyboards and browser extensions are outside the app’s control.

浏览器在本地判分，向家庭服务器同步目标单词和结果。学习数据库及其备份按读者保存目标词、尝试和错误次数、待复习状态。跳过按错误计。应用只临时显示输入内容用于纠错，不提交或保存原始输入。听写使用本地合成发音，无需麦克风。设备输入法及浏览器扩展由用户自行管理。

## Story activities / 故事互动

Page questions reuse the words already extracted for tap-to-hear. The browser chooses from fixed prompts and a limited vocabulary. Answer buttons and word tiles stay in the current dialog. No answers, scores or discussion transcripts are stored or transmitted. No model, external content provider or microphone is used. Pausing and changing pages still update ordinary reading progress. Review imported books before sharing.

故事互动复用点读词框，只使用预设问题与限定词表。作答和拼句只在当前窗口显示，关闭、切页或切到后台时清除。应用不收集口头回答，不调用麦克风，不上传或保存互动答案。暂停朗读、翻页仍会同步原有阅读记录。请勿在讨论中透露身份、学校或联系方式。家长应先核对书库内容。

## Family HTTPS / 家庭 HTTPS

HTTPS encrypts traffic between the device and the family reader. The certificate utility runs locally and never saves the signing key. Keep the server key outside the library, synced folders and backups shared with others. Migrating to HTTPS creates a new browser identity. Verify device access again. Browser permission to record is separate from trusting a certificate.

HTTPS 加密设备与家庭阅读端之间的传输。生成工具不保存根证书签发私钥。服务器私钥由家长保管，不放入书库、同步盘或共享备份。切换至 HTTPS 后需重新核对设备权限。信任证书不会自动授予麦克风权限。

## Read-aloud practice / 跟读隐私

Recording requires a parent opt-in for the library and browser permission. The reader requests audio only after a click. It uses MediaRecorder and a temporary browser playback URL. It does not upload, transcribe, export or persist the clip in application storage. A take stops after two minutes. Delete, re-record, change pages, leave practice, finish or hide the tab to discard the current take. Browser and OS permission settings are separate. To revoke access completely, also remove microphone permission in your browser.

录音许可按书库存入 access.sqlite3，默认关闭，适用于该书库所有可用读者。当前读者点击开始后才请求麦克风。录音仅用于本页回放，不用于转写、评分或训练。练习页在录音或保留片段时每 3 秒检查家长许可，撤销或无法确认时释放麦克风并清除片段。家长还可以从浏览器网站设置撤销麦克风权限。退出网页不会自动撤销浏览器已记住的权限。

Only pressing Finish adds one count to the profile, local date, book ID and reading page in learning.sqlite3. These counts sync and are included in database backups. Removing a profile removes its live practice history. Backups are separate.

点完成才计次，不记录音频、转写文本或音量。删除读者档案会同时删除其当前练习记录，已下载的数据库备份和恢复快照需另行保管或删除。

## Language / 界面语言

The reader and previews store the selected language in browser local storage under `openstoryreader.language`. This preference is independent of reader profiles and is not synced to the family database.

阅读器和试读页将语言选择保存在当前浏览器的网站存储中。同一浏览器在同一访问地址下的读者共用语言偏好，偏好不写入家庭学习数据库。

## GitHub Pages demo / 在线试读

The public demo serves three fixed stories on GitHub Pages. It has no upload form, analytics script, account or progress database. Your browser requests public assets from GitHub. The hosting provider may process network information under its [privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

在线试读只展示三本固定样书。无需登录，不连接本地书库，不记录个人阅读进度。浏览器会向 GitHub 请求页面、图片和音频。私人绘本请在本地版本中打开。

## Optional model downloads / 可选模型下载

Only the local parent interface can request a model download. The server connects to Hugging Face and its download infrastructure to fetch the chosen public GGML file. They can receive network metadata such as the IP address and model filename. No PDF, narration or profile is sent. Use an existing local model to avoid this request.

仅在本机家长主动下载模型时访问 Hugging Face 及其分发服务。对方可能获得 IP 和模型文件名。绘本、音轨和档案不随请求发送。使用本地模型无需此请求。
