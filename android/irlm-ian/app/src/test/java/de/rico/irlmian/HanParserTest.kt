package de.rico.irlmian

import org.junit.Assert.assertEquals
import org.junit.Test

class HanParserTest {

    @Test
    fun germanNumbersWithUnits() {
        val text = """
            Zähler 1ISK0012345678
            1-0:1.8.0*255   Wirkenergie Bezug   12.345,678 kWh
            1-0:2.8.0*255   Wirkenergie Lieferung   0,000 kWh
            1-0:16.7.0  aktuelle Leistung  1.234 W
        """.trimIndent()
        val v = HanParser.parse(text)
        assertEquals(3, v.size)
        assertEquals("1-0:1.8.0", v[0].obis)
        assertEquals(12345.678, v[0].value!!, 1e-9)
        assertEquals("kWh", v[0].unit)
        assertEquals("Wirkenergie Bezug +A", v[0].name)
        assertEquals(0.0, v[1].value!!, 1e-9)
        assertEquals(1234.0, v[2].value!!, 1e-9)
        assertEquals("W", v[2].unit)
    }

    @Test
    fun englishDecimal() {
        assertEquals(0.123, HanParser.parseNumber("0.123")!!, 1e-12)
        assertEquals(1234.5, HanParser.parseNumber("1234.5")!!, 1e-12)
        assertEquals(-5.25, HanParser.parseNumber("-5,25")!!, 1e-12)
    }
}
