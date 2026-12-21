# Скрипти й планувальник (references/setup-ops.md)

## 6. Скрипти

```bash
python3 scripts/prep.py --help
python3 scripts/prep.py                 # scan + непрочитані → cache/input_<date>.json
python3 scripts/prep.py --no-scan       # без scan і авто-синку фідів
python3 scripts/prep.py --print-config  # розв'язаний конфіг (JSON) або exit 2
python3 scripts/prep.py --force-defaults  # без config.yaml на дефолтах — лише тести

python3 scripts/finish.py --help
python3 scripts/finish.py --file "$TMPDIR/digest.md"       # архів + read <id> цитованих статей
python3 scripts/finish.py --file "$TMPDIR/digest.md" --mode topic --no-read-all  # topic/urls
python3 scripts/finish.py --file "$TMPDIR/digest.md" --no-read-all   # лише архів, нічого не позначає
cat "$TMPDIR/digest.md" | python3 scripts/finish.py --stdin
python3 scripts/finish.py --print-config

python3 scripts/slots.py --input candidates.json [--config config.yaml]  # відбір (SKILL.md → Selection contract)
python3 scripts/news_sim_check.py       # компактний контрактний чек (стан не змінює)
python3 scripts/news_sim_check.py --cap 5 --ceiling 1
python3 scripts/news_sim_check.py --report "${TMPDIR:-/tmp}/sim.md"
python3 scripts/feeds.py selftest       # без мережі й БД

python3 scripts/digest.py prep [--no-scan] [--print-config]   # єдина точка входу: forwards to prep.py
python3 scripts/digest.py select --input candidates.json --config "$NEWS_DIGEST_HOME/config.yaml"
python3 scripts/digest.py finish --file "$TMPDIR/digest.md" [--mode topic --no-read-all]
```

Порядок lifecycle: `prep → select → доставка → finish (архів + guarded read <id> цитованих статей) → state.json`
(`digest.LIFECYCLE`); підкоманди й коди виходу — `digest.ORDER` / `digest.EXIT_CODES`.

Коди виходу (звіряються тестом із `digest.EXIT_CODES`):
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
- `news_sim_check.py`: `0` усі перевірки тримаються; `1`/`2` є порушення або невалідні аргументи/`--report`.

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
