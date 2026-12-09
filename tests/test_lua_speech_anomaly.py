"""speech.lua: anomaly, transport and sector numbers digit by digit.

Casey's play, 2026-12-08: "Seven of Nine: Spatial anomaly 521. According to
the Starfleet database, it's known as a graviton ellipse." was read as
"five hundred twenty-one"; he wants "5 2 1" (memory: designations digit by
digit). The game writes anomaly 521 in all eight languages (locres, build
26128946): Anomalie, anomalia, anomalía, anomalie, аномалии, and with no
space after 異空間 and 异象. The same scan found three more designations,
English only: Medical Transport 136, Sector 001, sector 1385.
Runs the real speech.lua under lupa.
"""
import unittest

from tests.test_lua_speech_lvl import LvlTests, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class AnomalyNumberTests(unittest.TestCase):
    said = LvlTests.said

    def test_anomaly_in_every_language(self):
        cases = [
            ("Seven of Nine: Spatial anomaly 521. According to", "anomaly 5 2 1."),
            ("Does anomaly 521 have any weak point?", "anomaly 5 2 1 have"),
            ("Raumanomalie 521. In der Datenbank", "Raumanomalie 5 2 1."),
            ("Hat Anomalie 521 irgendwelche", "Anomalie 5 2 1 "),
            ("Anomalía espacial 521. Según", "espacial 5 2 1."),
            ("¿La anomalía 521 tiene algún punto débil?", "anomalía 5 2 1 "),
            ("L'anomalie 521 présente-t-elle", "anomalie 5 2 1 "),
            ("Czy anomalia 521 ma jakieś słabości?", "anomalia 5 2 1 "),
            ("Anomalia przestrzenna 521. Według", "przestrzenna 5 2 1."),
            ("У аномалии 521 есть", "аномалии 5 2 1 "),
            ("Пространственная аномалия 521. В базе", "аномалия 5 2 1."),
            ("異空間521に弱点はある？", "異空間5 2 1に"),
            ("空间异象521。根据", "异象5 2 1。"),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertIn(want, self.said(text))

    def test_other_designations(self):
        self.assertIn("Medical Transport 1 3 6 completely", self.said("leaving Medical Transport 136 completely visible."))
        self.assertIn("Sector 0 0 1 approximately", self.said("it passed through Sector 001 approximately"))
        self.assertIn("sector 1 3 8 5.", self.said("location Alpha Quadrant, sector 1385."))

    def test_other_designations_in_every_language(self):
        # From the locres files (Fable review, 2026-12-08).
        cases = [
            ("der Medizintransporter 136 vor", "Medizintransporter 1 3 6 vor"),
            ("dass sie Sektor 001 vor", "Sektor 0 0 1 vor"),
            ("Alpha-Quadrant, Sektor 1385. W", "Sektor 1 3 8 5."),
            ("al Transporte Médico 136 con", "Médico 1 3 6 con"),
            ("le Transport médical 136 vu", "médical 1 3 6 vu"),
            ("Quadrant Alpha, secteur 1385. Q", "secteur 1 3 8 5."),
            ("a transport medyczny 136 ca", "medyczny 1 3 6 ca"),
            ("kwadrant alfa, sektor 1385. J", "sektor 1 3 8 5."),
            ("медицинский транспорт 136 о", "транспорт 1 3 6 о"),
            ("через сектор 001 п", "сектор 0 0 1 п"),
            ("квадрант, сектор 1385. В", "сектор 1 3 8 5."),
            ("医療輸送船136号", "医療輸送船1 3 6号"),
            ("約300年前に星域001を", "星域0 0 1を"),
            ("宙域のセクター1385。", "セクター1 3 8 5。"),
            ("医疗运输船136也", "医疗运输船1 3 6也"),
            ("在300年前穿越了001星区", "了0 0 1星区"),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertIn(want, self.said(text))

    def test_ordinary_numbers_untouched(self):
        # The negative twin: other numbers beside the same words stay numbers.
        for text in ["521 Deuterium", "Sector 12", "transport 2 crew", "anomaly for 30 cycles",
                     "anomaly 12 of 15", "Sector 100 Deuterium", "Transport 100 crew", "Sektor 0012"]:
            with self.subTest(text=text):
                self.assertIn(text, self.said(text))
