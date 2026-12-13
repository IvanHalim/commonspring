"""Changes in assumptions must move the expected work, not the number of transfers."""
import json
import unittest

from scripts.cost_model import DEFAULT, estimate


class PeriodCosts(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(DEFAULT.read_text())

    def model(self, **kwargs):
        return estimate(self.config, self.config["scenarios"]["base"] | kwargs)

    def test_baseline_and_hybrid_transfer(self):
        legacy = self.model(agreement_fraction=0)
        self.assertEqual(legacy["monthly_total_idr"], 17_596_911)
        self.assertEqual(legacy["extra_writes"], 0)
        shared = self.model(hybrid_share=0, personal_share=0)
        hybrid = self.model(hybrid_share=1, personal_share=0)
        self.assertEqual(shared["ownership_entries"], 800 + 8 + 96)
        self.assertEqual(hybrid["ownership_entries"], 2*(800 + 8) + 5*96)
        self.assertEqual(hybrid["payouts"], 96)
        self.assertEqual(shared["provider_idr"], hybrid["provider_idr"])
        self.assertGreater(hybrid["extra_writes"], shared["extra_writes"])

    def test_work_remains_visible_without_payment(self):
        base, free = self.model(), self.model(reviewer_hour_idr=0)
        self.assertEqual(base["reviewer_hours"], free["reviewer_hours"])
        self.assertEqual(base["monthly_total_idr"] - free["monthly_total_idr"], 207000)
        no_disputes = self.model(dispute_fraction=0)
        self.assertEqual(no_disputes["reviewer_hours"], 0)
        self.assertGreater(no_disputes["verification_hours"], 0)
        self.assertGreater(base["platform_hours"], no_disputes["platform_hours"])
        self.assertGreater(self.model(appeal_fraction=1)["reviewer_hours"], base["reviewer_hours"])

    def test_capacity_and_evidence(self):
        personal = self.model(personal_share=1, hybrid_share=0)
        self.assertEqual(personal["veto_reservations"], 0)
        self.assertGreater(self.model()["expiration_jobs"], personal["expiration_jobs"])
        self.assertGreater(self.model(bytes_per_evidence=200000)["storage_gib"], self.model()["storage_gib"])
        with self.assertRaises(ValueError):
            self.model(hybrid_share=1, personal_share=0.5)
