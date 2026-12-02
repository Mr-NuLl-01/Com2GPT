# 技术依据与适用范围

核对日期：2026-12-02。以下链接支持产品机制；Com2GPT 的目标记录、回复方式及任务模板属于本仓库提供的方法建议，并非平台强制规则。

| 内容 | 官方来源 | 本仓库的应用 |
| --- | --- | --- |
| 技能以 SKILL.md 声明名称和描述，按需读取内容；可包含脚本、参考及模板 | [Build skills](https://learn.chatgpt.com/docs/build-skills) | 每个技能独立，详细内容按任务读取 |
| Codex 本地技能可位于项目 `.agents/skills/` 或用户 `~/.agents/skills/`；同名技能不会合并 | [技能加载位置](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) | 选择一个安装范围，核对现有同名副本 |
| ChatGPT 可用 @ 选择技能；Codex CLI / IDE 可用 /skills 或 $ | [技能调用](https://learn.chatgpt.com/docs/build-skills#how-chatgpt-and-codex-use-skills) | 文档区分两类调用方式，不能将自然语言当成安装证据 |
| Codex 按作用范围读取 AGENTS.md 和适用的覆盖文件 | [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) | 全局规则保持简短，项目规则具体；PROJECT.md/STATUS.md 是本仓库约定，须由指令引导读取 |
| 自定义指令可在设置中的 Personalization 中编辑 | [ChatGPT Custom Instructions](https://help.openai.com/en/articles/8096356-chatgpt-custom-instructions) | 提供可复制文本，不宣称文档会修改账户 |
| 窄触发、按需读取、清理过时规则与明确完成范围 | [Rethinking skills and prompts](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra) | 不将大段历史约束一律追加为永久规则 |

不同客户端、安装方式与托管环境可能提供不同的技能入口。以实际可用工具、可见目录和成功回执为准。Com2GPT 不改变平台权限、不保证跨对话保存全部历史，也不自动切换模型、监控进程或同步 Git 与 Drive。它提供任务接续所需的明确材料与可复核行为。

[Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) 描述符合条件的工作空间技能入口和上传；[Build skills](https://learn.chatgpt.com/docs/build-skills) 区分独立技能与通过插件分发的技能。网页端直接导入取决于账户和客户端，仓库 URL 或对话读取不等于安装。
