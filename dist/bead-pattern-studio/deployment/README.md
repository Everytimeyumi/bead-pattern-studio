# ModelScope Notebook 部署

1. 在 ModelScope 创建或打开你自己的私有 CPU Notebook，使用 Python 3.10+。
2. 上传 `bead-pattern-studio-notebook.zip`，在持久化工作目录解压。
3. 在解压后的 `bead-pattern-studio` 目录打开 `Notebook启动.ipynb`，按顺序运行。
4. 按 Notebook 提示填写真实 HTTPS 来源与 Jupyter base_url，然后打开代理链接（必须以 `/` 结束）。
5. 在工作台的 API 配置填写接口地址与模型。密钥采用隐藏输入的环境变量或当前会话；不包含在发布包中。

## 端口代理前提

Jupyter Server Proxy 必须安装在 Notebook **服务**所在环境，而非仅应用虚拟环境。
官方地址规则为 `<notebook-base>/proxy/8781/`，代理去掉前缀后转发给本机应用。
若平台未提供此扩展或限制安装，需要先由平台启用；404 不代表工作台启动失败。
`BEAD_NOTEBOOK_ORIGIN` 仅允许填写登录后的 Notebook 的确切 HTTPS 来源。
应用始终监听 127.0.0.1，依赖私有 Notebook 的登录鉴权；不要使用无鉴权的公共转发。

- 安装说明：https://jupyter-server-proxy.readthedocs.io/en/latest/install.html
- 代理说明：https://jupyter-server-proxy.readthedocs.io/en/latest/arbitrary-ports-hosts.html

## 数据与限制

`notebook-data` 保存项目、导出和非敏感配置；请确认目录位于平台持久化磁盘，定期备份。
此包不含本机项目、图片、历史任务、密钥或虚拟环境。Linux 主流程使用 API，不依赖 Apple Vision。
Notebook 停止或资源被回收时应用也会停止；本方案不是永久在线的网站托管。
托管 API 商业授权尚需独立核实，见 THIRD_PARTY.md。

## 当前验证状态

已完成本机回归与子路径静态资源适配。尚未登录用户的 ModelScope Notebook，未实际验证该账号的代理可用性、Linux 安装和云端启动。依赖范围为部署兼容范围，云端首次安装解析出的版本应保留安装日志。
