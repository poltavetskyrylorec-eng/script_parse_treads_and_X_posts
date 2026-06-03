# Публікація на GitHub і щотижневий CI

Корінь репозиторію — **ця папка** (`social-trends-parser/`), не батьківська `script_parse_treads_and_X_posts/`.

## 1. Створити репозиторій

```powershell
cd c:\Users\USER\script_parse_treads_and_X_posts\social-trends-parser
git init
git add .
git status   # переконайтесь, що .env НЕ в списку
git commit -m "Initial commit: social trends weekly parser"
git branch -M main
git remote add origin https://github.com/YOUR_USER/social-trends-parser.git
git push -u origin main
```

## 2. GitHub Secrets (Settings → Secrets and variables → Actions → Secrets)

| Secret | Значення |
|--------|----------|
| `APIFY_TOKEN` | з `.env` |
| `CLAUDE_CODE_OAUTH_TOKEN` | з `.env` |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | з `.env` |
| `GOOGLE_SERVICE_ACCOUNT_JSON_BASE64` | з `.env` (один рядок base64) |

## 3. GitHub Variables (Repository variables)

| Variable | Рекомендоване |
|----------|----------------|
| `APIFY_THREADS_PROFILES_ACTOR_ID` | `TR76ZDuXcnEjKLM02` |
| `APIFY_THREADS_TOPICS_ACTOR_ID` | `FP43CZrdHtiSNn4SY` |
| `APIFY_TWITTER_ACTOR_ID` | `61RPP7dywgiy0JPD0` |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` |
| `ENABLE_THREADS_EN` | `true` (або `false` щоб вимкнути EN у CI) |
| `ENABLE_X_EN` | `true` |
| `DAYS_BACK` | `7` |
| `MAX_POSTS_PER_SOURCE` | `100` |
| `TOP_POSTS_PER_TOPIC` | `10` |
| `MAX_PROFILE_POSTS_FOR_ANALYSIS` | `80` |
| `TWITTER_X_DAYS_BACK` | `30` |
| `X_TOP_POSTS_PER_TOPIC` | `6` |
| `X_MAX_POSTS_PER_QUERY` | `40` |
| `X_MIN_LIKES` | `10` |
| `X_MIN_REPOSTS` | `3` |

Якщо variable не задана, workflow підставляє значення з таблиці (EN за замовчуванням **увімкнено**).

## 4. Перший запуск

1. **Actions** → **Weekly Social Trends Parser** → **Run workflow**
2. Очікуваний час: до **~2–3 год** на 4 канали (Apify + Claude)
3. Якщо job впав після запису постів — крок **Rerun Claude summary** спробує дописати summary

## 5. Розклад

Щопонеділка **06:00** (`Europe/Kyiv`) — див. `weekly-social-trends.yml`.

## 6. Безпека

- Ніколи не комітьте `.env`
- Після push перевірте, що токени не потрапили в історію git
- Service account має роль **Editor** на Google Sheet
