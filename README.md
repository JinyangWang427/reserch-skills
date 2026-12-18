# Skills

A curated collection of reusable AI agent skills for research and presentation engineering.

个人 Skills 仓库：把可复用的科研方法论、内容组织方法和交付工作流沉淀为独立 Skill。

## Repository structure

```text
skills/
├── research-skills/
│   └── research-idea-crafting/
│       └── SKILL.md
├── ppt-skills/
│   ├── SKILL.md
│   └── references/
│       ├── source-intake-and-asset-discovery.md
│       ├── design-system-extraction.md
│       ├── story-architecture.md
│       └── visual-qa-checklist.md
└── train/
    ├── SKILL.md
    └── references/
        └── benchmark-checklist.md
```

## Skill index

| Skill | Description |
| --- | --- |
| [Research Idea Crafting](skills/research-skills/research-idea-crafting/SKILL.md) | 科研选题、创新性判断、论文 Story 构建与实验论证。 |
| [PPT Skills / Presentation Engineering](skills/ppt-skills/SKILL.md) | 适用于多种演示任务：先确定任务对应的内容主来源，搜集并核验参考内容与原始素材，针对缺口访谈用户，再完成叙事、视觉设计、可编辑制作和逐页渲染质检。 |
| [Train Speed Optimization](skills/train/SKILL.md) | 通用深度学习训练与评测全链路速度优化 Skill：训练前预热测速、数据读取与解码打满 CPU、显存/BS/bf16/算子融合打满 GPU、DDP 通信与 ETA 预估、Val/Eval 链路对齐 Train。 |

## How to use

Each skill is self-contained and has a SKILL.md entry point. Copy the relevant skill directory into the skills location supported by your agent, or provide its SKILL.md as task instructions. Reference documents linked by a skill should be kept alongside it.

新增 Skill 时，请在 skills/ 下建立独立目录，并同步更新本 README 与 skills/README.md。

---

The GitHub repository keeps its existing name for link stability; the reusable skill collection is organized under the top-level `skills/` directory.
