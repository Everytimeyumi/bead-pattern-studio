# EverytimeYumi/PATTERN 创空间部署

此版本适用于 Docker 创空间，不是 Gradio 或 Notebook。

1. 解压 `bead-pattern-studio-docker.zip`，把里面文件上传到 PATTERN 的根目录，覆盖同名代码文件。Dockerfile 必须位于根目录，不要再套一层目录。
2. 在部署设置选择 Docker；如现有空间不支持切换，创建 Docker 类型空间。保持免费 CPU，程序不加载本地大模型，无需 GPU。
3. 在空间设置的秘密变量中添加：
   - BEAD_ACCESS_PASSWORD：自己设置至少 16 个字符的访问密码。
   - MODELSCOPE_API_KEY：你的魔搭 API 密钥（可选；也可登录后在 API 配置中输入，仅会话保存）。
4. 执行部署，等待镜像构建及启动。入口是 Dockerfile，不是 app.py。
5. 在新标签页打开应用的独立 HTTPS 地址，输入访问密码；原工作台禁止 iframe 嵌入，所以不要仅在空间内嵌预览里判断启动是否成功。
6. API 设置可修改两套 base_url、模型和密钥。分别测试连接，再用图片验证生成和导出。

没有密码时只显示配置提示，所有项目/API 功能关闭。密码保护的是单人工作台，不是多用户隔离系统；知道密码的人共享项目和 API 设置。
应用监听 7860。/healthz 可用于健康检查。数据目录为 /mnt/workspace/bead-data，仍应定期下载项目备份。
不要上传 .cloud、projects、exports、assets、qa、.venv、.env 或含照片/密钥的文件。此前已上传的 assets 等不会由此包自动删除。

验证：已用本机 HTTP 测试匿名拒绝、登录、Cookie、CSRF、JS 请求头转换和未配置密码时的拒绝访问。此电脑没有 Docker，Linux 镜像构建与魔搭实机部署尚未验证。
