# 从源码运行与构建

目标环境为 Windows x64。目录结构按 work 与 outputs 同级组织，所有命令均在这两者的父目录运行。

本次用到本机已安装的 Python 3.12.10、PySide6 6.11.2（含 QtWebEngine、QtSvg）、Pillow 12.2.0、pefile 2024.8.26、Git for Windows 中的 libzstd，以及 Windows 自带的 .NET Framework 4.x C# 编译器。FFmpeg 从当前 PATH 查找，只用于本地视频截帧。无自动安装逻辑。

## 开发

直接运行 python -B work/src/main.py。开发版的索引与设置写入 work/资料库。生产版文件在 outputs/程序，运行时的索引和用户更改保存在 outputs/资料库。

- history.py 负责只读查询、日志流式解压、会话分段合并和用量核对。
- inventory.py 负责目录发现、文件线索、启动排序和分类摘要。
- artwork.py 负责缩略图、视频帧、插画与文件速览。
- organize.py 识别推荐合集，并保存自建合集、批量标记和最多 12 步的本次会话撤销记录。撤销栈只存内存。
- library.py 负责编辑、启动、临时静态服务、交接文档。
- codex_link.py 校验会话 ID 与项目的归属，通过 Windows 的 codex 协议打开主对话、空白聊天或带路径的新聊天。直达模式只处理跳转。
- challenge.py 在独立临时 Qt 配置中只读取 lm.ikale.io 的三张题卡，向项目管理器返回校验过的文本。challenges.dat 是当前模板的 SHA-256 摘要集。打包直接包含它，无需重新生成。仅在维护时用 build_questions.py 核对。若网站变动，先复核题目内容、数量规则、页面结构及脚本片段，再人工更新校验基准和测试，勿直接放宽校验。
- probe.py 与界面 probe.js 处理读取、取消、归档选择、回执及原文查看。inbox.py 通过已安装 Codex 的 App Server 分别创建和排队。每次提交都是单独的 thread/queue/add，目标固定。使用本机 codex://threads/ 与 codex://threads/wake/ 协议请求打开和处理队列。该队列接口随桌面版本可能发生变化。
- main.py 负责桌面窗口、后台扫描与 QWebChannel 消息。
- 界面目录提供本地 HTML、JS、CSS 和图标。desk.js 与 connect.js 负责三栏视图和对话入口。界面不引用外部 CDN。
- Launcher.cs 是 Windows 项目管理器。程序入口为同级「程序」文件夹中的 main.py。
- build.py 裁剪并复制本机运行库，编译项目管理器，再按允许清单生成包。更换 Python 大小版本时需同步修改嵌入路径。

## 构建

1. 执行 python -B work/build.py runtime。更新纯源码时可只执行 python -B work/build.py。
2. 双击 outputs 下的 Codex 项目管理器.exe。若要验证启动链，用随包解释器运行 .\outputs\程序\runtime\python.exe -I -B -X utf8 work\verify.py。该脚本会创建专门的本地验收样例并执行它们，检验 UI 和实际工作目录。它会读取当前用户的本机项目与会话来测试扫描。默认不会启动本机已有项目。
3. 执行 python -B work/build.py zip 分别生成便携包与源码归档。无需从运行目录复制个人索引。
4. work/publish_previews.py 在完成首次扫描后可从正式索引离屏抓取本机界面。示例选择基于交付时的本机项目，换机器后请按实际项目调整。

## 2.3.0 单文件安装包

使用上述 Python 3.12 环境完成便携包构建后，运行 `python -B -X utf8 work/installer/package.py`。该脚本读取便携包，按文件核对安装载荷，调用本机 MakeCAB、Windows Installer 及 .NET Framework 4.x 的 csc 生成 `outputs/Codex 项目管理器 2.3.0 安装包.exe`。安装向导内嵌 MSI，分发时只需要该 EXE。构建中间文件在 work/installer/build，安装时不会使用此目录。

安装位置为当前用户的 LocalAppData 下 Programs/CodexLibrary。系统登记卸载入口，创建开始菜单入口，可选桌面快捷方式。生成的资料库不在随包文件表中，卸载会保留。升级产品版本时同步更新程序版本、安装向导版本、ProductCode 及包名，保留 UpgradeCode。CheckSetup.cs 是用于独立目录验收安装流程的测试代码。

## 2.2 原题页与三题验收

answer.py 负责显示原网页、标签切换、回复框定位和返回指定对话。Reader.take_page() 移交当前已加载的 QWebEnginePage，随后由 AnswerView 持有。保留原页时切勿再次调用 load 或 setUrl。Qt 将该站点存储保存在独立的「资料库/指纹网站」目录，HTTP 缓存使用内存，网页无 QWebChannel。网站的使用须知由用户自行阅读确认。

验收脚本还逐个比对取题和展示时的页面对象、题面及队列文本，检查关闭重开、误刷新、跨标签保留和工作区隔离。使用单独的本地表单样例测试题号定位与输入保留。脚本不代为确认网站使用须知。

使用 .\outputs\程序\runtime\python.exe -I -B -X utf8 work\test21.py release。真实访问 Dubias 并使用电脑内置的 Codex 程序。测试为每次运行创建 work/lab21 下的独立 CODEX_HOME，目标是 127.0.0.1 的响应样例，拦截桌面跳转，绝不向真实会话提交。它使用已有的项目索引和一条带主对话且可启动的项目作为界面样本，仅在内存里绑定测试会话。追加 core 参数只跑题面校验、队列去重、恢复归档及三轮顺序校验。需在本机已有项目库索引后执行。

## 2.0 兼容回归（测试中关闭指纹三题）

运行 .\outputs\程序\runtime\python.exe -I -B -X utf8 work\iteration.py release refresh。程序会在 Windows 离屏创建 Qt 窗口，等待原有的后台扫描完成，在隔离设置中截获 Codex 链接，检查跳转参数、项目库、合集、对比、批量撤销、持久化、窄屏布局，并启动 verify.py 创建的独立测试 EXE，检查实际工作目录与交接文档。此脚本会更新本程序的项目索引和缩略图，设置和样例另存 work/test_v20 与 work/qa。省略 refresh 则读取已有索引，不触发重扫。脚本依赖本机项目作为断言样本。
