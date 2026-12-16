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
        self.assertEqual(legacy["monthly_total_idr"], 17_596_910)  # exact decimal tax ceiling
        self.assertEqual(legacy["extra_writes"], 0)
        shared = self.model(hybrid_share=0, personal_share=0)
        hybrid = self.model(hybrid_share=1, personal_share=0)
        self.assertEqual(shared["ownership_entries"], 800 + 8 + 25*96)
        self.assertEqual(hybrid["ownership_entries"], 2*(800 + 8) + 29*96)
        self.assertEqual(hybrid["payouts"], 96)
        self.assertLess(shared["provider_idr"], hybrid["provider_idr"])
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
        self.assertEqual(personal["opt_out_reservations"], 0)
        self.assertGreater(self.model()["expiration_jobs"], personal["expiration_jobs"])
        self.assertGreater(self.model(bytes_per_evidence=200000)["storage_gib"], self.model()["storage_gib"])
        with self.assertRaises(ValueError):
            self.model(hybrid_share=1, personal_share=0.5)

    def test_member_source_failure_checkpoint_and_custody_costs(self):
        base=self.model()
        for option in ("member_account_idr","source_authorization_idr","source_failure_fraction",
                       "custody_idr","recovery_fraction"):
            self.assertGreater(base["monthly_total_idr"],self.model(**{option:0})["monthly_total_idr"])
        self.assertGreater(self.model(compressed_checkpoint_mib=10)["checkpoint_gib"],base["checkpoint_gib"])
        self.assertGreater(self.model(opt_out_use=1)["opt_out_reservations"],base["opt_out_reservations"])
