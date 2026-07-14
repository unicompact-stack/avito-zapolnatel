#!/usr/bin/env python3
"""
avito_images.py — Генератор и поисковик картинок для объявлений Avito
Два режима:
  - generate: Pollinations.ai (бесплатно, без VPN, AI-генерация)
  - search: Bing Image Search (реальные фото из интернета)

Использование:
    python avito_images.py output/колёса-R17.md --all
    python avito_images.py output/колёса-R17.md --search --all
    python avito_images.py --prompt "колёса R17 на белом фоне"
    python avito_images.py --search --query "колёса R17" --count 5
"""
import argparse
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, quote_plus

import requests

SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR.parent / "code" / "output"
IMAGES_DIR = SCRIPT_DIR.parent / "code" / "images"

POLLINATIONS_URL = "https://image.pollinations.ai/prompt/{prompt}?width=1024&height=768&seed={seed}&nologo=true"
BING_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# Russian → English for Pollinations (doesn't handle Cyrillic well)
RU_EN = {
    "колёса": "wheel rims", "колесо": "wheel", "шины": "tires",
    "на белом фоне": "on white background", "студийное освещение": "studio lighting",
    "профессиональное фото": "professional photo", "общий вид": "full view",
    "детали": "details", "крупным планом": "close-up", "крупные планы": "close-ups",
    "упаковка": "packaging", "комплектация": "complete set",
    "процесс установки": "installation process", "на автомобиле": "on car",
    "интерьер": "interior", "светлый фон": "light background", "уютно": "cozy",
}


def translate_to_en(prompt: str) -> str:
    result = prompt
    for ru, en in sorted(RU_EN.items(), key=lambda x: -len(x[0])):
        result = result.replace(ru, en)
    cyrillic = sum(1 for c in result if '\u0400' <= c <= '\u04ff')
    if cyrillic > len(result) * 0.2:
        result = f"product photo, {result}, high quality, commercial"
    return result


# === Bing Image Search ===

def search_images(query: str, count: int = 10) -> list[str]:
    en_query = translate_to_en(query)
    url = f"https://www.bing.com/images/search?q={quote_plus(en_query)}&form=HDRSC2"
    try:
        resp = requests.get(url, headers=BING_HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        print("  ⚠️  Таймаут поиска", file=sys.stderr)
        return []
    except requests.exceptions.ConnectionError:
        print("  ⚠️  Нет соединения с Bing", file=sys.stderr)
        return []
    except Exception as e:
        print(f"  ⚠️  Ошибка поиска: {e}", file=sys.stderr)
        return []

    murls = re.findall(r'murl&quot;:&quot;(https?://[^&]+)&quot;', resp.text)
    seen = set()
    urls = []
    for u in murls:
        if u not in seen:
            seen.add(u)
            urls.append(u)
            if len(urls) >= count:
                break
    return urls


def download_image(url: str, output_path: Path) -> bool:
    try:
        resp = requests.get(url, timeout=10, headers=BING_HEADERS, stream=True)
        resp.raise_for_status()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        return True
    except Exception as e:
        print(f"  ❌ Ошибка скачивания: {e}", file=sys.stderr)
        return False


def search_and_download(query: str, output_dir: Path, count: int = 5) -> int:
    print(f"🔍 Ищу: {query}")
    urls = search_images(query, count)
    if not urls:
        print("⚠️ Ничего не найдено")
        return 0

    print(f"Найдено {len(urls)} картинок")
    output_dir.mkdir(parents=True, exist_ok=True)
    success = 0
    for i, url in enumerate(urls, 1):
        ext_match = re.search(r"\.(jpg|jpeg|png|webp)", url)
        ext = ext_match.group(1) if ext_match else "jpg"
        filename = f"{i:02d}-{query.replace(' ', '-')[:30]}.{ext}"
        output = output_dir / filename
        if download_image(url, output):
            size_kb = output.stat().st_size // 1024
            print(f"  ✅ [{i}/{len(urls)}] {filename} ({size_kb}KB)")
            success += 1
        else:
            print(f"  ❌ [{i}/{len(urls)}] Пропущено")
    return success


def extract_prompts_from_file(file_path: Path) -> list[str]:
    content = file_path.read_text(encoding="utf-8")
    # Find lines like "1. промт" or "- промт" in image prompts section
    prompts = []
    in_prompts = False
    for line in content.split("\n"):
        if "промт" in line.lower() and "фото" in line.lower():
            in_prompts = True
            continue
        if in_prompts:
            match = re.match(r"^\d+\.\s+(.+)", line)
            if match:
                prompts.append(match.group(1).strip())
            elif line.startswith("##") or line.startswith("---"):
                break
    return prompts


def generate_image(prompt: str, output_path: Path, seed: int = 0) -> bool:
    en_prompt = translate_to_en(prompt)
    encoded_prompt = quote(en_prompt)
    url = POLLINATIONS_URL.format(prompt=encoded_prompt, seed=seed)

    try:
        resp = requests.get(url, timeout=90, stream=True)
        resp.raise_for_status()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        return True
    except requests.exceptions.Timeout:
        print(f"  ⚠️  Таймаут генерации картинки", file=sys.stderr)
        return False
    except requests.exceptions.ConnectionError:
        print(f"  ⚠️  Нет соединения с Pollinations.ai", file=sys.stderr)
        return False
    except Exception as e:
        print(f"  ❌ Ошибка: {e}", file=sys.stderr)
        return False


def format_filename(prompt: str, index: int) -> str:
    clean = re.sub(r"[^\w\s-]", "", prompt)[:40].strip().replace(" ", "-")
    return f"{index:02d}-{clean}.png"


def main():
    parser = argparse.ArgumentParser(description="Генератор и поисковик картинок для Avito")
    parser.add_argument("file", nargs="?", help="Файл объявления (.md)")
    parser.add_argument("--prompt", help="Один промт для генерации")
    parser.add_argument("--search", action="store_true", help="Искать реальные фото в интернете (вместо AI-генерации)")
    parser.add_argument("--query", help="Поисковый запрос для --search")
    parser.add_argument("--count", type=int, default=5, help="Количество картинок для поиска")
    parser.add_argument("--output", type=Path, default=IMAGES_DIR, help="Папка для картинок")
    parser.add_argument("--all", action="store_true", help="Сгенерировать/найти все промты из файла")
    parser.add_argument("--seed", type=int, default=0, help="Seed для воспроизводимости (только generate)")

    args = parser.parse_args()

    # Search mode: single query
    if args.search and args.query:
        out_dir = args.output / "search"
        success = search_and_download(args.query, out_dir, args.count)
        print(f"\n📊 Скачано: {success}/{args.count} → {out_dir}")
        return

    # Generate mode: single prompt
    if args.prompt and not args.search:
        output = args.output / format_filename(args.prompt, 1)
        print(f"🎨 Генерирую: {args.prompt}")
        if generate_image(args.prompt, output, args.seed):
            print(f"✅ Сохранено: {output}")
        return

    if not args.file:
        parser.error("Укажи файл объявления, --prompt или --search --query")

    file_path = Path(args.file)
    if not file_path.exists():
        print(f"❌ Файл не найден: {file_path}", file=sys.stderr)
        sys.exit(1)

    prompts = extract_prompts_from_file(file_path)
    if not prompts:
        print("⚠️ Промты для фото не найдены в файле", file=sys.stderr)
        sys.exit(1)

    if not args.all:
        print(f"Найдено {len(prompts)} промтов:")
        for i, p in enumerate(prompts, 1):
            print(f"  {i}. {p}")
        print("\nИспользуй --all чтобы сгенерировать/найти все")
        return

    file_stem = file_path.stem
    out_dir = args.output / file_stem

    if args.search:
        # Search mode: find real images for each prompt
        print(f"🔍 Ищу {len(prompts)} картинок для «{file_stem}»...\n")
        success = 0
        for i, prompt in enumerate(prompts, 1):
            print(f"  [{i}/{len(prompts)}] {prompt[:50]}...")
            n = search_and_download(prompt, out_dir / f"{i:02d}", count=1)
            success += n
            if i < len(prompts):
                time.sleep(1)
        print(f"\n📊 Найдено: {success}/{len(prompts)} картинок")
    else:
        # Generate mode: AI-generate images
        print(f"🎨 Генерирую {len(prompts)} картинок для «{file_stem}»...\n")
        success = 0
        for i, prompt in enumerate(prompts, 1):
            filename = format_filename(prompt, i)
            output = out_dir / filename
            print(f"  [{i}/{len(prompts)}] {prompt[:50]}...")
            if generate_image(prompt, output, args.seed + i):
                print(f"  ✅ {output}")
                success += 1
            else:
                print(f"  ❌ Не удалось")
            if i < len(prompts):
                time.sleep(1)
        print(f"\n📊 Результат: {success}/{len(prompts)} картинок")

    print(f"📁 Папка: {out_dir}")


if __name__ == "__main__":
    main()
