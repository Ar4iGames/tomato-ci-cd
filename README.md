# ТОМАТ · CI/CD

Статический сайт-визитка, демонстрирующий непрерывную проверку и доставку
через GitHub Actions и GitHub Pages.

[![Deploy static site](https://github.com/Ar4iGames/tomato-ci-cd/actions/workflows/deploy.yml/badge.svg)](https://github.com/Ar4iGames/tomato-ci-cd/actions/workflows/deploy.yml)

**Опубликованный сайт:** <https://ar4igames.github.io/tomato-ci-cd/>

## Как устроен пайплайн

1. `git push` в `main` запускает workflow `Deploy static site`.
2. Задание `quality` устанавливает Python 3.12, прогоняет самопроверку
   валидатора и проверяет HTML, CSS, локальные ссылки, версию выпуска и workflow.
3. Задание `deploy` выполняется только после успешного `quality`, загружает
   артефакт и публикует его на GitHub Pages.

## Локальная проверка

```bash
python -m unittest discover -s tests -v
python scripts/check_site.py
```

Внешние библиотеки не требуются. Скрипт использует только стандартную
библиотеку Python.

## Индивидуальный проект

Добавлены собственный quality gate с самопроверкой, статус-бейдж workflow
в README, адаптивная вёрстка, поддержка `prefers-reduced-motion`, журнал
выпуска и версия 1.1.0, опубликованная автоматически после push.

## История выпусков

- **1.1.0** — обновление текста главной страницы, журнала выпуска и
  валидатора; workflow переведён на актуальные мажорные версии actions.
- **1.0.0** — первый выпуск, успешная проверка и публикация на GitHub Pages.

## Структура

| Путь | Назначение |
|---|---|
| `index.html` | Разметка лендинга |
| `style.css` | Оформление и адаптивные контрольные точки |
| `app.js` | Прогрессивное улучшение навигации |
| `scripts/check_site.py` | Quality gate |
| `tests/test_check_site.py` | Самопроверка quality gate |
| `.github/workflows/deploy.yml` | Проверка и доставка (actions последних версий) |

Автор: А. И. Писанов, группа 4629, 2026.
