# Social Trends Parser

Щотижневий production-ready пайплайн для збору популярних постів з **Threads** (профілі + теми) та опційно **Twitter/X**, збереження в **Google Sheets** і генерації аналітичного підсумку через **Claude Code CLI**.

## Що робить система

1. Запускає Apify actors для Threads профілів і тем.
2. Опційно запускає Twitter/X actor (якщо заданий `APIFY_TWITTER_ACTOR_ID`).
3. Нормалізує пости в єдиний формат, фільтрує за останні N днів.
4. Дедуплікує та сортує за `popularity_score`.
5. Для Claude відбирає **топ-N постів з кожної теми** (`TOP_POSTS_PER_TOPIC`, за замовч. 10) і для Threads — пости з **профілів** (до `MAX_PROFILE_POSTS_FOR_ANALYSIS`). X — лише теми пошуку.
6. Записує в Google Sheets **по 2 аркуші на канал** (пост + summary):
   - **Threads UKR:** `selected_posts_threads_ukr`, `weekly_summary_threads_ukr`
   - **X UKR:** `selected_posts_x_ukr`, `weekly_summary_x_ukr`
   - **Threads EN (US):** `selected_posts_threads_en`, `weekly_summary_threads_en` (`ENABLE_THREADS_EN=true`)
   - **X EN (US):** `selected_posts_x_en`, `weekly_summary_x_en` (`ENABLE_X_EN=true` + `APIFY_TWITTER_ACTOR_ID`)
7. **Claude** (`claude -p`):
   - **Threads UKR:** 3 виклики — `weekly_topics_analysis.md` → `weekly_profiles_analysis.md` → `weekly_final_synthesis.md` (11 колонок summary).
   - **X UKR:** **1 виклик** — `weekly_x_analysis.md` (лише теми пошуку, без профілів; той самий формат `<<<SECTION:01>>>` … `11`).

## Структура

```
social-trends-parser/
  main.py
  config/sources.yaml          # профілі та теми
  config/actor_inputs.yaml     # шаблони input для Apify actors
  src/                         # логіка пайплайну
  prompts/weekly_topics_analysis.md      # Threads: етап 1
  prompts/weekly_profiles_analysis.md    # Threads: етап 2
  prompts/weekly_final_synthesis.md      # Threads UKR: етап 3
  prompts/weekly_*_en.md                 # Threads EN: ті самі 3 етапи, звіт UA
  prompts/weekly_x_analysis.md           # X UKR: 1 етап → 11 розділів
  prompts/weekly_x_analysis_en.md        # X EN: 1 етап, звіт UA
  src/post_selection.py
  tests/
  .github/workflows/weekly-social-trends.yml
```

## Локальне встановлення

```bash
cd social-trends-parser
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# заповніть .env
```

### Node.js + Claude Code CLI

```bash
npm install -g @anthropic-ai/claude-code
claude setup-token
```

Токен збережіть у `CLAUDE_CODE_OAUTH_TOKEN`.

## Змінні середовища

Див. `.env.example`. Обов’язкові:

| Змінна | Опис |
|--------|------|
| `APIFY_TOKEN` | Токен Apify |
| `APIFY_THREADS_PROFILES_ACTOR_ID` | `TR76ZDuXcnEjKLM02` |
| `APIFY_THREADS_TOPICS_ACTOR_ID` | `FP43CZrdHtiSNn4SY` |
| `CLAUDE_CODE_OAUTH_TOKEN` | OAuth для Claude Code |
| `CLAUDE_MODEL` | напр. `claude-sonnet-4-6` |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | ID таблиці |
| `GOOGLE_SERVICE_ACCOUNT_JSON_BASE64` | Service account JSON у base64 |

Опційні: `APIFY_TWITTER_ACTOR_ID` ([Tweet Scraper V2](https://apify.com/apidojo/tweet-scraper) `61RPP7dywgiy0JPD0`, `tweetLanguage: uk`), `MAX_POSTS_PER_SOURCE`, `TOP_POSTS_PER_TOPIC`, `DAYS_BACK`, `REPORT_TIMEZONE`, `DRY_RUN`, імена листів `GOOGLE_SHEET_*` (див. `.env.example`).

### Період звіту

Скрипт збирає пости за **попередній повний календарний тиждень** (понеділок 00:00 — неділя 23:59:59 у `REPORT_TIMEZONE`, за замовчуванням `Europe/Kyiv`), а не ковзні «останні 7 днів від зараз».

Приклад: запуск у понеділок 9 червня о 06:00 → період **2–8 червня**.

## Apify

1. Отримайте токен: [Apify Console → Integrations](https://console.apify.com/account/integrations).
2. Перевірте **input schema** кожного actor у консолі:
   - [Threads profiles](https://console.apify.com/actors/TR76ZDuXcnEjKLM02/input)
   - [Threads topics](https://console.apify.com/actors/FP43CZrdHtiSNn4SY/input)
3. Поточні поля (вже налаштовано в `config/actor_inputs.yaml`):

   **Profiles** [TR76ZDuXcnEjKLM02](https://console.apify.com/actors/TR76ZDuXcnEjKLM02/input):
   - `usernames` — без `@` (збираються з URL у `sources.yaml`)
   - `maxPostsPerProfile` ← `MAX_POSTS_PER_SOURCE`
   - `includeProfileInfo`, `proxyConfiguration`

   **Topics** [FP43CZrdHtiSNn4SY](https://console.apify.com/actors/FP43CZrdHtiSNn4SY/input):
   - `searchQuery` — один запит на run (кожен рядок з `threads_topics` = окремий запуск actor)
   - `maxPosts` ← `MAX_POSTS_PER_SOURCE`
   - `sort`: `top`
   - `after` / `before` — попередній тиждень (YYYY-MM-DD, `REPORT_TIMEZONE`):
     - `after` = понеділок (нижня межа, пости після цієї дати)
     - `before` = неділя (верхня межа, пости до цієї дати)

4. Списки профілів (URL) і тем — у **`config/sources.yaml`**.

## Google Sheets

1. Створіть Google Cloud project і **Service Account**.
2. Увімкніть **Google Sheets API**.
3. Завантажте JSON ключ service account.
4. Створіть Google Sheet і **поділіться** на email service account (роль Editor).
5. Закодуйте JSON у base64:

```bash
# Linux/macOS
base64 -w 0 service-account.json

# PowerShell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("service-account.json"))
```

6. Вставте результат у `GOOGLE_SERVICE_ACCOUNT_JSON_BASE64`.

Листи створюються автоматично (імена з ENV, **окремо на канал**).

| Канал | Аркуші |
|-------|--------|
| Threads UKR | `selected_posts_threads_ukr`, `weekly_summary_threads_ukr` (11 колонок summary) |
| X UKR | `selected_posts_x_ukr`, `weekly_summary_x_ukr` |

**X UKR:** 10 UA-запитів у `twitter_x_ukr`, топ-6 на тему (`X_TOP_POSTS_PER_TOPIC=6`), вікно 30 днів (`TWITTER_X_DAYS_BACK=30`), фільтри: `lang:uk`, без replies, ≥10 лайків **або** ≥3 репости.

Тест лише X UKR: `python scripts/run_x_ukr_only.py`

**X EN (US):** 3 теми пошуку + 5 профілів (`twitter_x_en`, `twitter_x_profiles_en`), топ-6 на тему/профіль (`X_TOP_POSTS_PER_TOPIC`). `ENABLE_X_EN=true`, потім:

```bash
python scripts/run_x_en_only.py
python scripts/run_x_en_collect_only.py   # без Claude
python scripts/rerun_claude_summary.py --channel x_en
```

Threads EN (US, звіт UA): у `.env` встановіть `ENABLE_THREADS_EN=true`, потім:

```bash
python scripts/run_threads_en_only.py
```

Перезапуск Claude без Apify: `python scripts/rerun_claude_summary.py --channel threads_en`

Перезапуск Claude з Sheets (без Apify):
```bash
python scripts/rerun_claude_summary.py --channel threads_ukr
python scripts/rerun_claude_summary.py --channel x_ukr
```

## Запуск

```bash
# повний пайплайн
python main.py

# без запису в Sheets і без Claude
DRY_RUN=true python main.py

# тести
pytest -q
```

## GitHub Actions

Workflow: `.github/workflows/weekly-social-trends.yml`

- Корінь репозиторію — **`social-trends-parser/`** (не батьківська папка)
- Щопонеділка о **06:00 Europe/Kyiv**, timeout **180 хв**
- За замовчуванням у CI: **4 канали** (UKR + EN), якщо не вимкнути через Variables
- Ручний запуск: **Actions → Weekly Social Trends Parser → Run workflow**

Покрокова інструкція: **[GITHUB_SETUP.md](GITHUB_SETUP.md)**.

### GitHub Secrets

| Secret | Опис |
|--------|------|
| `APIFY_TOKEN` | Apify API token |
| `CLAUDE_CODE_OAUTH_TOKEN` | Claude Code OAuth |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | ID таблиці |
| `GOOGLE_SERVICE_ACCOUNT_JSON_BASE64` | Base64 JSON service account |

### GitHub Variables

| Variable | Приклад |
|----------|---------|
| `APIFY_THREADS_PROFILES_ACTOR_ID` | `TR76ZDuXcnEjKLM02` |
| `APIFY_THREADS_TOPICS_ACTOR_ID` | `FP43CZrdHtiSNn4SY` |
| `APIFY_TWITTER_ACTOR_ID` | `61RPP7dywgiy0JPD0` |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` |
| `ENABLE_THREADS_EN` | `true` / `false` |
| `ENABLE_X_EN` | `true` / `false` |
| `TOP_POSTS_PER_TOPIC`, `TWITTER_X_DAYS_BACK`, … | див. `GITHUB_SETUP.md` |

## Канали (розділення Threads / X)

| Шар | Threads UKR | Threads EN | X UKR | X EN |
|-----|-------------|------------|-------|------|
| Джерела | profiles + topics | 5 проф. + 3 теми | `twitter_x_ukr` | 3 теми + 5 проф. |
| Відбір профілів | топ-80 **разом** | топ-10 **на акаунт** | — | топ-6 **на акаунт** |
| Claude | 3 промпти | 3 промпти `*_en.md` | `weekly_x_analysis.md` | `weekly_x_analysis_en.md` |

Тематичні блоки для X Claude: `config/theme_blocks.yaml` (синхронізуйте з `sources.yaml`).

Пошукові ключі Apify нормалізуються до запитів з YAML (суфікс `-filter:replies`, fuzzy match) — див. `normalize_topic_query_key()`.

Якщо `APIFY_TWITTER_ACTOR_ID` порожній — канали X **вимкнено**.

## Popularity score

```
likes * 1 + replies * 3 + comments * 3 + reposts * 5 + quotes * 4 + views * 0.01
```

## Посилання

- [Apify Python client](https://docs.apify.com/api/client/python)
- [Google Sheets API](https://developers.google.com/sheets/api)
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code)
