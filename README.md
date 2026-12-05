# Google Trends für Home Assistant

Die aktuellen Suchbegriffe aus [Google Trends](https://trends.google.com/trending) als Entitäten in Home Assistant – für ein ganzes Land oder für ein Bundesland, einen Kanton bzw. eine Provinz.

*English: Home Assistant custom integration exposing Google's "Trending now" searches per country or state as sensors, with a new-trend event and a keyword binary sensor. UI setup, English and German translations, no API key.*

Dieses Projekt ist nicht mit Google verbunden und wird von Google nicht unterstützt.

## Installation

Voraussetzung: Home Assistant 2026.3 oder neuer.

1. **Einstellungen → Marketplace** (bis 2026.10: HACS) öffnen.
2. `https://github.com/cg089/ha-google-trends` als eigenes Repository der Kategorie **Integration** hinzufügen.
3. **Google Trends** herunterladen und Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Google Trends**.

## Regionen

Bei der Einrichtung wählst du eine Region. Für weitere Regionen fügst du die Integration erneut hinzu.

- Deutschland, Österreich und die Schweiz samt Bundesländern bzw. Kantonen sowie viele weitere Länder stehen in der Liste.
- Andere Codes wie `US-CA` oder `GB-ENG` lassen sich eintippen und werden beim Einrichten geprüft.
- **Städte oder Landkreise bietet Google hier nicht an.** Wer es lokaler möchte, nutzt den Stichwort-Filter.
- Kleine Regionen liefern weniger als zehn Begriffe, manche Schweizer Kantone zeitweise gar keine.

## Entitäten je Region

| Entität | Beispiel (Deutschland, Systemsprache Deutsch) | Inhalt |
|---|---|---|
| Top-Suchbegriff | `sensor.google_trends_deutschland_top_suchbegriff` | Zustand: Platz 1. Attribute `titles` (Begriffe) und `trends` (alle Details) |
| Platz 1 bis 10 | `sensor.google_trends_deutschland_platz_1` | Zustand: Begriff. Attribute `traffic`, `traffic_min`, `published`, `picture`, `news` |
| Neuer Trend | `event.google_trends_deutschland_neuer_trend` | Ereignis `new_trend` für jeden neu auftauchenden Begriff |
| Stichwort-Treffer | `binary_sensor.google_trends_deutschland_stichwort_treffer` | Nur mit Stichwörtern. An, solange ein Trend passt |

Die genauen Entitäts-IDs hängen von Sprache und Region ab.

`traffic` ist Googles grobe Angabe zum Suchvolumen (z. B. `2000+`), `traffic_min` dieselbe Zahl als Ganzzahl. Die großen Attribute (`trends`, `news`, `picture`, `matches`) werden nicht in der Datenbank gespeichert.

Ein Begriff gilt erst wieder als neu, wenn er 24 Stunden lang nicht in der Liste stand. Beim ersten Abruf wird kein Ereignis ausgelöst.

## Optionen

Über **Konfigurieren** am Eintrag:

- **Abrufintervall**: Standard 30 Minuten, mindestens 15.
- **Stichwörter**: zum Beispiel dein Ortsname. Geprüft werden Suchbegriff und Schlagzeilen, ohne Groß-/Kleinschreibung und ab Wortanfang: `köln` trifft „Kölner“.

Der Filter sieht nur die Begriffe, die in der gewählten Region gerade im Trend liegen. Er findet also nicht jede Nachricht aus deinem Ort.

## Dashboard-Karte

Markdown-Karte mit Trendliste und jeweils einer Schlagzeile, sortiert nach Suchvolumen (höchstes oben):

```yaml
type: markdown
title: Suchtrends Deutschland
content: |
  {%- set alle = state_attr('sensor.google_trends_deutschland_top_suchbegriff', 'trends') or [] %}
  {%- set sortiert = (alle | selectattr('traffic_min', 'number') | sort(attribute='traffic_min', reverse=true) | list) + (alle | rejectattr('traffic_min', 'number') | list) %}
  {%- for t in sortiert %}
  {{ loop.index }}. **{{ t.title }}** · {{ t.traffic or '' }}{% if t.news and t.news[0].url %} – [{{ t.news[0].source or 'News' }}]({{ t.news[0].url }}){% endif %}{{ '\n' }}
  {%- endfor %}
```

Begriffe mit gleichem Suchvolumen behalten Googles Reihenfolge, Begriffe ohne Angabe stehen am Ende. Die Sensoren „Platz 1 bis 10“ folgen weiterhin Googles Reihenfolge.

## Beispiel: Benachrichtigung bei neuem Trend

```yaml
alias: Neuer Suchtrend
triggers:
  - trigger: event.received
    target:
      entity_id: event.google_trends_deutschland_neuer_trend
    options:
      event_type:
        - new_trend
conditions:
  - condition: template
    value_template: "{{ (trigger.to_state.attributes.traffic_min or 0) >= 1000 }}"
actions:
  - action: notify.persistent_notification
    data:
      title: Neuer Suchtrend
      message: "{{ trigger.to_state.attributes.title }} ({{ trigger.to_state.attributes.traffic }})"
mode: queued
max: 20
```

## Datenquelle und Grenzen

Gelesen wird der öffentliche RSS-Feed `https://trends.google.com/trending/rss?geo=…`. Ein API-Schlüssel ist nicht nötig. Google sichert diesen Feed nicht als Schnittstelle zu; Format oder Verfügbarkeit können sich ändern. Es werden keine Daten über dein Zuhause übertragen, nur der gewählte Regionscode (und wie bei jedem Abruf deine IP-Adresse).

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install pytest-homeassistant-custom-component
.venv/bin/pytest
```

## Lizenz

[MIT](LICENSE)
