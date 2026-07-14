---
name: git-add-named
description: Git add поимённо, не через .
type: feedback
---

Использовать `git add <файлы>` вместо `git add .` или `git add -A`.

**Why:** Можно случайно закоммитить .env, __pycache__, временные файлы.

**How to apply:** Перед коммитом: `git status`, затем `git add` конкретных файлов.
