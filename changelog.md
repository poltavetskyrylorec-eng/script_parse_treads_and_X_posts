# Changelog — social-trends-parser

Короткий журнал змін за датами (з переписки та прогонів).

---

## 2026-06-01 (рев’ю-фікси)

### Виправлено / покращено
- `normalize_topic_query_key()` — пости не губляться через `-filter:replies` / інший `searchTerm` від Apify.
- `select_profiles_for_channel()` — єдина політика профілів (pipeline + rerun).
- `config/theme_blocks.yaml` + `src/theme_config.py` — блоки Claude для X без хардкоду в Python.
- `main.py` — exit 1 лише якщо канал з помилкою або Claude реально падав (`claude_attempted`).
- CI: `pytest` перед `main.py`; явно `ENABLE_THREADS_EN=false`, `ENABLE_X_EN=false`.
- `inspect_weekly_summary.py` — канал `threads_en`; оновлено текст `run_x_en_collect_only.py`.

---

## 2026-06-01 (X EN)

### Змінено
- **3 теми:** GEO SEO AI search 2026 · B2B marketing AI · SaaS growth founder.
- **5 профілів X:** Katelyn Bourgoin, Ross Simmonds, Peep Laja, Alex Hormozi, Codie Sanchez (`twitterHandles` + `top_posts_per_profile`).

### Впроваджено
- Канал **English X (US)**: `ENABLE_X_EN` + `APIFY_TWITTER_ACTOR_ID`.
- Apify: `tweetLanguage: en`; фільтри `filter_x_en_posts` (replies + engagement, без UA-кирилиці).
- Промпт `weekly_x_analysis_en.md`, мапінг `X_EN_THEME_BLOCK_BY_QUERY` у `claude_analyzer.py`.
- `fetch_twitter_x_en`, `run_x_en_only.py`, `run_x_en_collect_only.py`, `rerun` / `inspect` — `--channel x_en`.

---

## 2026-06-01 (Threads EN)

### Змінено
- **5 профілів × топ-10:** Greg Isenberg, Sahil Bloom, Jack Friks, Amanda Natividad, Logan Kilpatrick (`top_posts_per_profile`).
- **3 теми пошуку × ~10:** AI search/GEO SEO, B2B marketing 2026, SaaS growth.

### Впроваджено
- Канал **Threads EN (US)**: `ENABLE_THREADS_EN`, профілі + теми в `config/sources.yaml`.
- Промпти: `weekly_topics_analysis_en.md`, `weekly_profiles_analysis_en.md`, `weekly_final_synthesis_en.md` — **звіт українською**, пости EN.
- `build_threads_*` з `profiles_key` / `topics_key`; `pipeline.fetch` для `threads_en`.
- Скрипт `scripts/run_threads_en_only.py`; `rerun_claude_summary.py --channel threads_en`.

---

## 2026-06-01

### Впроваджено
- Створено production-ready проєкт **`social-trends-parser`**: Apify → нормалізація → dedup → scoring → Google Sheets → Claude Code CLI.
- Структура: `main.py`, `src/`, `config/sources.yaml`, `config/actor_inputs.yaml`, `prompts/`, `tests/`, GitHub Actions (понеділок 06:00 Europe/Kyiv).
- Pydantic-моделі: `RawPost`, `NormalizedPost`, `WeeklySummary`.
- Провайдери: Threads profiles (`TR76ZDuXcnEjKLM02`), Threads topics (`FP43CZrdHtiSNn4SY`), Twitter/X (опційно).
- Google Sheets: листи `raw_posts`, `normalized_posts`, `weekly_summary`; batch append, retry на 429/5xx.
- Промпт `weekly_trend_analysis.md` — 11 розділів звіту українською.
- pytest: normalizer, dedup, scoring, period, actor_inputs.
- **11 профілів** Threads у `sources.yaml`.
- **3 базові теми** пошуку: ШІ, маркетинг+бізнес, стартап/продукт.
- Період звіту: **попередній календарний тиждень** (пн–нд) у `REPORT_TIMEZONE=Europe/Kyiv`, не ковзні 7 днів.
- `REPORT_TIMEZONE` у settings та `.env.example`.
- Окремий run Apify topics на **кожен** `searchQuery` (`sort: top`, `maxPosts`, `after`/`before`).
- Скрипт `scripts/check_google_sheets_access.py`.
- Скрипт `scripts/run_threads_topics_only.py` (тільки topics).
- Скрипт `scripts/rerun_claude_summary.py`.
- Скрипт `scripts/inspect_weekly_summary.py`.
- Розширення моніторингу під **dabud.ai**: додано **7 нових тем** (разом **10** тем пошуку).
- Промпти під dabud: `weekly_topics_analysis.md`, `weekly_profiles_analysis.md`, `weekly_final_synthesis.md`.
- **3-етапний Claude**: (1) теми, (2) профілі, (3) фінальний synthesis.
- `src/post_selection.py`: топ-N постів на тему, cap профілів, dedup для експорту.
- ENV: `TOP_POSTS_PER_TOPIC=10`, `MAX_PROFILE_POSTS_FOR_ANALYSIS=80`.

### Змінено
- `config/actor_inputs.yaml` під реальну schema Apify: `usernames`, `maxPostsPerProfile`, `searchQuery`, `proxyConfiguration`.
- `threads_topics`: один actor run = один пошуковий запит (не масив `queries` одним run).
- Нормалізатор: поля `takenAt`, `captionText`, `postCode` та інші aliases Threads.
- Claude: prompt передається через **stdin** (замість argv).

### Виправлено
- Apify `Run` — читання атрибутів Pydantic-моделі (не `.get()` на dict).
- Profiles provider: лише `type=post`, без metadata профілів.
- Google Sheets **403** — зрозуміле повідомлення з email service account; доступ надано `dabud-job-agent@...`.
- Claude на Windows: **WinError 206** (занадто довгий prompt у командному рядку) → stdin.
- Topics actor: **переплутані `after`/`before`** — topics повертали 0 постів; після фіксу ~163–221 постів за тиждень.
- Apify topics: дати у **локальному** календарі Kyiv для `after`/`before`.
- Перевірка `weekly_summary`: повний текст 11 розділів у Sheets (не обрізаний API).

### Прогони (вчора)
- Продакшн-прогін: profiles OK, topics 0 (до фіксу дат), Sheets 403 → потім доступ OK.
- Повний прогін після доступу: profiles + Sheets + Claude summary (один етап).
- Окремий прогін topics: 221 raw → 163 normalized.
- Успішний Claude summary у `weekly_summary` (~12.5k символів, 11 розділів).

---

## 2026-06-02 (сьогодні)

### Впроваджено
- Google Sheets: **2 аркуші на канал** — відібрані пости (4 колонки) + `weekly_summary` (11 колонок summary). Спочатку імена `selected_posts` / `weekly_summary`, далі перейменовано під Threads UKR (див. нижче).
- `src/summary_sections.py`: парсинг фінального звіту в **11 колонок** (`<<<SECTION:01>>>` … `<<<SECTION:11>>>`).
- Заголовки колонок summary українською (executive summary, тренди, хуки тощо).
- `collect_selected_posts_for_sheet()` — об’єднання топ-постів тем + профілів без дублів.
- `enrich_posts_reloaded_from_sheet()` — відновлення `source_type` профілів з URL при reload.

### Змінено
- `google_sheets.py`: прибрано запис у `raw_posts`, `normalized_posts`, `analysis_topics`, `analysis_profiles`.
- `.env`: нові імена листів per-channel; прибрано `raw_posts` / `normalized_posts` / `analysis_*`.
- `main.py`: запис у аркуші поточного каналу (не один спільний набір листів).
- `claude_analyzer.py`: повний текст поста в JSON для Claude (без обрізання до 500 символів).
- Промпти (topics / profiles / final): **обов’язкове цитування** — повний текст поста + `Посилання: …`.
- `scripts/run_threads_topics_only.py` → запис у `selected_posts`.
- `scripts/inspect_weekly_summary.py` під 11 колонок.
- README та `.env.example` під нову схему таблиці та 3 етапи Claude.

### Виправлено
- Claude на Windows: **UnicodeEncodeError (cp1251)** при stdin → передача prompt/stdout через **UTF-8 bytes**.

### Змінено (конфіг)
- Видалено **3 теми** з `sources.yaml` (залишилось **7** тем пошуку):
  - `"маркетинг" AND ("SaaS" OR "B2B")`
  - `"органічний трафік" OR "organic traffic" AND ("ШІ" OR "SEO")`
  - `"український бізнес" AND ("маркетинг" OR "IT")`

### Прогони (сьогодні)
- Повний прогін #1 (Threads): Apify 1051 raw → 687 dedup → 107 постів; Claude впав (cp1251); у summary рядок з помилкою.
- Повний прогін #2 (Threads, після UTF-8 fix): 1047 raw → 735 dedup → 121 пост; Claude 3/3 OK; **11/11** колонок summary. Період: 25–31.05.2026.

### Багатоканальність + X (Twitter) UKR

#### Впроваджено
- Перейменування листів Threads UKR (у коді та таблиці): `selected_posts_threads_ukr`, `weekly_summary_threads_ukr`.
- `src/channels.py` — 4 канали (Threads/X × UKR/EN); активні за замовчуванням: **Threads UKR** + **X UKR** (якщо заданий `APIFY_TWITTER_ACTOR_ID`).
- Листи X UKR: `selected_posts_x_ukr`, `weekly_summary_x_ukr`.
- Twitter Apify actor **`0oVSlMlAX47R2EyoP`** — input у `config/actor_inputs.yaml` (`query`, `numberOfTweets`, `search_type: Top`, `engagementHasEngagement` тощо).
- `twitter_x_ukr` у `sources.yaml` — тестова тема **`ai seo`** (1 query = 1 run).
- `src/utils.py`: `build_twitter_x_run_inputs()`.
- `src/providers/twitter_x.py`: `fetch_twitter_x_ukr()` (окремий run на кожен query).
- `src/pipeline.py` — `run_weekly_channel()`, `fetch_raw_posts_for_channel()`.
- `main.py` — послідовний прогін кожного **активного** каналу (окремі аркуші).
- `scripts/run_x_ukr_only.py` — повний X (Apify + Sheets + Claude).
- `scripts/run_x_ukr_collect_only.py` — **лише збір** постів X, без Claude (`collect_only=True`).
- `tests/test_twitter_inputs.py`.
- `GoogleSheetsClient` приймає `SheetPair` (різні аркуші на канал).

#### Змінено
- `main.py` більше не змішує Threads і X в один пайплайн.
- Claude: `channel_label`, для X — **пропуск етапу профілів** (лише пошук за темами).
- ENV: `GOOGLE_SHEET_THREADS_UKR_*`, `GOOGLE_SHEET_X_UKR_*`, заглушки EN (`ENABLE_THREADS_EN`, `ENABLE_X_EN`).
- `tests/test_actor_inputs.py`: 7 тем Threads (не 10).

#### Виправлено
- Парсинг дат Twitter: формат `Thu May 28 15:03:00 +0000 2026` у `parse_datetime()`.
- Нормалізатор: поля `full_text`, `tweetText`, `tweetUrl` для X.

#### Прогони (X, без Claude)
- `run_x_ukr_collect_only.py`: 100 raw → 60 після dedup/тиждень → **10** рядків у `selected_posts_x_ukr`.

### Промпт X (один етап Claude)
- `prompts/weekly_x_analysis.md` — аналіз тільки по `twitter_x_ukr` (5 тем), вихід одразу в 11 розділів для `weekly_summary_x_ukr`.
- Threads лишаються на 3 промптах; для `platform=twitter_x` викликається лише `weekly_x_analysis.md`.

---

## Поточний стан (після 2026-06-02)

| Параметр | Значення |
|----------|----------|
| Канал | Тем / джерела | Листи |
|-------|----------------|-------|
| Threads UKR | 7 тем + 11 профілів | `selected_posts_threads_ukr`, `weekly_summary_threads_ukr` |
| X UKR | 10 UA-запитів × топ-6, 30 дн., фільтри UA/engagement; Claude **1×** `weekly_x_analysis.md` | `selected_posts_x_ukr`, `weekly_summary_x_ukr` |
| Threads EN | 5 профілів ×10 + 3 теми ×10 (US) | `selected_posts_threads_en`, `weekly_summary_threads_en` |
| X EN | 3 теми + 5 профілів × топ-6, 30 дн., `en` | `selected_posts_x_en`, `weekly_summary_x_en` |
