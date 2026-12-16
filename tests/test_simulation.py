import random
import unittest

from commonspring.schemas import Simulation
from commonspring.simulation import simulate


class SimulationTests(unittest.TestCase):
    def test_known_scenario(self):
        result = simulate(Simulation(members=30,monthly_contribution=100000,starting_balance=0,
                                     reserve_floor=1000000,months=1,missed_pct=0,requests_per_month=2,
                                     request_amount=1500000,shock_month=0,shock_requests=0))
        row = result['rows'][0]
        self.assertEqual(row['contributions'],3000000)
        self.assertEqual(row['paid'],1500000)
        self.assertEqual(row['unmet'],1500000)
        self.assertEqual(row['closing'],1500000)

    def test_no_contributions_and_no_starting_fund(self):
        result = simulate(Simulation(missed_pct=100,starting_balance=0))
        self.assertEqual(result['total_paid'],0)
        self.assertEqual(result['ending_balance'],0)
        self.assertGreater(result['total_unmet'],0)

    def test_rounding_missed_members_up(self):
        result = simulate(Simulation(members=3,missed_pct=10,monthly_contribution=100))
        self.assertEqual(result['missed_members'],1)
        self.assertEqual(result['monthly_inflow'],200)

    def test_shock_and_unmet_requests_do_not_roll_forward(self):
        result = simulate(Simulation(members=3,monthly_contribution=100,starting_balance=0,
                                     reserve_floor=0,months=2,missed_pct=0,requests_per_month=0,
                                     request_amount=200,shock_month=1,shock_requests=5))
        self.assertEqual(result['rows'][0]['paid'],200)
        self.assertEqual(result['rows'][0]['unmet'],800)
        self.assertEqual(result['rows'][1]['requested'],0)
        self.assertEqual(result['ending_balance'],400)

    def test_generated_scenarios_conserve_money(self):
        random.seed(20261207)
        for _ in range(100):
            settings = Simulation(members=random.randint(3,50),monthly_contribution=random.randint(1,1000000),
                starting_balance=random.randint(0,5000000),reserve_floor=random.randint(0,3000000),
                months=random.randint(1,24),missed_pct=random.randint(0,100),requests_per_month=random.randint(0,10),
                request_amount=random.randint(1,1000000),shock_month=random.randint(0,24),shock_requests=random.randint(0,10))
            result = simulate(settings)
            self.assertEqual(result['ending_balance'], settings.starting_balance + result['monthly_inflow'] * settings.months - result['total_paid'])
            for row in result['rows']:
                self.assertEqual(row['closing'],row['opening']+row['contributions']-row['paid'])
                self.assertEqual(row['requested'],row['paid']+row['unmet'])
                self.assertGreaterEqual(row['closing'],0)
                if row['paid']:
                    self.assertGreaterEqual(row['closing'],settings.reserve_floor)


class AgreementComparison(unittest.TestCase):
    def test_same_schedule_integer_sources_uncertainty_and_renewals(self):
        from commonspring.simulation import compare_terms
        result = compare_terms(42)
        self.assertEqual(result, compare_terms(42))
        self.assertNotEqual(result["items"], compare_terms(81)["items"])
        self.assertEqual(len(result["items"]),15)
        money = {r["paid"]+r["unused"]+r["reserved"] for r in result["items"]}
        self.assertEqual(len(money),1)
        for scenario in {r["scenario"] for r in result["items"]}:
            self.assertEqual(len({r["requested"] for r in result["items"] if r["scenario"]==scenario}),1)
        for r in result["items"]:
            self.assertEqual(r["paid"],sum(r["distribution"]))
            self.assertEqual(r["paid"],r["gifts"]+r["shared"]+r["own"])
            self.assertEqual(r["recommitted"],0)
            self.assertEqual(sum(r["deductions"]),r["paid"])
            self.assertEqual(sum(r["remaining_claims"]),r["unused"])
            self.assertEqual(r["unmet"],r["requested"]-r["paid"])
            if r["arrangement"]=="personal":
                self.assertEqual(r["shared"]+r["no_quorum"]+r["opt_outs"]+r["rejected"],0)
            if r["arrangement"]=="shared" and r["requests"] in (4,40):
                self.assertEqual(r["protection_pct"],100/r["requests"])
                self.assertGreaterEqual(r["opt_outs"],3)
                self.assertEqual(r["declined_attempts"],1)
        self.assertTrue(any(r["reserved"] and r["pending_opt_outs"] for r in result["items"]))
