#!/usr/bin/env python3
"""
avito_checker.py — Playwright-агент для проверки объявлений на Авито
Парсит выдачу, анализирует конкурентов, валидирует наше объявление.

Использование:
    python avito_checker.py search "колёса R17" --city Москва
    python avito_checker.py validate output/колёса-R17.md
    python avito_checker.py competitors "колёса R17" --top 5
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PwTimeout

SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR.parent / "code" / "output"
LOCK_FILE = Path("/tmp/avito_bot.stop")

# Safety: rate limit
LAST_REQUEST_TIME = 0
MIN_DELAY = 3  # seconds between requests


def check_lock():
    if LOCK_FILE.exists():
        print("🛑 Lock-файл найден — аварийная остановка", file=sys.stderr)
        sys.exit(1)


def rate_limit():
    global LAST_REQUEST_TIME
    elapsed = time.time() - LAST_REQUEST_TIME
    if elapsed < MIN_DELAY:
        time.sleep(MIN_DELAY - elapsed)
    LAST_REQUEST_TIME = time.time()


def detect_captcha(page) -> bool:
    captcha_selectors = [
        "text=Подтвердите, что вы не робот",
        "text=Проверка по капче",
        ".captcha",
        "#captcha",
        "iframe[src*='captcha']",
    ]
    for sel in captcha_selectors:
        try:
            if page.locator(sel).count() > 0:
                return True
        except Exception:
            pass
    return False


def search_avito(query: str, city: str = "", top: int = 10) -> list[dict]:
    check_lock()
    rate_limit()

    url = f"https://www.avito.ru/all/{query.replace(' ', '_')}"
    if city:
        url = f"https://www.avito.ru/{city.lower()}/{query.replace(' ', '_')}"

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
        )
        page = context.new_page()

        try:
            page.goto(url, timeout=30000)
            page.wait_for_load_state("domcontentloaded")

            if detect_captcha(page):
                print("⚠️ CAPTCHA обнаружена — пропускаем", file=sys.stderr)
                browser.close()
                return results

            # Parse listings
            items = page.locator("[data-marker='item']").all()[:top]

            for item in items:
                try:
                    title_el = item.locator("[itemprop='name']")
                    title = title_el.inner_text() if title_el.count() > 0 else ""

                    price_el = item.locator("[itemprop='price']")
                    price = price_el.get_attribute("content") if price_el.count() > 0 else ""

                    link_el = item.locator("a[itemprop='url']")
                    link = link_el.get_attribute("href") if link_el.count() > 0 else ""

                    if title:
                        results.append({
                            "title": title.strip(),
                            "price": price,
                            "link": f"https://www.avito.ru{link}" if link and not link.startswith("http") else link,
                        })
                except Exception:
                    continue

        except PwTimeout:
            print("⚠️ Таймаут загрузки страницы", file=sys.stderr)
        except Exception as e:
            print(f"⚠️ Ошибка: {e}", file=sys.stderr)
        finally:
            browser.close()

    return results


def analyze_competitors(results: list[dict]) -> dict:
    if not results:
        return {"count": 0, "avg_price": 0, "titles": []}

    prices = []
    for r in results:
        try:
            p = int(re.sub(r"[^\d]", "", r.get("price", "")))
            if p > 0:
                prices.append(p)
        except (ValueError, TypeError):
            pass

    avg_price = sum(prices) // len(prices) if prices else 0

    return {
        "count": len(results),
        "avg_price": avg_price,
        "min_price": min(prices) if prices else 0,
        "max_price": max(prices) if prices else 0,
        "titles": [r["title"] for r in results],
    }


def validate_listing(file_path: Path) -> dict:
    if not file_path.exists():
        return {"error": f"Файл не найден: {file_path}"}

    content = file_path.read_text(encoding="utf-8")
    issues = []

    # Check title
    title_match = re.search(r"## Заголовок\n(.+)", content)
    if title_match:
        title = title_match.group(1).strip()
        if len(title) < 10:
            issues.append(f"Заголовок слишком короткий ({len(title)} символов)")
        if len(title) > 60:
            issues.append(f"Заголовок слишком длинный ({len(title)} символов)")
        if title.isupper():
            issues.append("Заголовок в капсе")
        if "!!!" in title:
            issues.append("Заголовок с восклицаниями")
    else:
        issues.append("Заголовок не найден")

    # Check description
    desc_match = re.search(r"## Описание\n(.+?)(?=\n##|\n---|\Z)", content, re.DOTALL)
    if desc_match:
        desc = desc_match.group(1).strip()
        if len(desc) < 20:
            issues.append(f"Описание слишком короткое ({len(desc)} символов)")
        if re.search(r"\+?\d[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}", desc):
            issues.append("Контакты в тексте — Авито может заблокировать")
    else:
        issues.append("Описание не найдено")

    # Check photo prompts
    prompts = re.findall(r"^\d+\.\s+(.+)", content, re.MULTILINE)
    if len(prompts) < 3:
        issues.append(f"Мало промтов для фото ({len(prompts)}, нужно 3+)")

    return {
        "file": str(file_path),
        "issues": issues,
        "passed": len(issues) == 0,
    }


def format_competitors(results: list[dict], analysis: dict) -> str:
    lines = []
    lines.append(f"# Анализ конкурентов: {analysis['count']} объявлений")
    lines.append("")

    if analysis["avg_price"]:
        lines.append(f"**Средняя цена:** {analysis['avg_price']:,} руб.")
        lines.append(f"**Диапазон:** {analysis['min_price']:,} — {analysis['max_price']:,} руб.")
        lines.append("")

    lines.append("## ТОП заголовки")
    for i, title in enumerate(analysis.get("titles", []), 1):
        lines.append(f"{i}. {title}")

    lines.append("")
    lines.append("## Сырые данные")
    for r in results:
        price = f"{int(r['price']):,} руб." if r.get("price") else "—"
        lines.append(f"- **{r['title']}** — {price}")
        if r.get("link"):
            lines.append(f"  {r['link']}")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Playwright-агент для Авито")
    sub = parser.add_subparsers(dest="command")

    # Search
    sp_search = sub.add_parser("search", help="Поиск объявлений на Авито")
    sp_search.add_argument("query", help="Поисковый запрос")
    sp_search.add_argument("--city", default="", help="Город")
    sp_search.add_argument("--top", type=int, default=10, help="Количество результатов")
    sp_search.add_argument("--output", help="Файл для сохранения")

    # Competitors
    sp_comp = sub.add_parser("competitors", help="Анализ конкурентов")
    sp_comp.add_argument("query", help="Поисковый запрос")
    sp_comp.add_argument("--city", default="", help="Город")
    sp_comp.add_argument("--top", type=int, default=10, help="Количество результатов")

    # Validate
    sp_val = sub.add_parser("validate", help="Валидация объявления")
    sp_val.add_argument("file", help="Путь к файлу объявления")

    args = parser.parse_args()

    if args.command == "search":
        print(f"🔍 Ищу: {args.query} в {args.city or 'все города'}...")
        results = search_avito(args.query, args.city, args.top)
        analysis = analyze_competitors(results)
        output = format_competitors(results, analysis)
        print(output)

        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
            print(f"\nСохранено: {args.output}")

    elif args.command == "competitors":
        print(f"📊 Анализ конкурентов: {args.query}...")
        results = search_avito(args.query, args.city, args.top)
        analysis = analyze_competitors(results)
        print(format_competitors(results, analysis))

    elif args.command == "validate":
        result = validate_listing(Path(args.file))
        if result.get("error"):
            print(f"❌ {result['error']}")
        elif result["passed"]:
            print("✅ Объявление прошло валидацию!")
        else:
            print("⚠️ Проблемы:")
            for issue in result["issues"]:
                print(f"  - {issue}")

    else:
        parser.print_help()


def parse_avito_listing(url: str) -> dict:
    """Парсит конкретное объявление на Авито по ссылке."""
    check_lock()
    rate_limit()

    result = {
        "url": url,
        "title": "",
        "description": "",
        "price": "",
        "specs": [],
        "images": [],
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
        )
        page = context.new_page()

        try:
            page.goto(url, timeout=30000)
            page.wait_for_load_state("domcontentloaded")

            if detect_captcha(page):
                print("⚠️ CAPTCHA — не могу спарсить", file=sys.stderr)
                browser.close()
                return result

            # Title
            try:
                title_el = page.locator("[data-marker='item-view/item-title']")
                if title_el.count() > 0:
                    result["title"] = title_el.inner_text().strip()
            except Exception:
                pass

            # Price
            try:
                price_el = page.locator("[data-marker='item-view/item-price']")
                if price_el.count() > 0:
                    result["price"] = price_el.inner_text().strip()
            except Exception:
                pass

            # Description
            try:
                desc_el = page.locator("[data-marker='item-view/item-description']")
                if desc_el.count() > 0:
                    result["description"] = desc_el.inner_text().strip()
            except Exception:
                pass

            # Specs (характеристики)
            try:
                spec_rows = page.locator("[data-marker='item-view/item-params'] tr, [data-marker='item-view/item-params'] li").all()
                for row in spec_rows:
                    text = row.inner_text().strip()
                    if text and ":" in text:
                        result["specs"].append(text)
            except Exception:
                pass

            # Images
            try:
                img_els = page.locator("[data-marker='item-view-image'] img, .image-gallery-zoom img").all()
                for img in img_els[:5]:
                    src = img.get_attribute("src")
                    if src:
                        result["images"].append(src)
            except Exception:
                pass

        except PwTimeout:
            print("⚠️ Таймаут", file=sys.stderr)
        except Exception as e:
            print(f"⚠️ Ошибка: {e}", file=sys.stderr)
        finally:
            browser.close()

    return result


if __name__ == "__main__":
    main()
