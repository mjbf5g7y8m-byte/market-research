# EU Small Exchanges Tracker

Sledování firem na malých evropských burzách pro **dlouhodobé investice** (value investing).

## Burzy

| Kód | Burza | Země |
|-----|-------|------|
| VIE | Wiener Börse | Rakousko |
| PRA | Pražská burza | Česko |
| WSE | Varšavská burza | Polsko |
| BUD | Budapešťská burza | Maďarsko |
| BVB | Bukurešťská burza | Rumunsko |
| LIS | Euronext Lisabon | Portugalsko |
| HEL | Nasdaq Helsinki | Finsko |
| OSL | Oslo Børs | Norsko |
| BRU | Euronext Brusel | Belgie |
| ATH | Aténská burza | Řecko |
| CPH | Nasdaq Kodaň | Dánsko |
| TAL/RIS/LIT | Nasdaq Baltic | Estonsko, Lotyšsko, Litva |

## Instalace

```bash
pip install -r requirements.txt
```

## Použití

### Aktualizace dat
```bash
python -m src.cli refresh
```

### Top kandidáti (skóre ≥ 60)
```bash
python -m src.cli top
```

### Seznam firem
```bash
python -m src.cli list --min-score 50 --exchange PRA
```

### Sledovat firmu
```bash
python -m src.cli watch KOMB.PR
```

### Web dashboard
```bash
python -m src.web.app
# → http://localhost:5000
```

## Skóre (0–100)

Kombinuje valuaci (P/E, P/B), ziskovost (ROE, marže), dividendy, zdraví (dluh/equity) a růst revenue.

- **60+** = potenciálně zajímavé pro dlouhodobé držení
- **40–59** = průměrné
- **<40** = slabší fundamenty

> ⚠️ Nikdy není investiční doporučení. Vždy vlastní due diligence.

## Přidání tickers

Uprav `config/exchanges.yaml` — přidej symbol do příslušné burzy a spusť `refresh`.
