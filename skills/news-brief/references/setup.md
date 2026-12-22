# Встановлення та налаштування news-brief

Скіл не містить персональних даних: каталог `$NEWS_DIGEST_HOME` з `config.yaml`, `interests.md`,
`feedback.md`. Команди — з теки скіла (`cd "$SKILL_DIR"`).

**Де що лежить:** `scripts/slots.py` — слот-бюджет, квоти, числа футера (інваріанти:
`scripts/news_sim_check.py`); `scripts/news_config.py` — ключі, дефолти, валідація
(`assets/config.example.yaml`; `validate()`, реекспорт `prep.validate()`), таблиця — `setup-config.md §5`;
`assets/slots-*.schema.json` — схеми I/O `slots.py`; `scripts/digest.py` (`ORDER`, `LIFECYCLE`,
`EXIT_CODES`) — порядок кроків і коди виходу (`setup-ops.md §6`); `SKILL.md` → Init — питання init;
`SKILL.md` → Finalizing — свіжість, `read <id>`, state.json (`setup-gotchas.md §11`).

`setup-config.md §5` і `EXIT_CODES` звіряються з кодом контрактним тестом
(`python3 scripts/news_sim_check.py`): тест падає, якщо ключі, дефолти або коди розійшлися.

Довідка: `setup-config.md` §5 · `setup-ops.md` §6–§7 · `setup-details.md` §10, §12 · `setup-gotchas.md` §11.

## 1. Передумови

| Що | Навіщо | Обов'язково |
|---|---|---|
| Python ≥ 3.9 | `prep.py`, `finish.py`, `feeds.py`, `slots.py`, чек | так |
| `sqlite3` (CLI) | ручний scope-guard (за потреби) | ні, скіл читає БД сам |
| PyYAML | читання `config.yaml` (`python3 -m pip install pyyaml`) | так — без `yaml` скрипти не читають `config.yaml`: exit 2 з повідомленням, де названо модуль `yaml` і точний інтерпретатор (`sys.executable`). Тихих дефолтів замість конфігу немає |
| `blogwatcher-cli` | джерело статей (`sources.adapter: blogwatcher`) | ні — можна `none` |

```bash
python3 -V && python3 -c "import yaml" || echo "PyYAML немає — скіл вийде exit 2"
command -v sqlite3
```

## 2. blogwatcher-cli (стрічки)

Читач — окремий інструмент; **користувач встановлює його сам** за документацією проєкту
`JulienTant/blogwatcher-cli`. Скіл не завантажує, не встановлює й не збирає бінарників. Після
встановлення переконайся, що `blogwatcher-cli` є в `PATH`, або впиши повний шлях у `sources.bw_bin`.

Варіант із Docker — лише `compose.yaml` з pinned tag + digest (ніколи mutable `latest`); запускає
користувач сам:

```yaml
services:
  blogwatcher:
    image: ghcr.io/julientant/blogwatcher-cli:0.2.1@sha256:e7a5d0cb2dcb94602ea89623236331219755bc4ff97ea4d3a9a7ae8a2ca7d36e
    volumes: ["blogwatcher-cli:/data"]
    environment: {BLOGWATCHER_DB: /data/blogwatcher-cli.db}
    command: ["scan"]
volumes:
  blogwatcher-cli:
```

Пін tag+digest перевіряй `docker buildx imagetools inspect ghcr.io/julientant/blogwatcher-cli:<tag>`;
запуск — `docker compose up -d` (робить користувач, не скіл).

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
одним блоком (перелік і формулювання питань — `SKILL.md` → Init; ключі — §5).

Лише на явний запит користувача init записує `config.yaml`, `interests.md`, `feedback.md` у його
власний `$NEWS_DIGEST_HOME` за шаблонами `assets/*.example.*`, заповненими відповідями. Кожен файл
створюється як новий (exclusive create); наявний файл **ніколи не перезаписується**: якщо файл уже є,
init зупиняється й питає. Файли з інших каталогів скіл не читає й не копіює; старі розкладки не
мігруються.

Приклад — шаблон: у `interests.md` заміни ВЕСЬ вміст тем/пріоритетів/виключень (не лише `<…>`),
у `feedback.md` — усі правила під `## Правила`.

```bash
python3 scripts/prep.py --print-config   # розв'язаний конфіг; невалідний → exit 2 з назвою ключа
python3 scripts/prep.py                  # перший вхід; нічого не позначає прочитаним
```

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

Кожен прогін `news_sim_check.py` має завершитися `self-check: ok (cap …, ceiling …)` з переданими параметрами; `--report` — лише новий файл у системному temp каталозі.
