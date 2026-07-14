# Avito-заполнятор

Быстрое создание объявлений на Авито через AI.

> Подробная инструкция: [INSTALL.md](INSTALL.md)

## Быстрый старт

```bash
# 1. Установи зависимости
pip install -r requirements.txt

# 2. Запусти сервер
python server.py

# 3. Открой в браузере
# http://localhost:8080
```

## Терминал

```bash
# LLM-генератор
python code/avito_generator.py "колёса R17"
python code/avito_generator.py --interactive

# Картинки (AI)
python code/avito_images.py --prompt "колёса R17 на белом фоне"

# Картинки (поиск)
python code/avito_images.py --search --query "колёса R17" --count 5

# Playwright-агент
python code/avito_checker.py search "колёса R17" --city Москва
```

## Структура

```
avito-zapolnatel/
├── app.html              — веб-интерфейс (мобильный + десктоп)
├── server.py             — API-сервер
├── INDEX.html            — дашборд прогресса
├── idea/                 — замысел (11 файлов)
├── architecture/         — чертёж (4 файла)
├── business/             — второй мозг (6 файлов)
└── code/                 — код
    ├── avito_generator.py   — LLM-генератор + кеш + fallback
    ├── avito_checker.py     — Playwright-агент
    ├── avito_images.py      — генератор + поиск картинок
    ├── .cache/              — кеш LLM-результатов (24ч)
    ├── prompts/             — экспертный промт
    ├── templates/           — шаблоны
    ├── images/              — картинки
    └── output/              — объявления
```

## Фазы

| Фаза | Описание | Статус |
|------|----------|--------|
| 0 | Структура + перенос | ✅ |
| 1 | LLM-генератор | ✅ (10/10, кеш, fallback) |
| 2 | Playwright-агент | ✅ |
| 3 | Картинки (AI + поиск) | ✅ (бесплатно) |
| 4 | Веб-интерфейс | ✅ (мобильный + десктоп) |
