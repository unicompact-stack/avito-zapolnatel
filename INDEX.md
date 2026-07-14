# INDEX — Avito-заполнятор

## Статус проекта

| Фаза | Описание | Статус |
|------|----------|--------|
| Phase 0 | Структура + перенос существующего | [WIP] |
| Phase 1 | LLM-генератор (замена regex) | [ ] |
| Phase 2 | Playwright-агент (проверка на Авито) | [ ] |
| Phase 3 | Генерация картинок | [ ] |

---

## Что сделано

### Phase 0: Структура
- [x] Создана структура папок (idea/, architecture/, business/, code/)
- [x] Перенесён `avito_generator.py` (regex-based, 3/10)
- [x] Перенесены шаблоны (5 категорий)
- [x] Перенесены промты для фото (5 категорий)
- [x] Перенесены примеры объявлений
- [x] Перенесён экспертный промт (`avito-expert-prompt.md`)
- [x] Перенесён метод сборки (`avito-listing.md`)
- [x] Созданы idea-файлы (11 шт.)
- [x] Созданы architecture-файлы (4 шт.)
- [x] Созданы business-файлы (5 шт.)
- [x] Создан CLAUDE.md, .env.example, README.md

### Phase 1: LLM-генератор
- [ ] Системный промт → Python-модуль
- [ ] LLM-вызов (Groq/OpenRouter/local)
- [ ] Чек-лист перед выдачей
- [ ] Тесты (10 входов → 10 объявлений)

### Phase 2: Playwright-агент
- [ ] Парсинг выдачи Авито
- [ ] Анализ конкурентов
- [ ] Валидация объявления
- [ ] Автозаполнение формы
- [ ] Safety (CAPTCHA, rate limit, lock-файл)

### Phase 3: Генерация картинок
- [ ] Интеграция с DALL-E / Stable Diffusion
- [ ] Генерация по промтам из Phase 1

---

## Что делаем сейчас

**Текущая фаза:** Phase 0 — перенос и структура
**Следующий шаг:** заполнить idea/, architecture/, business/, перенести code/

---

## Структура файлов

```
avito-zapolnatel/
├── INDEX.md              ← Этот файл (трекинг)
├── CLAUDE.md             ← Локальные правила
├── .env.example          ← Шаблон для ключей
├── README.md             ← Описание + запуск
├── idea/                 ← Замысел проекта
│   ├── 01-idea.md
│   ├── 02-vision.md
│   ├── 03-audience.md
│   ├── 04-research.md
│   ├── 05-principles.md
│   ├── 06-capabilities.md
│   ├── 07-mvp.md
│   ├── 08-main-brick.md
│   ├── 09-risks.md
│   ├── 10-roadmap.md
│   └── 11-metrics.md
├── architecture/         ← Чертёж проекта
│   ├── главный-кирпич.md
│   ├── триггеры.md
│   ├── стек.md
│   └── безопасность.md
├── business/             ← Второй мозг
│   ├── аудитория.md
│   ├── боли.md
│   ├── решения.md
│   ├── журнал.md
│   └── шаблоны.md
└── code/                 ← Код
    ├── avito_generator.py
    ├── prompts/
    │   ├── avito_expert.py
    │   └── image_prompts/
    ├── templates/
    ├── examples/
    └── output/
```

---

## Лог изменений

| Дата | Что изменили |
|------|-------------|
| 2026-07-12 | Создан INDEX.md, структура папок |
