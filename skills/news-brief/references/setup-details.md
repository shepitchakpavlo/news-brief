# Міграція, дрібниці й фіди (references/setup-details.md)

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
- Деякі хости не віддають стрічку не-браузеру (303 на cookie сторінку, 403 Cloudflare, HTML замість
  RSS) — бери альтернативне джерело для теми. Перевірка нового URL: `curl -sSL <url> -o /tmp/feed.xml` і переконайся, що у файлі є `<item` або `<entry`.

## 10. Якщо не працює

| Симптом | Причина | Лік |
|---|---|---|
| `prep: ... відсутній — потрібен init` (exit 2) | немає `config.yaml` | init (§4) або `cp assets/config.example.yaml "$NEWS_DIGEST_HOME/config.yaml"` |
| `конфіг невалідний — «ключ»: …` (exit 2) | тип/значення/взаємність ключів | виправити названий ключ (§5) |
| `PyYAML (модуль yaml) не встановлено для інтерпретатора …` (exit 2) | немає `yaml` в інтерпретаторі, яким запущено скіл | `python3 -m pip install pyyaml` для цього інтерпретатора або інший інтерпретатор із `yaml` (§1) |
| `warning — невідомий ключ конфігу` | одрук | звірити з §5 |
| `read пропущено: ...` | норма: adapter `none`/не явний, архів не цитує URL входу, статті без `id` | архів записано, черга не змінена; перевір текст дайджесту або вхід |
| `ПОМИЛКА читання БД blogwatcher` | невірний `sources.bw_db` / не було `scan` | `blogwatcher-cli scan`, перевірити шлях |
| `scan: пропущено (нема ...)` | невірний `sources.bw_bin` | `command -v blogwatcher-cli`, вписати шлях |
| `finish: bw не знайдено` | `sources.bw_bin` не існує | виправити шлях або `--no-read-all` |
| дайджест порожній / мало пунктів | немає непрочитаних | перевірити `unread_count` у вході |
| пункти застарілі | `generated_at` старіший за `freshness_hours` | прибрати старий `cache/input_<date>.json` (не перезаписується) і перезапустити `prep.py` |

