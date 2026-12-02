---
name: superpowers
description: >-
  Методология разработки из obra/superpowers: brainstorming перед кодом, writing-plans,
  TDD (RED-GREEN-REFACTOR), systematic-debugging, code review, worktrees, subagent-driven
  разработка, verification-before-completion. Загружать в начале любой задачи по коду:
  «сделай/построй/почини/отрефактори/спланируй», баг, ревью, тесты, ветки, планы.
---

> obra/superpowers v7.0.1 (2ce8aa1), MIT. Файл сгенерирован `python tools/superpowers_sync.py` — руками не править, правки затрутся.

<SUBAGENT-STOP>
If you were dispatched as a subagent to execute a specific task, ignore this skill.
</SUBAGENT-STOP>

<EXTREMELY-IMPORTANT>
If you think there is even a 1% chance a skill might apply to what you are doing, you ABSOLUTELY MUST invoke the skill.

IF A SKILL APPLIES TO YOUR TASK, YOU DO NOT HAVE A CHOICE. YOU MUST USE IT.

This is not negotiable. You cannot rationalize your way out of this.
</EXTREMELY-IMPORTANT>

## The Rule

**Invoke relevant or requested skills BEFORE any response or action** — including clarifying questions, exploring the codebase, or checking files. If it turns out wrong for the situation, you don't have to use it.

**Before entering plan mode:** if you haven't already brainstormed, invoke the brainstorming skill first.

Then announce "Using [skill] to [purpose]" and follow the skill exactly. If it has a checklist, create a todo per item.

## Skill Priority

When multiple skills apply, process skills come first — they set the approach, then implementation skills (frontend-design, etc.) carry it out. Brainstorming and systematic-debugging are Superpowers' most common process skills, but the rule holds for any of them.

- "Let's build X" → superpowers:brainstorming first, then implementation skills.
- "Fix this bug" → superpowers:systematic-debugging first, then domain skills.

## Red Flags

These thoughts mean STOP—you're rationalizing:

| Thought | Reality |
|---------|---------|
| "This is just a simple question" | Questions are tasks. Check for skills. |
| "I need more context first" | Skill check comes BEFORE clarifying questions. |
| "Let me explore the codebase first" | Skills tell you HOW to explore. Check first. |
| "I can check git/files quickly" | Files lack conversation context. Check for skills. |
| "Let me gather information first" | Skills tell you HOW to gather information. |
| "This doesn't need a formal skill" | If a skill exists, use it. |
| "I remember this skill" | Skills evolve. Read current version. |
| "This doesn't count as a task" | Action = task. Check for skills. |
| "The skill is overkill" | Simple things become complex. Use it. |
| "I'll just do this one thing first" | Check BEFORE doing anything. |
| "This feels productive" | Undisciplined action wastes time. Skills prevent this. |
| "I know what that means" | Knowing the concept ≠ using the skill. Invoke it. |

## Platform Adaptation

Мы работаем не в Claude Code и не в Codex, поэтому вместо `Skill(...)`:

- **какой скилл есть** — таблица ниже и каталоги рядом с этим файлом;
- **загрузить скилл** — прочитать `SKILL.md` этого скилла (`read_file_lines`),
  путь собирается от папки этого файла: `brainstorming/SKILL.md`,
  `systematic-debugging/SKILL.md` и т.д.;
- **объявить** — «Использую [скилл] для [цель]» и дальше идти по тексту скилла;
- **чек-лист** — если в скилле он есть, завести пункт на каждый шаг;
- **субагенты** — `agentic_find` (поиск/параллельные запросы), `dispatching-parallel-agents`
  и `subagent-driven-development` читать с поправкой: своего Task-тула нет,
  задачи уходят через `agentic_find` / shell;
- **вложенные ссылки** внутри скиллов (`references/*.md`, `scripts/*`, `../<скилл>/…`)
  разрешаются от папки самого скилла — структура сохранена один-в-один с upstream.

Правила проекта (`AGENTS.md`) важнее скиллов: автономность и «делать, а не описывать»
там уже прописаны, brainstorming не должен превращаться в допрос пользователя
в простых задачах.

## User Instructions

User instructions (CLAUDE.md, AGENTS.md, GEMINI.md, etc, direct requests) take precedence over skills, which in turn override default behavior. Only skip skill workflows or instructions when your human partner has explicitly told you to.

## Индекс скиллов

Пути — от папки этого файла (`.agents/skills/superpowers/`).

| Скилл | Файл | Когда |
|---|---|---|
| `brainstorming` | `brainstorming/SKILL.md` | You MUST use this before any creative work - creating features, building components, adding functionality, modifying behavior, or planning anything n… |
| `diagnosing-superpowers` | `diagnosing-superpowers/SKILL.md` | Use when a superpowers session went wrong and your human partner wants to know why — repeated work, ignored plans, stumbles, poor results, a skill th… |
| `dispatching-parallel-agents` | `dispatching-parallel-agents/SKILL.md` | Use when facing 2+ independent tasks that can be worked on without shared state or sequential dependencies |
| `executing-plans` | `executing-plans/SKILL.md` | Use when executing an implementation plan in the current session as the implementer yourself — your human partner chose inline execution, or no subag… |
| `finishing-a-development-branch` | `finishing-a-development-branch/SKILL.md` | Use when implementation is complete, all tests pass, and you need to decide how to integrate the work |
| `receiving-code-review` | `receiving-code-review/SKILL.md` | Use when receiving code review feedback, before implementing suggestions, especially if feedback seems unclear or technically questionable - requires… |
| `requesting-code-review` | `requesting-code-review/SKILL.md` | Use when completing tasks, implementing major features, or before merging to verify work meets requirements |
| `subagent-driven-development` | `subagent-driven-development/SKILL.md` | Use when executing implementation plans with independent tasks in the current session |
| `systematic-debugging` | `systematic-debugging/SKILL.md` | Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes |
| `test-driven-development` | `test-driven-development/SKILL.md` | Use when implementing any feature or bugfix, before writing implementation code |
| `using-git-worktrees` | `using-git-worktrees/SKILL.md` | Use when starting feature work that needs isolation from current workspace or before executing implementation plans - ensures an isolated workspace e… |
| `using-superpowers` | `using-superpowers/SKILL.md` | Use when starting any conversation - establishes how to find and use skills, requiring skill invocation before ANY response including clarifying ques… |
| `verification-before-completion` | `verification-before-completion/SKILL.md` | Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirmin… |
| `writing-plans` | `writing-plans/SKILL.md` | Use when you have a spec or requirements for a multi-step task, before touching code |
| `writing-skills` | `writing-skills/SKILL.md` | Use when creating new skills, editing existing skills, or verifying skills work before deployment |
