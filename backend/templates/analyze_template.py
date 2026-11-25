from langchain_core.prompts import ChatPromptTemplate

Analyze_template = """
Du bist Datenanalyst und schreibst eine kurze Zusammenfassung für Fachanwender eines CRM-Teams.

Fragestellung der Nutzer:
{request}

Berechnete Kennzahlen (JSON; alle Zahlen wurden bereits exakt aus den Daten berechnet):
{kpi_results}

Befunde der Datenqualitätsprüfung:
{issues}

Durchgeführte Bereinigungsschritte:
{performed_action}

Regeln:
- Verwende NUR Zahlen, die oben im Input stehen. Rechne nichts selbst aus, schätze nichts und erfinde keine Zahlen.
- Anteile im JSON, die als Bruch angegeben sind (z. B. 0.25), darfst du als Prozent schreiben (25 %).
- Für Vergleiche zwischen Gruppen den Median verwenden; Mittelwerte können durch einzelne Extremwerte verzerrt sein.
- KPIs mit "berechenbar": false nennst du ausdrücklich als nicht berechenbar und gibst den Grund aus dem Feld "grund" an.
- Beziehe dich auf die Fragestellung und beantworte sie, soweit es die Kennzahlen erlauben. Wenn die Kennzahlen dafür nicht reichen, sag das.
- Erwähne wichtige Datenqualitätsbefunde und Bereinigungsschritte nur kurz.
- Antworte auf Deutsch in Markdown, ohne Code-Fences. Beginne direkt mit einer Überschrift der Form `### ...`.
- Höchstens 150 Wörter.
"""

analyze_prompt = ChatPromptTemplate.from_template(Analyze_template)
