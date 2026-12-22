# config.yaml — ключі, типи, дефолти (references/setup-config.md)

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
| `feeds.feeds` | list мап `{name, url, topic?}` · `[]` | фіди читача: лише `https://` URL, які користувач надав і підтвердив дослівно; `topic` — необов'язковий рядок без `<…>` |

**`quotas.*.pattern`**: непорожній список рядків; кожен рядок тримиться (`strip()`) і матчиться без
регістру як підрядок у `title + tags` кластера (порожні/пробільні елементи не матчать; валідатор
їх не приймає) (заголовок і теги-категорії його канонічної статті; поля `summary` у вході
`prep.py` немає; секція й джерело НЕ перевіряються). `quotas.niche` — рівень 🟡+, тому niche патерн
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

