# -*- coding: utf-8 -*-
"""Автоматические тесты конвертера (модуль unittest)."""
import json, unittest
from converter_gui import (convert, detect_format, infer_value,
                           ConversionError, MAX_SIZE)

PRODUCTS_JSON = """[
  {
    "name": "Молоко Простоквашино",
    "price": 89.9,
    "store": "Пятёрочка",
    "in_stock": true
  },
  {
    "name": "Хлеб Бородинский",
    "price": 45,
    "store": "Магнит",
    "in_stock": false
  }
]"""


class TestConversions(unittest.TestCase):
    def test_01_json_to_xml(self):
        r = convert(PRODUCTS_JSON, "json", "xml")
        self.assertIn("<?xml", r)
        self.assertIn("<root>", r)
        self.assertIn("<name>Молоко Простоквашино</name>", r)
        self.assertIn("<price>89.9</price>", r)
        self.assertIn("<in_stock>true</in_stock>", r)

    def test_02_xml_to_json(self):
        xml = ('<root>'
               '<item><name>Молоко</name><price>89.9</price></item>'
               '<item><name>Хлеб</name><price>45</price></item>'
               '</root>')
        data = json.loads(convert(xml, "xml", "json"))
        self.assertEqual(data[0]["name"], "Молоко")
        self.assertEqual(data[1]["price"], 45)

    def test_03_roundtrip_json(self):
        src = '[{"name": "Молоко", "price": 89.9, "in_stock": true}]'
        xml = convert(src, "json", "xml")
        self.assertIsInstance(xml, str)
        back = convert(xml, "xml", "json")
        self.assertEqual(json.loads(back), json.loads(src))

    def test_04_attrs_roundtrip(self):
        src = ('<products>'
               '<product id="1" sku="007"><name>Молоко</name></product>'
               '<product id="2" sku="045"><name>Хлеб</name></product>'
               '</products>')
        r1 = convert(src, "xml", "json")
        self.assertIn('"@_id": 1', r1)
        self.assertIn('"@_sku": "007"', r1)
        r2 = convert(r1, "json", "xml")
        self.assertIn('<product id="1" sku="007">', r2)

    def test_05_products_catalog(self):
        r = convert(PRODUCTS_JSON, "json", "xml")
        self.assertIn("Пятёрочка", r)
        self.assertIn("Магнит", r)
        back = convert(r, "xml", "json")
        self.assertEqual(json.loads(back), json.loads(PRODUCTS_JSON))

    def test_06_single_key_list(self):
        r = convert('{"products": [{"name": "Молоко"}, {"name": "Хлеб"}]}',
                    "json", "xml")
        self.assertEqual(r.count("<products>"), 1)
        self.assertEqual(r.count("<item>"), 2)
        back = convert(r, "xml", "json")
        self.assertEqual(json.loads(back),
                         {"products": [{"name": "Молоко"}, {"name": "Хлеб"}]})

    def test_07_special_chars(self):
        src = '{"name": "Хлеб <Бородинский> & \u00abСвежий\u00bb"}'
        r = convert(src, "json", "xml")
        self.assertIn("Хлеб &lt;Бородинский&gt; &amp;", r)
        back = convert(r, "xml", "json")
        self.assertEqual(json.loads(back), json.loads(src))

    def test_08_broken_json(self):
        bad = ('{\n'
               '  "products": [\n'
               '    {"name": "Молоко"},\n'
               '    {"name": "Хлеб",},\n'
               '  ]\n'
               '}')
        r = convert(bad, "json", "xml")
        self.assertIsInstance(r, ConversionError)
        self.assertEqual(r.line, 4)

    def test_09_broken_xml(self):
        bad = ('<products>\n'
               '  <product>\n'
               '    <price>89.9\n'
               '  </product>\n'
               '</products>')
        r = convert(bad, "xml", "json")
        self.assertIsInstance(r, ConversionError)
        self.assertIn("XML", r.message)

    def test_10_empty(self):
        self.assertIsInstance(convert("", "json", "xml"), ConversionError)
        self.assertIsInstance(convert("   \n  ", "xml", "json"), ConversionError)

    def test_11_too_large(self):
        big = "x" * (MAX_SIZE + 1)
        self.assertIsInstance(convert(big, "json", "xml"), ConversionError)

    def test_12_detect_format(self):
        self.assertEqual(detect_format("products.json"), "json")
        self.assertEqual(detect_format("products.xml"), "xml")
        self.assertEqual(detect_format(None, "<x/>"), "xml")
        self.assertEqual(detect_format(None, "[1, 2]"), "json")
        self.assertEqual(detect_format(None, '{"a": 1}'), "json")
        with self.assertRaises(ConversionError):
            detect_format(None, "обычный текст")

    def test_13_infer_value(self):
        self.assertIs(infer_value("true"), True)
        self.assertIs(infer_value("false"), False)
        self.assertEqual(infer_value("45"), 45)
        self.assertEqual(infer_value("89.9"), 89.9)
        self.assertEqual(infer_value("007"), "007")
        self.assertEqual(infer_value("Молоко"), "Молоко")


if __name__ == "__main__":
    unittest.main()
