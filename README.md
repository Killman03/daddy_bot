# daddy_bot

Telegram-бот для подготовки публикаций: принимает текст и голосовые сообщения в личном чате, публикует результат в указанный канал или группу.

## Возможности

- Форматирует текст в 1-2 Telegram-сообщения.
- При наличии `DEEPSEEK_API_KEY` исправляет орфографию, пунктуацию и стиль через DeepSeek API.
- Без AI-ключа выполняет лёгкую локальную нормализацию пробелов, абзацев и пунктуации.
- Принимает голосовые сообщения, усиливает громкость через `ffmpeg` и отправляет в канал.
- Не использует базу данных и удаляет временные аудиофайлы после обработки.
- Поддерживает Telegram proxy через `aiogram` `AiohttpSession`.
- Запускается в Docker с non-root пользователем.

## Быстрый старт

1. Создайте `.env`:

```bash
cp .env.example .env
```

2. Заполните обязательные переменные:

```env
BOT_TOKEN=...
TARGET_CHAT_ID=@your_channel
ALLOWED_USER_IDS=123456789
ALLOW_ALL_USERS=false
```

3. Добавьте бота администратором в целевой канал или группу.

4. Запустите:

```bash
docker compose up -d --build
```

5. Посмотрите логи:

```bash
docker compose logs -f daddy-bot
```

## DeepSeek

DeepSeek необязателен. Если ключ не указан, бот продолжит работать, но исправление ошибок будет ограничено локальной нормализацией текста.

```env
DEEPSEEK_API_KEY=sk-...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## Telegram proxy

Для VPS, где прямой доступ к Telegram нестабилен, укажите прокси:

```env
TELEGRAM_PROXY_URL=socks5://user:password@host:1080
```

Также поддерживается HTTP-прокси:

```env
TELEGRAM_PROXY_URL=http://user:password@host:8080
```

## Локальная разработка

Требования: Python 3.12+. Для обработки голосовых используется системный `ffmpeg` или bundled binary из `imageio-ffmpeg`.

```bash
python -m venv .venv
. .venv/Scripts/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
ruff check .
```

Запуск без Docker:

```bash
daddy-bot
```

## Переменные окружения

- `BOT_TOKEN`: токен Telegram-бота.
- `TARGET_CHAT_ID`: канал или группа для публикаций, например `@channel` или `-100...`.
- `ALLOWED_USER_IDS`: user id администраторов через запятую.
- `ALLOW_ALL_USERS`: если `true`, публиковать сможет любой пользователь. Не рекомендуется в production.
- `TELEGRAM_PROXY_URL`: опциональный HTTP/SOCKS proxy.
- `DEEPSEEK_API_KEY`: опциональный ключ DeepSeek.
- `VOICE_VOLUME_GAIN`: множитель громкости, по умолчанию `1.8`.
- `FFMPEG_BINARY`: `auto` использует системный `ffmpeg`, если он есть, иначе bundled binary из `imageio-ffmpeg`. Можно указать явный путь.
- `TEMP_DIR`: директория временных файлов, по умолчанию `/tmp/daddy-bot`.
