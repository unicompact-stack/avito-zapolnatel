---
name: no-env-commit
description: Никогда не коммитить .env
type: feedback
---

Файл .env с API-ключами не должен попасть в git.

**Why:** Утечка ключей = блокировка аккаунта, расход средств.

**How to apply:** Проверять .gitignore перед пушем. Если .env в staged — `git reset HEAD .env`.
