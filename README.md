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

只使用当前需要的技能，不必每轮依次调用四个。

## 安装与调用

### ChatGPT

将本仓库链接交给具备技能管理能力的 ChatGPT，说明：

> 请读取 Com2GPT 的 README，安装 skills/ 下的四个技能；保留同名已有技能，发现不同版本时先说明差异。安装后核实能找到对应技能。

仓库中的文件与账户中的安装状态是两件事。本仓库本身不会自动修改账户、连接 Drive、切换模型或同步项目。已安装后可用 `@` 选择技能，也可以直接写技能名称。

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

## 两个可直接运行的小工具

需要 Python 3.10 或更新版本，无第三方依赖。下面的根目录是占位，必须换成已经确认的位置；Windows 可使用 `py -3`，macOS/Linux 通常使用 `python3`。

### 创建缺失的项目入口

```bash
python skills/com2gpt-project/scripts/init_project.py --root "<已确认的项目目录>" --name "Example"
```

默认只预览。加 `--apply` 才创建缺失的 `AGENTS.md`、`PROJECT.md`、`STATUS.md`。已有文件原样保留；模板需要根据实际信息填写，生成模板不代表项目已完成或已验证。

### 打包一轮需要回传的文件

```bash
python skills/com2gpt-execute/scripts/package_return.py --root "<已确认的项目目录>" --include "runs/round-01" "STATUS.md" --output "<项目目录外的新文件路径>/round-01.zip"
```

默认预览；加 `--apply` 才生成 ZIP。输出必须是项目根目录外尚不存在的新文件。包内有选中的文件和 `return_manifest.json`，记录相对路径、大小与 SHA-256；失败运行也可以回传。

工具拒绝路径穿越、符号链接、隐藏文件及常见凭据文件名，不静默遗漏选中的文件。它不做全面内容脱敏，也不证明运行成功或科学结论正确。请在输出停止写入后打包；脚本会检查打包期间的变化，但不锁住其他程序。详见 [文件与回传](docs/file-management.md)。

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
