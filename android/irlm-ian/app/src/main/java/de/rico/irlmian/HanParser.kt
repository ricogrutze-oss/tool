package de.rico.irlmian

/** Ein aus der HAN-Weboberfläche gelesener Wert. */
class HanValue(val obis: String, val name: String, val value: Double?, val unit: String, val rawText: String)

/**
 * Sucht im sichtbaren Text der HAN-Seite des Smart-Meter-Gateways nach OBIS-Kennzahlen
 * und dem jeweils folgenden Zahlenwert mit Einheit. Herstellerunabhängig (PPC, Theben, …).
 */
object HanParser {

    private val obisRe = Regex("""(\d{1,3})-(\d{1,3}):(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?:[.*](\d{1,3}))?""")
    private val numRe = Regex("""[-+]?\d[\d.  ']*(?:,\d+)?""")
    private val unitRe = Regex("""^\s*(kWh|MWh|Wh|kvarh|varh|kVAh|VAh|kW|MW|W|kvar|var|kVA|VA|V|A|Hz|°)""")

    fun parseNumber(s: String): Double? {
        var t = s.replace(" ", "").replace(" ", "").replace("'", "")
        t = t.trimEnd('.', ',')
        if (t.contains(',')) t = t.replace(".", "").replace(',', '.')
        else if (Regex("""^[1-9]\d{0,2}(\.\d{3})+$""").matches(t.trimStart('-', '+'))) t = t.replace(".", "")
        return t.toDoubleOrNull()
    }

    fun parse(text: String): List<HanValue> {
        val out = ArrayList<HanValue>()
        val seen = HashSet<String>()
        for (m in obisRe.findAll(text)) {
            val obis = "${m.groupValues[1]}-${m.groupValues[2]}:${m.groupValues[3]}.${m.groupValues[4]}.${m.groupValues[5]}"
            // Bereich bis zur nächsten Kennzahl (max. 120 Zeichen) nach einem Wert durchsuchen
            val start = m.range.last + 1
            val next = obisRe.find(text, start)?.range?.first ?: text.length
            val window = text.substring(start, minOf(next, start + 120))
            val nm = numRe.find(window)
            var value: Double? = null
            var unit = ""
            if (nm != null) {
                value = parseNumber(nm.value.trim())
                unit = unitRe.find(window.substring(nm.range.last + 1))?.groupValues?.get(1) ?: ""
            }
            val info = Obis.info(Obis.cde(obis))
            if (unit.isEmpty()) unit = info?.unit ?: ""
            val key = "$obis|$value"
            if (!seen.add(key)) continue
            out.add(HanValue(obis, info?.name ?: "OBIS $obis", value, unit, window.trim().take(60)))
        }
        return out
    }
}
