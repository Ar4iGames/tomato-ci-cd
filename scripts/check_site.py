"""Quality gate статического сайта «Томат».

Скрипт использует только стандартную библиотеку Python и подходит для
запуска в GitHub Actions. При обнаружении ошибки завершается с кодом 1.
"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


class SiteCheckError(Exception):
    """Ошибка проверки структуры или содержимого сайта."""


VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
REQUIRED_IDS = {"top", "pipeline", "release"}


class SiteParser(HTMLParser):
    """Собирает элементы страницы и проверяет баланс открывающих/закрывающих тегов."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.ids: set[str] = set()
        self.h1_count = 0
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if attributes.get("id"):
            self.ids.add(attributes["id"] or "")
        if tag == "h1":
            self.h1_count += 1
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))
        if dict(attrs).get("id"):
            self.ids.add(dict(attrs)["id"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"лишний закрывающий тег </{tag}>")
            return
        if self.stack[-1] != tag:
            self.errors.append(f"ожидался </{self.stack[-1]}>, получен </{tag}>")
            return
        self.stack.pop()


def _read_required(root: Path, relative: str) -> str:
    path = root / relative
    if not path.is_file():
        raise SiteCheckError(f"не найден обязательный файл {relative}")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise SiteCheckError(f"файл {relative} должен быть в кодировке UTF-8") from error


def _local_reference(reference: str) -> str | None:
    """Возвращает локальный путь без якоря или None для внешнего URL."""
    reference = reference.strip()
    if not reference or reference.startswith(("#", "mailto:", "data:")):
        return None
    parts = urlsplit(reference)
    if parts.scheme or parts.netloc:
        return None
    path = parts.path
    if not path:
        return None
    if not path or path.startswith("/"):
        raise SiteCheckError(f"недопустимая локальная ссылка {reference!r}")
    return path


def run_checks(root: Path) -> list[str]:
    """Проверяет сайт и возвращает перечень успешно пройденных проверок."""
    completed: list[str] = []
    html = _read_required(root, "index.html")
    css = _read_required(root, "style.css")
    script = _read_required(root, "app.js")

    parser = SiteParser()
    parser.feed(html)
    parser.close()
    if parser.errors:
        raise SiteCheckError("; ".join(parser.errors))
    if parser.stack:
        raise SiteCheckError(f"не закрыты теги: {', '.join(parser.stack)}")
    completed.append("HTML: все теги закрыты, вложенность корректна")

    names = [tag for tag, _ in parser.tags]
    for required in ("html", "head", "body", "header", "main", "footer", "h1", "title"):
        if required not in names:
            raise SiteCheckError(f"в разметке отсутствует обязательный элемент <{required}>")
    if parser.h1_count != 1:
        raise SiteCheckError("на странице должен быть ровно один заголовок h1")
    completed.append("HTML: присутствуют смысловые области и один h1")

    by_tag: dict[str, list[dict[str, str | None]]] = {}
    for tag, attributes in parser.tags:
        by_tag.setdefault(tag, []).append(attributes)
    html_attrs = by_tag.get("html", [{}])[0]
    if html_attrs.get("lang") != "ru":
        raise SiteCheckError("для <html> должен быть указан язык ru")
    metas = {item.get("charset", "") for item in by_tag.get("meta", [])}
    viewport = [item for item in by_tag.get("meta", []) if item.get("name") == "viewport"]
    description = [item for item in by_tag.get("meta", []) if item.get("name") == "description"]
    if "UTF-8" not in {value.upper() for value in metas}:
        raise SiteCheckError("не задана кодировка UTF-8")
    if not viewport:
        raise SiteCheckError("не задана meta viewport для адаптивной вёрстки")
    if not description or not description[0].get("content"):
        raise SiteCheckError("не заполнено meta description")
    if not by_tag.get("title") or not html.count("<title>") == 1:
        raise SiteCheckError("не задан заголовок страницы")
    completed.append("Метаданные: язык, UTF-8, viewport, description и title")

    versions = {
        value.strip()
        for value in re.findall(r"<[^>]*data-version[^>]*>([^<]+)<", html)
    }
    if len(versions) != 1:
        raise SiteCheckError("версия выпуска должна быть согласована во всех элементах data-version")
    completed.append(f"Версия выпуска: единое значение {next(iter(versions))} во всех элементах")

    stylesheets = [item.get("href", "") for item in by_tag.get("link", []) if item.get("rel") == "stylesheet"]
    if "style.css" not in stylesheets:
        raise SiteCheckError("index.html не подключает style.css")
    scripts = [item.get("src", "") for item in by_tag.get("script", []) if item.get("src")]
    if "app.js" not in scripts:
        raise SiteCheckError("index.html не подключает app.js")
    completed.append("Ресурсы: style.css и app.js подключены к странице")

    for attributes in parser.tags:
        tag, attrs = attributes
        for name in ("href", "src"):
            reference = attrs.get(name)
            if not reference:
                continue
            if reference.startswith("#"):
                if len(reference) > 1 and reference[1:] not in parser.ids:
                    raise SiteCheckError(f"якорь {reference!r} не найден")
                continue
            local = _local_reference(reference)
            if local and not (root / local).exists():
                raise SiteCheckError(f"локальный ресурс {local!r} не найден")
    for required_id in REQUIRED_IDS:
        if required_id not in parser.ids:
            raise SiteCheckError(f"не найден смысловой раздел #{required_id}")
    completed.append("Ссылки: внутренние якоря и локальные ресурсы существуют")

    if any(tag == "img" and not item.get("alt", "").strip() for tag, item in parser.tags):
        raise SiteCheckError("изображение без alt-текста")
    placeholder = re.compile(r"TODO|FIXME|lorem ipsum|PLACEHOLDER", re.IGNORECASE)
    for label, text in (("HTML", html), ("CSS", css), ("JavaScript", script)):
        if placeholder.search(text):
            raise SiteCheckError(f"в файле {label} осталась заготовка-заглушка")
    completed.append("Контент: нет незаполненных заготовок, alt-тексты заданы")

    without_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    if without_comments.count("{") != without_comments.count("}"):
        raise SiteCheckError("в style.css несбалансированы фигурные скобки")
    if "@media" not in css or "prefers-reduced-motion" not in css:
        raise SiteCheckError("в style.css не предусмотрены адаптивность или reduced motion")
    if len(css.splitlines()) < 80:
        raise SiteCheckError("style.css подозрительно короткий для оформленного сайта")
    completed.append("CSS: скобки сбалансированы, есть адаптивность и reduced motion")

    if "quality" not in _read_required(root, ".github/workflows/deploy.yml"):
        raise SiteCheckError("workflow не содержит задания quality")
    completed.append("CI: workflow содержит обязательное задание quality")

    return completed


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    try:
        completed = run_checks(root)
    except SiteCheckError as error:
        print(f"[FAIL] {error}")
        return 1
    for number, item in enumerate(completed, start=1):
        print(f"[{number:02d}] OK  {item}")
    print(f"Quality gate: PASSED ({len(completed)} groups of checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
