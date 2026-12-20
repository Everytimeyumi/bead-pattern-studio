# 第三方来源与许可

本应用原创代码与参考产品分开实现。以下资料随项目保留，供商用交付追溯。

| 组成 | 来源 / 版本 | 许可与说明 |
|---|---|---|
| MARD 221 屏幕近似色 | maxcleme/beadcolors@29229889daab404fb30531d4bb785fd73f7f58e3 的 raw/mard.csv；贡献者 Asher | MIT，原文 licenses/beadcolors-MIT.txt；不是品牌官方认证或实测 |
| Noto Sans SC | google/fonts@a85815a42757630ce188fdad368c2dfc444d4773 | SIL OFL 1.1，licenses/NotoSansSC-OFL.txt；由原可变字体实例化 400 字重，PDF 嵌入子集 |
| Pillow | 12.3.0 | HPND 类许可，原文随包收集 |
| NumPy | 2.5.3 | BSD 类许可及附带组件许可，原文随包收集 |
| OpenCV headless wheel | 5.0.0.93 | 原项目及 wheel 附带组件许可，包含 LICENSE-3RD-PARTY.txt |
| ReportLab | 5.0.1 | BSD 类许可，原文随包收集 |
| fontTools | 4.66.1 | MIT 及 external 许可，原文随包收集 |
| charset-normalizer | 3.5.2 | MIT，ReportLab 依赖 |
| pypdf | 6.19.0 | BSD 类许可，仅开发验收 |

完整第三方原文在 licenses/dependencies/，准确安装版本及文件清单见 licenses/dependency-manifest.json。色卡交叉核对记录见 palettes/verification.json。

色卡项目地址：https://github.com/maxcleme/beadcolors
字体项目地址：https://github.com/google/fonts/tree/main/ofl/notosanssc

导出的图纸不添加工具水印，不限制用户出售图纸。软件许可不替代用户对导入照片、角色、标识等内容所需的权利。示例孔雀来源为本次对话生成的图片。

## 人像系统组件

`native/PortraitVision.swift` 与 Python 调用层为本项目原创 MIT 代码。Apple Vision、Core Image、ImageIO 由用户本机 macOS 提供，适用 Apple 系统及 SDK 条款，不作为 MIT 第三方模型重新分发。本项目未打包或下载第三方人像模型权重。编译需要系统 Swift 工具链；缓存程序可由源码在本机重建。人像示例照片由用户提供，仅保存于本机项目和导出包。

## 可选云服务与凭据
- keyring 25.x：MIT，https://github.com/jaraco/keyring 。用于系统凭据库，密钥不导出。
- ModelScope API：https://www.modelscope.cn/docs/model-service/API-Inference/intro 。本工具只调用托管 API，不分发模型权重。
- Qwen3.8-Flash-Next：https://github.com/QwenLM/Qwen3.8-Flash-Next 。视觉理解。
- Qwen-Image-2.1：https://github.com/QwenLM/Qwen-Image-2.1 。图片编辑。模型材料为研究许可：https://github.com/QwenLM/Qwen-Image-2.1/blob/main/LICENSE 。托管服务输出的商用权限尚未确认，不以接口调用成功代替授权证明。
- 提示词独立编写，参考官方编辑规范的能力说明，未复制完整增强器系统提示词。
