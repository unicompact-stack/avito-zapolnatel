#!/usr/bin/env python3
"""
avito_generator.py — LLM-генератор объявлений для Avito
По одному слову/описанию выдаёт готовый текст, промт для картинки, список полей.

Использование:
    python avito_generator.py "колёса R17"
    python avito_generator.py "репетитор по английскому" --price 1500 --city Москва
    python avito_generator.py --interactive
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
PROMPT_FILE = SCRIPT_DIR / "prompts" / "avito_expert.md"
OUTPUT_DIR = PROJECT_DIR / "code" / "output"
CACHE_DIR = PROJECT_DIR / "code" / ".cache"
CACHE_TTL = 3600 * 24  # 24 часа

# Load .env from multiple locations
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(PROJECT_DIR.parent / ".env")
load_dotenv(PROJECT_DIR.parent / "BossYoki" / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_MODELS_URL = "https://models.inference.ai.azure.com/chat/completions"
MODEL = "gpt-4o-mini"
RATE_LIMIT = 50  # máximo запросов в час
RATE_FILE = CACHE_DIR / "rate_limit.json"


# === CACHE ===

def _cache_key(text: str, kwargs: dict) -> str:
    raw = json.dumps({"text": text, **kwargs}, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(raw.encode()).hexdigest()


def cache_get(text: str, **kwargs) -> dict | None:
    key = _cache_key(text, kwargs)
    cache_file = CACHE_DIR / f"{key}.json"
    if not cache_file.exists():
        return None
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        if time.time() - data.get("ts", 0) > CACHE_TTL:
            return None
        return data.get("result")
    except (json.JSONDecodeError, KeyError):
        return None


def cache_set(text: str, kwargs: dict, result: dict):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(text, kwargs)
    cache_file = CACHE_DIR / f"{key}.json"
    cache_file.write_text(
        json.dumps({"ts": time.time(), "result": result}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# === PARSE PHOTO ===

def encode_image(image_path: str) -> str:
    """Кодирует изображение в base64."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def get_mime_type(image_path: str) -> str:
    """Определяет MIME-тип по расширению."""
    ext = Path(image_path).suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
    return mime_map.get(ext, "image/jpeg")


def parse_photo(image_path: str) -> dict:
    """
    Парсит фото товара через Vision API.
    Возвращает извлечённые характеристики.
    """
    if not GITHUB_TOKEN:
        print("⚠️  GITHUB_TOKEN не найден — пропускаем парсинг фото", file=sys.stderr)
        return {}

    image_path = str(Path(image_path).resolve())
    if not Path(image_path).exists():
        print(f"⚠️  Файл не найден: {image_path}", file=sys.stderr)
        return {}

    print(f"📷 Анализирую фото: {Path(image_path).name}...")

    base64_image = encode_image(image_path)
    mime_type = get_mime_type(image_path)

    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "gpt-4o",
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Проанализируй фото товара для продажи на Авито. "
                            "Извлеки ВСЕ видимые характеристики.\n\n"
                            "Ответ СТРОГО в JSON:\n"
                            "{\n"
                            '  "category": "продажа|услуги|аренда",\n'
                            '  "item_name": "название товара",\n'
                            '  "brand": "марка (если видно)",\n'
                            '  "model": "модель (если видно)",\n'
                            '  "condition": "состояние: новое/б/у/отличное/хорошее/удовлетворительное",\n'
                            '  "specs": ["характеристика1", "характеристика2", ...],\n'
                            '  "defects": ["дефект1", ...] или [],\n'
                            '  "color": "цвет",\n'
                            '  "dimensions": "размеры если видно"\n'
                            "}"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{base64_image}"},
                    },
                ],
            }
        ],
        "max_tokens": 500,
    }

    try:
        resp = requests.post(GITHUB_MODELS_URL, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        raw = data["choices"][0]["message"]["content"]

        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            result = json.loads(json_match.group())
            print(f"✅ Найдено: {result.get('item_name', '?')}, {result.get('brand', '?')}")
            return result
    except Exception as e:
        print(f"⚠️  Ошибка парсинга фото: {e}", file=sys.stderr)

    return {}


# === RATE LIMITING ===

def check_rate_limit() -> bool:
    """Проверяет лимит 50 запросов в час. Возвращает True если можно делать запрос."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    hour_ago = now - 3600

    if RATE_FILE.exists():
        try:
            data = json.loads(RATE_FILE.read_text(encoding="utf-8"))
            timestamps = [t for t in data.get("timestamps", []) if t > hour_ago]
            if len(timestamps) >= RATE_LIMIT:
                print(f"⚠️  Лимит {RATE_LIMIT} запросов в час. Подожди.", file=sys.stderr)
                return False
            data["timestamps"] = timestamps
        except (json.JSONDecodeError, KeyError):
            data = {"timestamps": []}
    else:
        data = {"timestamps": []}

    data["timestamps"].append(now)
    RATE_FILE.write_text(json.dumps(data), encoding="utf-8")
    return True


# === FALLBACK: regex-генератор (если LLM упал) ===

CATEGORY_KEYWORDS = {
    "продажа": ["продам", "продаю", "колёса", "шины", "телефон", "ноутбук", "мебель", "одежда", "техника", "диван", "стол"],
    "услуги": ["ремонт", "репетитор", "установка", "уборка", "перевозка", "фотограф", "дизайнер", "программист"],
    "аренда": ["сдам", "аренда", "квартира", "комната", "офис", "гараж", "склад", "помещение"],
}


def detect_category(text: str) -> str:
    text_lower = text.lower()
    scores = {cat: sum(1 for kw in kws if kw in text_lower) for cat, kws in CATEGORY_KEYWORDS.items()}
    return max(scores, key=scores.get) if max(scores.values()) > 0 else "продажа"


def regex_fallback(text: str, **kwargs) -> dict:
    """Regex-генератор как fallback когда LLM недоступен."""
    category = kwargs.get("category") or detect_category(text)
    templates = {
        "продажа": lambda x: f"Продам {x}! Отличное состояние. Все вопросы по телефону.",
        "услуги": lambda x: f"Оказываю услугу: {x}. Опыт работы. Быстро и качественно. Звоните!",
        "аренда": lambda x: f"Сдаю {x}. Хорошее состояние. Подробности по телефону.",
    }
    desc = templates.get(category, templates["продажа"])(text)
    if kwargs.get("price"):
        desc += f" Цена: {kwargs['price']} руб."
    if kwargs.get("city"):
        desc += f" Город: {kwargs['city']}."

    return {
        "category": category,
        "title": f"Продам {text}" if category == "продажа" else f"{text.title()} — услуги",
        "description": desc,
        "image_prompts": [f"{text} на белом фоне", "общий вид", "детали", "процесс", "дополнительно"],
        "fields": ["Название", "Состояние", "Цена", "Город", "Контакты"],
        "price_recommendation": "Установите конкурентную цену",
        "_fallback": True,
    }


# === MAIN LOGIC ===

def load_expert_prompt() -> str:
    if PROMPT_FILE.exists():
        return PROMPT_FILE.read_text(encoding="utf-8")
    return "Ты — эксперт по Avito. Генерируй объявления по правилам."


def build_user_message(text: str, **kwargs) -> str:
    parts = [f"Создай объявление для Авито: {text}"]

    # Добавляем характеристики из фото (если есть)
    photo_data = kwargs.get("photo_data")
    if photo_data:
        parts.append("\n--- Характеристики из фото ---")
        if photo_data.get("item_name"):
            parts.append(f"Товар: {photo_data['item_name']}")
        if photo_data.get("brand"):
            parts.append(f"Марка: {photo_data['brand']}")
        if photo_data.get("model"):
            parts.append(f"Модель: {photo_data['model']}")
        if photo_data.get("condition"):
            parts.append(f"Состояние: {photo_data['condition']}")
        if photo_data.get("color"):
            parts.append(f"Цвет: {photo_data['color']}")
        if photo_data.get("dimensions"):
            parts.append(f"Размеры: {photo_data['dimensions']}")
        if photo_data.get("specs"):
            parts.append(f"Характеристики: {', '.join(photo_data['specs'])}")
        if photo_data.get("defects"):
            parts.append(f"Дефекты: {', '.join(photo_data['defects'])}")
        parts.append("--- Конец характеристик ---\n")

    # Добавляем референс (если есть)
    ref_data = kwargs.get("ref_data")
    if ref_data:
        parts.append("\n--- Референс (образец объявления) ---")
        parts.append(f"Заголовок образца: {ref_data.get('title', '—')}")
        parts.append(f"Описание образца: {ref_data.get('description', '—')[:500]}")
        if ref_data.get("specs"):
            parts.append(f"Характеристики образца: {', '.join(ref_data['specs'][:10])}")
        parts.append("Сделай объявление в ПОХОЖЕМ СТИЛЕ, но с характеристиками ТОВАРА ПОКУПАТЕЛЯ.")
        parts.append("--- Конец референса ---\n")

    if kwargs.get("price"):
        parts.append(f"Цена: {kwargs['price']} руб.")
    if kwargs.get("city"):
        parts.append(f"Город: {kwargs['city']}")
    if kwargs.get("contacts"):
        parts.append(f"Контакты: {kwargs['contacts']}")
    if kwargs.get("description"):
        parts.append(f"Доп. описание: {kwargs['description']}")
    if kwargs.get("category"):
        parts.append(f"Категория: {kwargs['category']}")
    parts.append(
        "\nОтвет СТРОГО в формате JSON:\n"
        "{\n"
        '  "category": "продажа|услуги|аренда",\n'
        '  "title": "заголовок 30-60 символов",\n'
        '  "description": "описание по структуре",\n'
        '  "image_prompts": ["промт1", "промт2", "промт3", "промт4", "промт5"],\n'
        '  "fields": ["поле1", "поле2", ...],\n'
        '  "price_recommendation": "рекомендация по цене"\n'
        "}"
    )
    return "\n".join(parts)


def call_llm(system_prompt: str, user_message: str) -> str:
    if not GITHUB_TOKEN:
        raise ValueError("GITHUB_TOKEN не найден в .env")

    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.7,
        "max_tokens": 1000,
    }

    resp = requests.post(GITHUB_MODELS_URL, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def parse_llm_response(raw: str) -> dict:
    # Try to extract JSON from response
    json_match = re.search(r"\{[\s\S]*\}", raw)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    # Fallback: parse as text
    return {
        "category": "продажа",
        "title": raw.split("\n")[0][:60] if raw else "Объявление",
        "description": raw,
        "image_prompts": [
            "товар на белом фоне",
            "общий вид",
            "детали",
            "процесс использования",
            "дополнительно",
        ],
        "fields": ["Название", "Состояние", "Цена", "Город", "Контакты"],
        "price_recommendation": "Установите конкурентную цену",
    }


def validate(result: dict) -> list[str]:
    errors = []

    title = result.get("title", "")
    if len(title) < 10:
        errors.append(f"Заголовок слишком короткий ({len(title)} символов)")
    if len(title) > 60:
        errors.append(f"Заголовок слишком длинный ({len(title)} символов)")
    if title.isupper():
        errors.append("Заголовок в капсе — Авито не любит")
    if "!!!" in title or "!" in title:
        errors.append("Заголовок с восклицаниями — выглядит как спам")

    desc = result.get("description", "")
    if len(desc) < 20:
        errors.append("Описание слишком короткое")

    prompts = result.get("image_prompts", [])
    if len(prompts) < 3:
        errors.append(f"Мало промтов для фото ({len(prompts)}, нужно 3+)")

    return errors


def format_output(result: dict, user_input: str) -> str:
    lines = []
    lines.append(f"# Объявление: {user_input}")
    lines.append(f"**Категория:** {result.get('category', '—')}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Заголовок")
    lines.append(result.get("title", "—"))
    lines.append("")
    lines.append("## Описание")
    lines.append(result.get("description", "—"))
    lines.append("")
    lines.append("## Промты для фото")
    for i, prompt in enumerate(result.get("image_prompts", []), 1):
        lines.append(f"{i}. {prompt}")
    lines.append("")
    lines.append("## Поля для заполнения")
    for field in result.get("fields", []):
        # Clean up field if LLM already added formatting
        clean_field = re.sub(r":\s*_{3,}.*$", "", field).strip()
        lines.append(f"- [ ] {clean_field}: ___________")
    lines.append("")
    if result.get("price_recommendation"):
        lines.append("## Рекомендация по цене")
        lines.append(result["price_recommendation"])
        lines.append("")
    lines.append("---")
    if result.get("_fallback"):
        lines.append("*Сгенерировано regex-генератором (LLM недоступен)*")
    else:
        lines.append("*Сгенерировано avito_generator.py (LLM)*")
    return "\n".join(lines)


def save_output(text: str, user_input: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^\w\s-]", "", user_input)[:30].strip().replace(" ", "-")
    out_file = OUTPUT_DIR / f"{safe_name}.md"
    out_file.write_text(text, encoding="utf-8")
    return out_file


def generate(user_input: str, **kwargs) -> dict:
    # 1. Check cache
    cached = cache_get(user_input, **kwargs)
    if cached:
        print("📦 Из кеша")
        return cached

    # 2. Check rate limit
    if not check_rate_limit():
        return regex_fallback(user_input, **kwargs)

    # 3. Try LLM
    try:
        system_prompt = load_expert_prompt()
        user_message = build_user_message(user_input, **kwargs)
        raw_response = call_llm(system_prompt, user_message)
        result = parse_llm_response(raw_response)
        # 3. Save to cache
        cache_set(user_input, kwargs, result)
        return result
    except requests.exceptions.Timeout:
        print("⚠️  Таймаут LLM — используем regex-генератор", file=sys.stderr)
    except requests.exceptions.ConnectionError:
        print("⚠️  Нет соединения — используем regex-генератор", file=sys.stderr)
    except requests.exceptions.HTTPError as e:
        print(f"⚠️  Ошибка API ({e}) — используем regex-генератор", file=sys.stderr)
    except Exception as e:
        print(f"⚠️  Неожиданная ошибка: {e} — используем regex-генератор", file=sys.stderr)

    # 4. Fallback to regex
    return regex_fallback(user_input, **kwargs)


def interactive_mode():
    print("=== LLM-Генератор объявлений для Avito ===\n")

    text = input("Что продаёте/сдаёте/предлагаете? > ").strip()
    if not text:
        print("Ошибка: нужно описание!")
        return

    price = input("Цена (руб.) или Enter: > ").strip()
    city = input("Город или Enter: > ").strip()
    contacts = input("Контакты или Enter: > ").strip()
    description = input("Доп. описание или Enter: > ").strip()

    kwargs = {}
    if price:
        kwargs["price"] = price
    if city:
        kwargs["city"] = city
    if contacts:
        kwargs["contacts"] = contacts
    if description:
        kwargs["description"] = description

    print("\nГенерирую через LLM...")
    result = generate(text, **kwargs)

    errors = validate(result)
    if errors:
        print("\n⚠ Предупреждения:")
        for e in errors:
            print(f"  - {e}")

    output = format_output(result, text)
    print("\n" + "=" * 50)
    print(output)
    print("=" * 50)

    path = save_output(output, text)
    print(f"\nСохранено: {path}")


def main():
    parser = argparse.ArgumentParser(description="LLM-генератор объявлений для Avito")
    parser.add_argument("text", nargs="?", default=None, help="Описание товара/услуги")
    parser.add_argument("--interactive", "-i", action="store_true", help="Интерактивный режим")
    parser.add_argument("--category", choices=["продажа", "услуги", "аренда"], help="Категория")
    parser.add_argument("--price", help="Цена в рублях")
    parser.add_argument("--city", help="Город")
    parser.add_argument("--contacts", help="Контакты")
    parser.add_argument("--photo", "-p", help="Путь к фото товара (для извлечения характеристик)")
    parser.add_argument("--no-save", action="store_true", help="Не сохранять в файл")

    args = parser.parse_args()

    if args.interactive:
        interactive_mode()
        return

    if not args.text:
        parser.error("Нужно указать описание или использовать --interactive")

    kwargs = {}
    if args.price:
        kwargs["price"] = args.price
    if args.city:
        kwargs["city"] = args.city
    if args.contacts:
        kwargs["contacts"] = args.contacts
    if args.category:
        kwargs["category"] = args.category

    # Парсим фото если указано
    if args.photo:
        photo_data = parse_photo(args.photo)
        if photo_data:
            kwargs["photo_data"] = photo_data
            # Автоопределение категории из фото
            if not args.category and photo_data.get("category"):
                kwargs["category"] = photo_data["category"]
                print(f"📷 Категория из фото: {photo_data['category']}")

    print("Генерирую через LLM...")
    result = generate(args.text, **kwargs)

    errors = validate(result)
    if errors:
        print("\n⚠ Предупреждения:")
        for e in errors:
            print(f"  - {e}")

    output = format_output(result, args.text)
    print(output)

    if not args.no_save:
        path = save_output(output, args.text)
        print(f"\nСохранено: {path}")


if __name__ == "__main__":
    main()
