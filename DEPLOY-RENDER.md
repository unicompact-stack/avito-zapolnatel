# Инструкция: Деплой Avito-заполнятора на Render

## Что делаем
Деплоим Python-веб-приложение на Render.com с публичным URL.

## Шаг 1: GitHub
1. Открой https://github.com/new
2. Repository name: `avito-zapolnatel`
3. Public
4. Нажми Create repository
5. Скопируй URL репозитория

## Шаг 2: Запушь код
В терминале выполни:
```bash
cd "/mnt/c/Users/User/Pictures/ВС код/avito-zapolnatel"
git init
git remote add origin https://github.com/unicompact-stack/avito-zapolnatel.git
git config user.name "TaskMaster Bot"
git config user.email "bot@taskmaster.local"
git add .
git commit -m "deploy: initial commit for Render"
git branch -M main
git push -u origin main
```

## Шаг 3: Render
1. Открой https://dashboard.render.com
2. Зарегистрируйся через GitHub
3. Нажми **New +** → **Web Service**
4. Подключи GitHub-аккаунт
5. Найди репозиторий `avito-zapolnatel` → нажми **Connect**

## Шаг 4: Настройки сервиса
- **Name:** `avito-zapolnatel`
- **Runtime:** `Python`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `python server.py`
- **Instance Type:** `Free`

## Шаг 5: Переменные окружения
В блоке **Environment Variables** добавь:
- Key: `GITHUB_TOKEN`
- Value: `вставь_сюда_свой_токен_из_.env`

## Шаг 6: Запуск
1. Нажми **Create Web Service**
2. Подожди пока Render соберёт и запустит (1-3 мин)
3. Получишь URL: `https://avito-zapolnatel.onrender.com`

## Шаг 7: Проверка
Открой URL в браузере. Должен открыться интерфейс генератора объявлений.
