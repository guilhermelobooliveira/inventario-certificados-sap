import io
import unittest
from datetime import date

from cert_inventory.analyzer import Certificate, InventoryError, analyze, read_inventory, summarize

HEADER = "id,common_name,subject,issuer,valid_from,expires_on,environment,owner,notes\n"


def row(cert_id="A1", valid_from="2025-01-01", expires_on="2026-01-01", extra="nota de teste"):
    return f"{cert_id},api.exemplo.test,CN=api.exemplo.test,CA Ficticia,{valid_from},{expires_on},DEV,Equipe Demo,{extra}\n"


class ReadInventoryTests(unittest.TestCase):
    def test_reads_utf8_csv_and_trims_fields(self):
        records = read_inventory(io.StringIO(HEADER + " A1 , api.exemplo.test ,CN=x,CA,2025-01-01,2027-01-01,DEV,Equipe,nota\n"))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].id, "A1")
        self.assertEqual(records[0].common_name, "api.exemplo.test")
        self.assertEqual(records[0].valid_from, date(2025, 1, 1))

    def test_missing_required_column_is_rejected(self):
        with self.assertRaisesRegex(InventoryError, "owner"):
            read_inventory(io.StringIO("id,common_name\nA1,x\n"))

    def test_bad_date_reports_line_and_field(self):
        with self.assertRaisesRegex(InventoryError, "linha 2.*expires_on"):
            read_inventory(io.StringIO(HEADER + row(expires_on="31/12/2026")))

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaisesRegex(InventoryError, "id duplicado"):
            read_inventory(io.StringIO(HEADER + row("A1") + row("A1", expires_on="2027-01-01")))

    def test_reversed_validity_dates_are_rejected(self):
        with self.assertRaisesRegex(InventoryError, "anterior a valid_from"):
            read_inventory(io.StringIO(HEADER + row(valid_from="2027-01-01", expires_on="2026-01-01")))

    def test_extra_csv_field_is_rejected(self):
        with self.assertRaisesRegex(InventoryError, "mais campos"):
            read_inventory(io.StringIO(HEADER + row(extra="nota,inesperada")))

    def test_empty_inventory_is_rejected(self):
        with self.assertRaisesRegex(InventoryError, "não contém registros"):
            read_inventory(io.StringIO(HEADER))

    def test_malformed_quoting_is_rejected(self):
        malformed = HEADER + 'A1,api.test,CN=api.test,CA,2025-01-01,2027-01-01,DEV,Equipe,"nota sem fechamento\n'
        with self.assertRaisesRegex(InventoryError, "CSV inválido"):
            read_inventory(io.StringIO(malformed))


class AnalyzeTests(unittest.TestCase):
    def make(self, cert_id, start, end):
        return Certificate(cert_id, cert_id, "subject", "issuer", date.fromisoformat(start),
                           date.fromisoformat(end), "TEST", "Equipe", "demo")

    def test_classifies_all_states_and_inclusive_boundary(self):
        reference = date(2026, 6, 1)
        items = [
            self.make("expired", "2024-01-01", "2026-05-31"),
            self.make("today", "2025-01-01", "2026-06-01"),
            self.make("boundary", "2025-01-01", "2026-07-01"),
            self.make("later", "2025-01-01", "2026-07-02"),
            self.make("future", "2026-06-02", "2026-07-01"),
        ]
        result = analyze(items, reference, warning_days=30)
        self.assertEqual([c.status for c in result], ["EXPIRADO", "VENCE_EM_BREVE", "VENCE_EM_BREVE", "VALIDO", "AINDA_NAO_VALIDO"])
        self.assertEqual([c.days_remaining for c in result], [-1, 0, 30, 31, 30])

    def test_expiry_today_is_not_expired_and_zero_window_is_supported(self):
        result = analyze([self.make("today", "2020-01-01", "2026-06-01")], date(2026, 6, 1), 0)
        self.assertEqual(result[0].status, "VENCE_EM_BREVE")

    def test_negative_warning_window_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "maior ou igual"):
            analyze([], date(2026, 1, 1), -1)

    def test_summary_counts_every_status(self):
        records = [self.make("x", "2020-01-01", "2026-05-31"), self.make("y", "2020-01-01", "2027-01-01")]
        self.assertEqual(summarize(analyze(records, date(2026, 6, 1))),
                         {"total": 2, "EXPIRADO": 1, "VENCE_EM_BREVE": 0, "VALIDO": 1, "AINDA_NAO_VALIDO": 0})


if __name__ == "__main__":
    unittest.main()
