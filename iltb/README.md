# ILTB Guest Tracker

Sledování **všech hostů** podcastu [Invest Like the Best](https://colossus.com/series/invest-like-the-best/) — jejich veřejných dat, SEC filings, zpráv a nových výskytů. Denní scan každých 24h.

## Co sledujeme

| Zdroj | Data |
|-------|------|
| **ILTB RSS** | Všech ~587 epizod, ~500+ unikátních hostů |
| **SEC EDGAR** | 13F-HR (portfolia), Form 4 (insider), 8-K, 10-K/Q |
| **Google News** | Rozhovory, články, zmínky v médiích |
| **Nové epizody** | Když se host vrátí na ILTB |

## Instalace

```bash
cd iltb
pip install -r requirements.txt
```

## Použití

### 1. Import všech hostů (jednorázově)
```bash
python -m iltb.src.cli import
```

### 2. Denní scan (každých 24h)
```bash
python -m iltb.src.cli scan
# nebo kompletní pipeline:
python iltb/scripts/daily_scan.py
```

### 3. Denní přehled novinek
```bash
python -m iltb.src.cli digest
python -m iltb.src.cli digest -o data/digests/dnes.md
```

### 4. Munger/Buffett rozbor hosta
```bash
python -m iltb.src.cli analyze "Dan Loeb"
python -m iltb.src.cli analyze "Gavin Baker"
```

### 5. Web dashboard
```bash
python -m iltb.src.web
# → http://localhost:5001
```

### 6. Cron (automatický denní scan)
```bash
# Každý den v 7:00 UTC
0 7 * * * cd /path/to/market-research/iltb && python3 scripts/daily_scan.py >> data/scan.log 2>&1
```

## SEC mapování

V `config/sec_mappings.yaml` jsou předmapovaní klíčoví investoři (Loeb, Einhorn, Baker, Sacerdote, Burry…). Doplň další:

```yaml
- guest: "Jméno Hosta"
  cik: "0001234567"
  firm: "Název fondu"
  type: "hedge_fund"
```

CIK najdeš na [SEC EDGAR](https://www.sec.gov/edgar/searchedgar/companysearch).

## Příkazy

| Příkaz | Popis |
|--------|-------|
| `import` | Stáhne všechny epizody a hosty z RSS |
| `scan` | SEC + zprávy za posledních 24h |
| `digest` | Markdown přehled novinek |
| `analyze "Host"` | Munger/Buffett framework rozbor |
| `list` | Seznam hostů |
| `list --sec-only` | Jen SEC-mapped investoři |
| `watch "Host"` | Přidat do prioritního sledování |
| `stats` | Statistiky trackeru |

## Architektura

```
iltb/
├── config/
│   ├── settings.yaml      # RSS URL, limity
│   └── sec_mappings.yaml  # Host → SEC CIK
├── src/
│   ├── guests.py          # RSS parser, import hostů
│   ├── monitors.py        # SEC, news, epizody
│   ├── analyzer.py        # Digest + Munger rozbor
│   ├── cli.py             # CLI rozhraní
│   └── web.py             # Dashboard
├── scripts/
│   └── daily_scan.py      # Cron script
└── data/
    ├── iltb.db            # SQLite databáze
    └── digests/           # Denní reporty
```

> ⚠️ Není investiční doporučení. Data z veřejných zdrojů, vždy ověř v primárních dokumentech.
