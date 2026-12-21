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

Довідка: `setup-config.md` §5 · `setup-ops.md` §6–§7 · `setup-details.md` §8, §12 · `setup-gotchas.md` §11.

## 1. Передумови

| Що | Навіщо | Обов'язково |
|---|---|---|
| Python ≥ 3.9 | `prep.py`, `finish.py`, `feeds.py`, `slots.py`, чек | так |
| `sqlite3` (CLI) | ручний scope-guard (за потреби) | ні, скіл читає БД сам |
| PyYAML | читання `config.yaml` (`python3 -m pip install pyyaml`) | так — без `yaml` скрипти не читають `config.yaml`: exit 2 з повідомленням, де названо модуль `yaml` і точний інтерпретатор (`sys.executable`). Тихих дефолтів замість конфігу немає |
| `blogwatcher-cli` | джерело статей (`sources.adapter: blogwatcher`) | ні — можна `none` |

```bash
python3 -V && python3 -c "import yaml" || echo "PyYAML немає — скіл вийде exit 2; встанови: python3 -m pip install pyyaml"
command -v sqlite3
```

## 2. blogwatcher-cli (стрічки)

```bash
# Go
go install github.com/JulienTant/blogwatcher-cli/cmd/blogwatcher-cli@latest
# бінарник (macOS Apple Silicon; інші — той самий URL з linux/darwin + arm64/amd64)
curl -sL -o /tmp/blogwatcher-cli.tgz https://github.com/JulienTant/blogwatcher-cli/releases/latest/download/blogwatcher-cli_darwin_arm64.tar.gz
tar xzf /tmp/blogwatcher-cli.tgz -C ~/.local/bin blogwatcher-cli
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

