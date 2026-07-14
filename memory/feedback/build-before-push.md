---
name: build-before-push
description: Проверять работоспособность перед push
type: feedback
---

Всегда запускать скрипт перед пушем: `python code/avito_generator.py "тест"`

**Why:** Сломанный код в репозитории = время на откат и исправление.

**How to apply:** Перед `git push` убедиться, что генератор работает на тестовом вводе.
