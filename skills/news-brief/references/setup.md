# Встановлення та налаштування news-brief

Скіл не містить персональних даних. Усе, що робить його «твоїм» — каталог `$NEWS_DIGEST_HOME`
з трьома файлами: `config.yaml`, `interests.md`, `feedback.md`.

Усі команди — з теки скіла:

```bash
SKILL_DIR="$HOME/.hermes/skills/automation/news-brief"   # тека, де лежить SKILL.md
cd "$SKILL_DIR"
```

**Де що лежить** (щоб не шукати правило в двох місцях):

| Тема | Джерело правди |
|---|---|
| Слот-бюджет, квоти, стелі, концесії, числа футера | `scripts/slots.py` (інваріанти — `scripts/news_sim_check.py`) |
| Ключі, типи, дефолти, валідація config | `scripts/news_config.py` (дефолти = `assets/config.example.yaml`; валідатор `news_config.validate()`, реекспорт `prep.validate()`) · §5 нижче |
| Схема входу/виходу `slots.py` | `assets/slots-input.schema.json`, `assets/slots-output.schema.json` |
| Порядок кроків і exit-коди | `scripts/digest.py` (`ORDER`, `LIFECYCLE`, `EXIT_CODES`) · §6 нижче |
| Питання init і порядок першого запуску | `SKILL.md` → Init |
| Свіжість входу, позначення `read <id>`, state.json | `SKILL.md` → Finalizing, §11 нижче |

`references/setup.md §5` і `EXIT_CODES` звіряються з кодом контрактним тестом
(`python3 scripts/news_sim_check.py`, docs-vs-code): тест падає, якщо таблиця ключів,
дефолти або exit-коди розійшлися з `news_config.py` / `digest.py`.

## 1. Передумови

| Що | Навіщо | Обов'язково |
|---|---|---|
| Python ≥ 3.9 | `scripts/prep.py`, `finish.py`, `feeds.py`, `slots.py`, чек | так |
| `sqlite3` (CLI) | ручний scope-guard (за потреби) | ні, скіл читає БД сам |
| PyYAML | читання `config.yaml` (`python3 -m pip install pyyaml`) | так — без `yaml` скрипти не читають `config.yaml`: exit 2 з повідомленням, де названо модуль `yaml` і точний інтерпретатор (`sys.executable`). Тихих дефолтів замість конфігу немає |
| `blogwatcher-cli` | джерело статей (`sources.adapter: blogwatcher`) | ні — можна `none` |

```bash
python3 -V && python3 -c "import yaml" 2>/dev/null || echo "PyYAML немає — скіл вийде exit 2, встанови: $(python3 -c 'import sys;print(sys.executable)') -m pip install pyyaml"
command -v sqlite3
```

## 2. blogwatcher-cli (стрічки)

```bash
# Go
go install github.com/JulienTant/blogwatcher-cli/cmd/blogwatcher-cli@latest
# бінарник (macOS Apple Silicon; інші — той самий URL з linux/darwin + arm64/amd64)
curl -sL https://github.com/JulienTant/blogwatcher-cli/releases/latest/download/blogwatcher-cli_darwin_arm64.tar.gz \
  | tar xz -C ~/.local/bin blogwatcher-cli
# Docker — лише compose.yaml з pinned tag + digest (ніколи mutable `latest`):
# services:
#   blogwatcher:
#     image: ghcr.io/julientant/blogwatcher-cli:0.2.1@sha256:e7a5d0cb2dcb94602ea89623236331219755bc4ff97ea4d3a9a7ae8a2ca7d36e
#     volumes: ["blogwatcher-cli:/data"]
#     environment: {BLOGWATCHER_DB: /data/blogwatcher-cli.db}
#     command: ["scan"]
# volumes:
#   blogwatcher-cli:
docker compose up -d
```

Пін tag+digest перевіряй `docker buildx imagetools inspect ghcr.io/julientant/blogwatcher-cli:<tag>`.

```bash
blogwatcher-cli add "Hacker News" "https://news.ycombinator.com/rss"   # або без URL — авто-дискавері
blogwatcher-cli import feeds.opml                                       # масово, з OPML
blogwatcher-cli blogs                                                   # перевірка
```

Дефолтна БД: `~/.blogwatcher-cli/blogwatcher-cli.db` (`--db` або `BLOGWATCHER_DB`). У конфігу це
`sources.bw_db`; бінарник скіл шукає сам (`blogwatcher-cli` у `PATH`), `sources.bw_bin` лишай
порожнім, хіба що читач не в `PATH` — тоді впиши повний шлях. Жодного `bw` скіл не потребує.

## 3. Каталог даних

```bash
export NEWS_DIGEST_HOME="$HOME/.hermes/news-digest"   # дефолт, можна не задавати
mkdir -p "$NEWS_DIGEST_HOME/cache"
```

| Файл | Хто створює | Призначення |
|---|---|---|
| `config.yaml` | init (або ти) | числа, мова, секції, джерело, доставка, labels, feeds |
| `interests.md` | init (або ти) | профіль: активні теми, пріоритети, виключення |
| `feedback.md` | init (або ти) | правила `+` / `-` / `~` |
| `cache/input_<date>.json` | `scripts/prep.py` | вхід прогону (статті + профіль + конфіг) |
| `cache/<date>.md` | `scripts/finish.py` | архів; повторний прогін того ж дня → `<date>-HHMMSS.md` |
| `cache/state.json` | агент після доставки | `seen_topics`, `seen_issue_ids`, `laws_empty_streak` |
| `cache/feeds_state.json` | `prep.py` / `feeds.py` | відбиток `interests.md` + `feeds.feeds` для авто-синку |

`NEWS_DIGEST_HOME` не задана → `~/.hermes/news-digest`, без помилки; `--home DIR` перекриває на виклик.

## 4. Ініціалізація

Немає `$NEWS_DIGEST_HOME/config.yaml` → режим **init**: скіл не читає фіди й ставить усі питання
одним блоком (перелік і формулювання питань — `SKILL.md` → Init; ключі — §5). Потім створює три
файли з `assets/*.example.*` і пропонує перший прогін.

**Легасі-профіль** (`~/.hermes/news-interests.md`, `~/.hermes/news-feedback.md`) при дефолтному
каталозі: імпортуй його (`cp`), не заводь шаблон поверх; якщо є і шаблон, і легасі — `prep.py`
попереджає, що шаблон перекриває справжній профіль.

Вручну те саме:

```bash
export NEWS_DIGEST_HOME="$HOME/.hermes/news-digest"
mkdir -p "$NEWS_DIGEST_HOME/cache"
cp "$SKILL_DIR/assets/config.example.yaml"   "$NEWS_DIGEST_HOME/config.yaml"
cp "$SKILL_DIR/assets/interests.example.md"  "$NEWS_DIGEST_HOME/interests.md"
cp "$SKILL_DIR/assets/feedback.example.md"   "$NEWS_DIGEST_HOME/feedback.md"
$EDITOR "$NEWS_DIGEST_HOME/config.yaml"
```

Приклад — шаблон: у `interests.md` заміни ВЕСЬ вміст тем/пріоритетів/виключень (не лише `<…>`),
у `feedback.md` — усі правила під `## Правила`.

```bash
python3 scripts/prep.py --print-config   # розв'язаний конфіг; невалідний → exit 2 з назвою ключа
python3 scripts/prep.py                  # перший вхід; нічого не позначає прочитаним
```

## 5. config.yaml — ключі, типи, дефолти

Повний розібраний конфіг — `assets/config.example.yaml` (він же єдине джерело дефолтів).
Відсутній ключ → дефолт звідти; невідомий → warning у stderr. **Невірний тип/значення →
`prep.py` exit 2 з назвою ключа** (валідатор — `prep.validate()`; це єдине місце, де правила
валідації існують). `--print-config` додає обчислені поля (`sources.bw_bin` абсолютним шляхом і
`_resolved: {db, db_is_default, adapter_explicit}`) — їх не треба копіювати в `config.yaml`.

| Ключ | Тип / дефолт | Що робить |
|---|---|---|
| `version` | int `1` | версія схеми; підтримується лише `1` |
| `language` | str `uk` | мова дайджесту; вибирає набір `labels` (`uk` — приклад, `en` — нижче) |
| `cap` | int ≥ 1 · `15` | максимум пунктів у ВСІХ секціях разом; стеля, не ціль |
| `freshness_hours` | число > 0 · `12` | вхід, старший за це (за `generated_at`, UTC), не архівується |
| `security_ceiling` | int ≥ 1, ≤ `cap` · `3` | тверда стеля безпекових кластерів; мусить дорівнювати `quotas.security.max_slots` |
| `sections` | непорожній list[str] · 5 назв прикладу | назви й порядок секцій; перша секція — `laws_empty_streak` |
| `sources.adapter` | `blogwatcher` \| `none` · `blogwatcher` | джерело статей; `scan`/авто-синк/`read <id>` — лише коли задано **явно** |
| `sources.bw_bin` | str `""` | порожньо = `blogwatcher-cli` з `PATH`; явний шлях — перевизначення |
| `sources.bw_db` | str · `~/.blogwatcher-cli/blogwatcher-cli.db` | SQLite читача (`~` розгортається) |
| `quotas.fx` | мапа: `pattern`, `min_slots` ≥ 1 (`1`), `max_slots` ≥ `min_slots` (`2`), ≤ `cap` | квота `fx`: `min_slots` гарантія проти не-🔴 виселення, `max_slots` — стеля на кінцевий дайджест |
| `quotas.security` | мапа: `pattern`, `min_slots` ≥ 1 (`1`), `max_slots` = `security_ceiling` (`3`) | квота безпеки; `max_slots` мусить дорівнювати `security_ceiling` |
| `quotas.niche` | ОПЦІЙНА мапа: `pattern`, `min_slots` 0 або 1 (`0`), `max_slots` 1, `seen_key` (`seen_issue_ids`) | квота рівня 🟡+; без неї рівень не існує; `min_slots` 1 — гарантований слот проти ordinary, `pattern` діє лише для не-🔴 |
| `quotas.arbiter` | лише `fx_over_security` | хто бере останній спірний слот FX vs security |
| `delivery.target` | `local` \| `origin` \| `bot-chat` \| `telegram:<id>` · `local` | `<id>` може бути від'ємним (група/супергрупа) |
| `labels.*` | мапа · приклад `uk` | усі видимі рядки: `no_items`, `fact`, `so_what`, `source`, `unverified`, `sections.{out_of_profile,recheck,proposals}`, `footer.{formula,cap_all_red,fx_took_last_slot,quota_cluster_cut,ceiling_reason}` |
| `feeds.auto_sync` | bool · `true` | авто-синк фідів у `prep.py` (лише явний `blogwatcher`, непорожній `feeds.feeds`, без `--no-scan`) |
| `feeds.feeds` | list мап `{name, url, topic?}` · `[]` | фіди читача; `url` — адреса стрічки, `topic` — необов'язковий рядок без `<…>` |

**`quotas.*.pattern`**: непорожній список рядків; кожен рядок тримиться (`strip()`) і матчиться без
регістру як підрядок у `title + tags` кластера (порожні/пробільні елементи не матчать; валідатор
їх не приймає) (заголовок і теги-категорії його канонічної статті; поля `summary` у вході
`prep.py` немає; секція й джерело НЕ перевіряються). `quotas.niche` — рівень 🟡+, тому niche-патерн
(і явний `quota: ["niche"]`) діє лише для не-🔴 кандидатів. Явний `quota` — лише відомі імена
(`fx`/`security`/`niche`); невідоме ім'я → `slots.py` exit 2. Матчинг і вся арифметика квот — `scripts/slots.py`;
приклад — `scripts/news_sim_check.py`. `pattern` має бути мовою твоїх стрічок: при `language` ≠ `uk`
`prep.py` попереджає про кириличні `pattern`.
Розміщення пунктів: 🟡+/niche і security ідуть у секцію за темою; якщо жодна
налаштована секція не підходить — у першу з `sections`.

**`labels`** читає агент (і `slots.py` для футера/концесії). `language` лише вибирає набір:
`uk` — у `assets/config.example.yaml`, `en` — нижче. Інша мова → впиши всі ключі сам. Якщо
`language` ≠ `uk`, а `labels` немає/неповний — `prep.py` попереджає, що рядки лишаться українськими.

```yaml
# англійський набір
language: en
labels:
  no_items: "none"
  fact: "Fact:"
  so_what: "So what?"
  source: "Source"
  unverified: "⚠️ unverified"
  sections:
    out_of_profile: "🧪 Out of profile"
    recheck: "🔁 Re-check"
    proposals: "📌 Profile suggestions"
  footer:
    formula: "picked {X} of {K} clusters (of {Y} articles; relevant clusters {Z}; dropped {Z_minus_X})"
    cap_all_red: "quota conceded: cap is entirely 🔴"
    fx_took_last_slot: "security quota conceded: the last slot went to FX"
    quota_cluster_cut: "quota conceded: the quota's own 🔴 cluster was cut ({reason})"
    ceiling_reason: "security ceiling ≤{security_ceiling}"
```

Приклади налаштувань:

```yaml
# коротший дайджест, свіжіший вхід
cap: 10
freshness_hours: 6

# без читача — агент бере RSS/посилання сам
sources:
  adapter: none

# спеціалізована квота рівня 🟡+ (наприклад, релізи одного проєкту)
quotas:
  niche:
    pattern: ["release", "реліз"]
    min_slots: 0
    max_slots: 1
    seen_key: seen_issue_ids
```

## 6. Скрипти

```bash
python3 scripts/prep.py --help
python3 scripts/prep.py                 # scan + непрочитані → cache/input_<date>.json
python3 scripts/prep.py --no-scan       # без scan і авто-синку фідів
python3 scripts/prep.py --print-config  # розв'язаний конфіг (JSON) або exit 2
python3 scripts/prep.py --force-defaults  # без config.yaml на дефолтах — лише тести

python3 scripts/finish.py --help
python3 scripts/finish.py --file digest.md                 # архів + read <id> цитованих статей
python3 scripts/finish.py --file digest.md --mode topic --no-read-all  # topic/urls
python3 scripts/finish.py --file digest.md --no-read-all   # лише архів, нічого не позначає
cat digest.md | python3 scripts/finish.py --stdin
python3 scripts/finish.py --print-config

python3 scripts/slots.py --input candidates.json [--config config.yaml]  # відбір (SKILL.md → Selection contract)
python3 scripts/news_sim_check.py       # контракт слот-бюджету, стан не змінює (кличе фуз)
python3 scripts/news_sim_check.py --cap 5 --ceiling 1
python3 scripts/news_sim_check.py --report /tmp/sim.md
python3 scripts/news_fuzz_check.py      # seeded інваріант-фуз slots.py (5000 прогонів, exit 1 при порушенні)
python3 scripts/feeds.py selftest       # без мережі й БД

python3 scripts/digest.py prep [--no-scan] [--print-config]   # єдина точка входу: forwards to prep.py
python3 scripts/digest.py select --input candidates.json --config "$NEWS_DIGEST_HOME/config.yaml"
python3 scripts/digest.py finish --file digest.md [--mode topic --no-read-all]
```

Порядок lifecycle: `prep → select → доставка → finish (архів + guarded read <id> цитованих статей) → state.json`
(`digest.LIFECYCLE`); підкоманди й exit-коди — `digest.ORDER` / `digest.EXIT_CODES`.

Exit-коди (звіряються тестом із `digest.EXIT_CODES`):
- `prep.py`: `0` ok; `1` не прочитано БД; `2` поганий каталог/використання, немає `config.yaml`
  (потрібен init), невалідний конфіг (рядок `prep: конфіг невалідний — «ключ»: …` на кожен),
  немає валідного executable читача при явному `adapter: blogwatcher` (`sources.bw_bin` або
  `blogwatcher-cli` у `PATH`), `--date` не `YYYY-MM-DD`, або `cache/input_<date>.json` уже існує
  (не перезаписується) чи не записується. У всіх exit-2 стан не змінюється.
- `finish.py`: `0` архів записано (цитовані статті позначено `read <id>` або позначення свідомо
  пропущено з причиною в stderr); `1` немає `bw` або якийсь `read <id>` упав (решта id усе одно
  пробується, архів уже є); `2` порожній текст / каталог недоступний /
  невалідний `--date` (не `YYYY-MM-DD`) / невалідний конфіг (архіву немає); `3` вхід застарілий,
  невалідний або відсутній за наявних інших при явному `--date` — лише в `--mode digest` (архів не
  записано, нічого не позначено).
- `slots.py`: `0` ok; `2` невалідний вхід/конфіг/аргументи (невалідний `--config` YAML,
  невідоме ім'я в явному `quota`, `counts` не мапа/не цілі ≥ 0/порушено `X ≤ Z ≤ K ≤ Y`, биті
  плейсхолдери `labels.footer.*`, недоступний `--out`).
- `feeds.py`: `0` ok (list/sync/fingerprint/selftest); `1` немає `bw` або `sync --apply` не додав частину фідів; `2` невалідний/нечитабельний конфіг (будь-яка команда) або `sources.adapter` не задано явно лише для `sync` (`list`/`fingerprint` читають конфіг без читача й повертають `0`).
- `news_fuzz_check.py`: `0` усі інваріанти тримаються; `1` є порушення.

Свіжість, guard `read <id>` (предикат `COALESCE(is_read,0)=0`) і поведінка `--mode topic|urls`
описані в `SKILL.md` → Finalizing і нижче (§11); `finish.py` застосовує їх сам.

## 7. Планувальник

**Hermes cron**:

```
cronjob_manage action=create
  name: weekly-news-digest
  schedule: "0 8 * * 1"
  skills: [news-brief]
  prompt: >
    Зроби тижневий дайджест за скілом news-brief, режим digest.
    NEWS_DIGEST_HOME=$HOME/.hermes/news-digest.
    Доставку зроби за delivery.target у config.yaml (local = лише зберегти;
    origin / bot-chat / telegram:<id> = push), потім finish.py.
```

- `cronjob_manage action=update` **замінює промпт цілком** — передавай повний текст; поля, які не
  змінюєш (`skills`, `schedule`), не передавай узагалі.
- Доставка — з `delivery.target`, не з припущень (`local` = лише зберегти).
- Після правок прочитати визначення джоби й переконатися, що промпт зберігся повністю.

**Системний cron** (без Hermes):

```cron
30 7 * * 1  mkdir -p "$HOME/.hermes/news-digest/cache" && \
  NEWS_DIGEST_HOME=$HOME/.hermes/news-digest \
  /usr/bin/python3 $HOME/.hermes/skills/automation/news-brief/scripts/prep.py >> $HOME/.hermes/news-digest/cache/prep.log 2>&1
```

## 8. Міграція зі старої розкладки

| Старе | Нове | Що робити |
|---|---|---|
| `~/.hermes/news-interests.md` | `$NEWS_DIGEST_HOME/interests.md` | скопіювати |
| `~/.hermes/news-feedback.md` | `$NEWS_DIGEST_HOME/feedback.md` | скопіювати |
| `~/.hermes/cache/news-digest/input_*.json`, `<date>.md` | `$NEWS_DIGEST_HOME/cache/` | скопіювати, якщо потрібна історія |
| `~/.hermes/cache/news-digest/state.json` | `$NEWS_DIGEST_HOME/cache/state.json` | скопіювати, щоб не втратити `seen_topics` |
| `~/.hermes/scripts/news_digest_prep.py` / `_finish.py` | `scripts/prep.py` / `finish.py` | старі лишити на місці |

```bash
mkdir -p "$NEWS_DIGEST_HOME/cache"
cp ~/.hermes/news-interests.md "$NEWS_DIGEST_HOME/interests.md"
cp ~/.hermes/news-feedback.md  "$NEWS_DIGEST_HOME/feedback.md"
cp ~/.hermes/cache/news-digest/state.json "$NEWS_DIGEST_HOME/cache/" 2>/dev/null || true
```

`config.yaml` створити все одно треба: без нього `prep.py` exit 2 і нічого не читає. Явно заданий
не-дефолтний `NEWS_DIGEST_HOME` ізольований — легасі-шляхи тоді не читаються. Дефолтний каталог
читає легасі-файли, доки немає нових; нові мають приоритет. `state.json`: легасі-ключ
`seen_js_issues` читається як `seen_issue_ids`. Старі числа в `feedback.md` ігноруються.

## 9. Перевірка після встановлення

```bash
cd "$SKILL_DIR"
python3 scripts/news_sim_check.py; echo "exit=$?"        # має бути 0
python3 scripts/news_sim_check.py --cap 5 --ceiling 1; echo "exit=$?"
python3 scripts/feeds.py selftest; echo "exit=$?"
python3 scripts/prep.py --print-config; echo "exit=$?"   # ПІСЛЯ init; до init exit 2 — очікувано
python3 scripts/prep.py
python3 scripts/finish.py --help >/dev/null; echo $?
```

Два прогони `news_sim_check.py` з різними `--cap`/`--ceiling` мусять друкувати різні `A:/B:/C:/D:`.

## 10. Якщо не працює

| Симптом | Причина | Лік |
|---|---|---|
| `prep: ... відсутній — потрібен init` (exit 2) | немає `config.yaml` | init (§4) або `cp assets/config.example.yaml "$NEWS_DIGEST_HOME/config.yaml"` |
| `конфіг невалідний — «ключ»: …` (exit 2) | тип/значення/взаємність ключів | виправити названий ключ (§5) |
| `PyYAML (модуль yaml) не встановлено для інтерпретатора …` (exit 2) | немає `yaml` в інтерпретаторі, яким запущено скіл | `$(python3 -c 'import sys;print(sys.executable)') -m pip install pyyaml` або інший інтерпретатор із `yaml` (§1) |
| `warning — невідомий ключ конфігу` | одрук | звірити з §5 |
| `read пропущено: ...` | норма: adapter `none`/не явний, архів не цитує URL входу, статті без `id` | архів записано, черга не змінена; перевір текст дайджесту або вхід |
| `ПОМИЛКА читання БД blogwatcher` | невірний `sources.bw_db` / не було `scan` | `blogwatcher-cli scan`, перевірити шлях |
| `scan: пропущено (нема ...)` | невірний `sources.bw_bin` | `command -v blogwatcher-cli`, вписати шлях |
| `finish: bw не знайдено` | `sources.bw_bin` не існує | виправити шлях або `--no-read-all` |
| дайджест порожній / мало пунктів | немає непрочитаних | перевірити `unread_count` у вході |
| пункти застарілі | `generated_at` старіший за `freshness_hours` | прибрати старий `cache/input_<date>.json` (не перезаписується) і перезапустити `prep.py` |

## 11. Дрібниці, які легко пропустити

- **`bw_bin`/`bw_db` передаються скриптами явно** (`--db PATH` у `scan` і `read <id>`); ручні команди
  читача теж мають брати шляхи з `sources.*`, а не дефолт.
- **Свіжість** (`generated_at`, UTC, інтервал `freshness_hours`): `finish.py` перевіряє сам у
  `--mode digest`, exit **3** без архіву й без жодного `read <id>`; override-прапорця немає. Немає жодного
  `input_*.json` (або `adapter: none`) — перевірка не застосовується. Битий вхід або відсутній
  `input_<date>.json` при наявних інших — exit 3 (відсутній — лише при явному `--date`).
  Перехід через північ: `prep.py` о 23:5x пише `input_<D>.json`, `finish.py` о 00:0x за дефолтної
  дати без `input_<D+1>.json` бере `input_<D>.json` ЛИШЕ якщо це найновіший не-майбутній вхід,
  архіву `<D>.md`/`<D>-*.md` ще немає (не спожитий) і `adapter` не `none` — тоді архів
  `cache/<D>.md`, перевірка свіжості й `read <id>` за тим входом. Інакше дата — сьогодні; дати після
  сьогодні ігноруються. `--mode topic|urls` входів не читають: свіжість пропущена, `read <id>`
  ніколи не виконується (навіть при свіжому/застарілому вході), архів пишеться, exit 0.
- **Позначення `read <id>`** (ніколи не масове): `finish.py` після запису архіву бере id статей із
  `cache/input_<date>.json`, чий `url` **дослівно цитовано** в архіві, перепитує одним read-only
  з'єднанням, які з них ще `COALESCE(is_read,0)=0`, і для кожного робить окремий виклик
  `bw --db DB read <id>` (argv-список, timeout 60). Пропускає позначення (архів пише, exit 0, причина
  в stderr), якщо `sources.adapter` не задано явно / не `blogwatcher`, входу немає/не парситься, у
  вході немає `url` або в статті не цілий `id` (старий формат), у тексті немає пунктів `- `, або
  архів не цитує жодного `url` статті входу. Невдалий `read <id>` не зупиняє решту id; exit 1 лише
  якщо хоч один упав. Статті, яких немає в архіві, і сирітські рядки не позначаються.
  Предикат — `COALESCE(is_read,0)=0` по `articles` в обох скриптах (NULL = непрочитане); `prep.py`
  робить `LEFT JOIN blogs` лише для назви блогу, тож сирітська стаття рахується однаково.
- **Профіль**: відсутній або нечитабельний `interests.md`/`feedback.md` не ковтається тихо —
  `prep.py` пише warning у stderr (дайджест будується без нього, exit 0); init створює всі три файли.
- **Кодування**: `finish.py` читає `--file`/`--stdin` як UTF-8 байти; не-UTF-8 → exit 2 без архіву
  (0-байт залишків немає); архів відкривається з `O_EXCL` і прибирається при помилці запису.
- **Порожні фіди**: `adapter: blogwatcher` і `feeds.feeds: []` → `prep.py` попереджає, що дайджест
  буде порожній; `feeds.py list` розрізняє «блоку `feeds.feeds` немає» і «`feeds.feeds` порожній».
- **SQLite URI**: `news_config.sqlite_ro()` відкриває БД через `Path.as_uri() + "?mode=ro"`, тож
  `#`, `%`, `?`, пробіли й кирилиця в `sources.bw_db` не перетворюються на інший файл/query.
- **`--date`** — рівно `YYYY-MM-DD` (інакше `prep.py`/`finish.py` exit 2, нічого не пишеться); явний
  `--date` без входу при наявних інших → exit 3. Дефолтна дата без входу сьогодні → архів сьогодні
  (режим без входу).
- **Мова stderr скриптів — українська** незалежно від `language` (він керує текстом дайджесту).
- **`adapter: none`**: `prep.py` не читає БД і не синхронізує фіди (`feeds_state.json` не створюється);
  `prep.py` необов'язковий (пише порожній вхід); `finish.py` не застосовує свіжість і не робить
  `read <id>`; `state.json` агент усе одно пише. Перехід `none` → `blogwatcher`: вписати
  `sources.adapter` і (за потреби) `sources.bw_bin`.
- **Немає `sources` у конфігу** → дефолтна БД і warning; мутації (`scan`, авто-синк, `read <id>`)
  заблоковані, доки `sources.adapter` не заданий явно. Фіди: `feeds.py` лише додає; видалення — вручну
  командою читача з `sources.bw_bin`/`sources.bw_db` (`--db`).

## 12. Фіди з тем (`feeds.py`)

```bash
python3 $SKILL_DIR/scripts/feeds.py list              # конфіг vs читач
python3 $SKILL_DIR/scripts/feeds.py sync              # план
python3 $SKILL_DIR/scripts/feeds.py sync --apply      # додати відсутні
python3 $SKILL_DIR/scripts/feeds.py selftest          # без мережі й БД
```

- Блок: `feeds: {auto_sync: true, feeds: [{name, url, topic}]}`; `url` — адреса стрічки, не сторінки сайту.
- `prep.py` кличе синк сам, коли змінився відбиток `interests.md` + `feeds.feeds`
  (`cache/feeds_state.json`); лише при явному `blogwatcher`, непорожньому `feeds.feeds` і без `--no-scan`.
- `feeds.py` лише ДОДАЄ. Видалення — вручну: прибрати з конфігу і викликати читача з явними шляхами:
  `"$BW_BIN" --db "$BW_DB" remove "<name>" -y` (якщо `sources.bw_bin` порожній — `BW_BIN=blogwatcher-cli`).
- `feeds.py` на битому/нечитному `config.yaml` (синтаксис, корінь не мапа) → exit 2 з причиною,
  як `prep.py`, а не «фідів немає» й не traceback.
- Деякі хости не віддають стрічку не-браузеру (303 на cookie-сторінку, 403 Cloudflare, HTML замість
  RSS) — бери альтернативне джерело для теми. Перевірка нового URL: `curl -sSL <url> | grep -c '<item\|<entry'` > 0.
