# Com2GPT

让 ChatGPT、Codex 与不同执行环境更容易接续同一个项目。

这套中文技能和模板帮助你保留目标、写清任务、交付可用文件、定位正确版本，并在出现偏差时回到原目标。日常继续工作可以只说一句话；助手负责恢复已有背景，不要求你每轮填写一张长表。

## 从这里开始

| 你现在要做什么 | 使用哪个技能 | 例子 |
| --- | --- | --- |
| 新建项目，或接续一个已经有很多文件的项目 | `com2gpt-project` | “接续这个项目，确认目标、进度和当前文件位置。” |
| 把讨论交给 Codex 或另一台电脑执行 | `com2gpt-dispatch` | “把本轮决定写成可以直接执行的 prompt。” |
| 按已有方案实现、运行和交付 | `com2gpt-execute` | “继续已授权任务，交付文件、运行方法和结果。” |
| 查看回传、解释失败或检查是否偏离 | `com2gpt-review` | “这轮是否完成原目标？先回答问题，再接续。” |

只使用当前主要意图对应的技能，不必每轮依次调用四个。仅讨论、审阅或生成 prompt 不自动获得执行授权；此前任务可以保留，不能无条件继续。

## 安装与调用

### ChatGPT

先核实所用客户端及账户是否提供技能安装：符合条件的工作空间可在 Plugins → Skills → Add 中创建或上传技能，个人账户及不同客户端的支持范围可能不同。独立技能与通过插件分发的技能不等同，网页端并不保证能安装任意独立 Skill。参见 [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) 和 [Build skills](https://learn.chatgpt.com/docs/build-skills)。

若有上传入口，下载本仓库源码，分别将 skills/ 下四个完整技能目录作为独立技能导入（需要 ZIP 时，分别压缩各技能目录，保留全部资源）；同名已有技能先比较，不直接覆盖。若有技能管理能力的对话，可请求导入并回读安装清单。只有账户实际安装回执及技能可见性核实后才报告成功。没有该能力时，可让 ChatGPT 读取指定 SKILL.md 作为当前对话工作方法，不等于账户安装或跨对话自动加载。

仓库更新不自动安装、同步账户或修改设置；已可见的技能可在支持的界面使用 @ 选择。

如需导入包，从 [Actions](https://github.com/Mr-NuLl-01/Com2GPT/actions) 中选择对应版本的成功运行，下载 `com2gpt-skill-zips` 产物并解开外层 ZIP，得到四个独立技能 ZIP；或在干净源码目录执行 `python tools/build_skill_zips.py --output <新的输出目录>`。具体上传格式和资格以客户端为准，导入包存在不代表已安装。

### Codex CLI / IDE

先把仓库取到本机：

```bash
git clone https://github.com/Mr-NuLl-01/Com2GPT.git
cd Com2GPT
```

把 `skills/` 下四个完整目录复制到当前项目的 `.agents/skills/`，或用户目录的 `~/.agents/skills/`。只选择一个作用范围，避免重复安装。目标已存在时先比较版本和本地改动，不能直接覆盖。

也可以在 Codex 中让 `$skill-installer` 从本仓库安装这些目录，并核对其实际安装位置。用 `/skills` 检查可见性，或输入：

```text
$com2gpt-dispatch 将本轮已经确定的方案整理成 Codex 可执行任务。
```

若当前环境不提供技能安装，直接让执行者读取对应 `skills/<技能名>/SKILL.md` 也能使用其中的工作方法；这不等于已安装。安装路径与显式调用方式的官方说明见 [技术依据](docs/technical-basis.md)。

## 一个项目只需要少量稳定入口

| 文件 | 职责 |
| --- | --- |
| `AGENTS.md` | 工作方式和稳定的项目约定 |
| `PROJECT.md` | 目标、范围、固定要求、完成依据和文件位置 |
| `STATUS.md` | 当前真实状态、成果位置和下一步 |

已有同等用途的文件就沿用。较复杂的任务才增加 `tasks/<task-id>.md`；计算和本机运行需要时再使用 `runs/<run-id>/`。源码、数据和图表继续放在已有合适位置，不为了统一外观大规模搬目录。

## 可直接运行的小工具

需要 Python 3.10 或更新版本，无第三方依赖。下面的根目录是占位，必须换成已经确认的位置；Windows 可使用 `py -3`，macOS/Linux 通常使用 `python3`。

### 创建缺失的项目入口

```bash
python skills/com2gpt-project/scripts/init_project.py --root "<已确认的项目目录>" --name "Example"
```

默认只预览。加 `--apply` 才创建缺失的 `AGENTS.md`、`PROJECT.md`、`STATUS.md`。已有等价入口时不要机械运行。根目录不存在时默认拒绝实际创建；确认为新项目且路径已核实时加 `--create-root`。中途故障后先核对已创建文件，不进行自动回滚。已有文件原样保留；模板需要根据实际信息填写，生成模板不代表项目已完成或已验证。

### 打包一轮需要回传的文件

```bash
python skills/com2gpt-execute/scripts/package_return.py --root "<已确认的项目目录>" --include "runs/round-01" "STATUS.md" --output "<项目目录外的新文件路径>/round-01.zip"
```

默认预览；加 `--apply` 才生成 ZIP。输出必须是项目根目录外尚不存在的新文件。包内有选中的文件和 `return_manifest.json`，记录相对路径、大小与 SHA-256；失败运行也可以回传。

工具拒绝路径穿越、符号链接、隐藏文件及常见凭据文件名，不静默遗漏选中的文件。它不做全面内容脱敏，也不证明运行成功或科学结论正确。请在输出停止写入后打包；脚本会检查打包期间的变化，但不锁住其他程序。默认压缩级别 6，可用 `--compression-level` 选择 0 至 9。接收端运行 `python skills/com2gpt-execute/scripts/verify_return.py <ZIP路径>` 回读清单与文件内容，不解压；成功只表示传输完整性。正式 ZIP 排他原子发布；文件系统不支持相应操作时明确报错，硬中断可能留下隐藏临时包。详见 [文件与回传](docs/file-management.md)。

## 可复制的文本

- [六种常用指令与完整 Codex prompt](docs/prompt-examples.md)
- [全局 AGENTS.md 建议](templates/AGENTS.global.md)
- [项目 AGENTS.md 建议](templates/AGENTS.project.md)
- [ChatGPT 个性化建议](templates/personalization.md)
- [一份任务模板](skills/com2gpt-dispatch/assets/task.md)
- [运行记录模板](skills/com2gpt-execute/assets/run-report.md)
- [结果审阅提纲](skills/com2gpt-review/assets/review.md)

全局文本用于合并或替换你已决定更新的规则，不应层层追加同义内容。正确的默认文件名是 `AGENTS.md`；不要把普通 `agent.md` 当成必然会自动加载的文件。

## 如何检验和维护

```bash
python tools/check_repo.py
python -m unittest discover -s tests -p "test_*.py" -v
```

仓库提供技能结构与文档链接检查，以及合成数据下的文件保护、打包与回读测试。GitHub Actions 配置了 Linux、Windows、macOS 检查；以实际运行记录判断状态。行为场景和实际试用范围见 [技能验证](evals/README.md)。

小修复只检查受影响部分。新增规则先确认它能解决反复出现的真实问题；删除或收窄过时规则，避免把工作规范发展成新的负担。贡献方式见 [维护说明](CONTRIBUTING.md)，变更见 [CHANGELOG](CHANGELOG.md)。

公开内容仅包含通用工作方法、占位和合成示例，不含个人项目记录、未公开研究、账户信息或真实设备路径。
