import unittest

from sample.policy import can_approve


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.actor = {"role": "manager", "tenant": "alpha"}
        self.request = {"tenant": "alpha", "status": "pending", "amount": 10}

    def test_scoped_manager_can_approve(self):
        self.assertTrue(can_approve(self.actor, self.request))

    def test_reader_cannot_approve(self):
        self.actor["role"] = "reader"
        self.assertFalse(can_approve(self.actor, self.request))

    def test_other_tenant_cannot_approve(self):
        self.request["tenant"] = "beta"
        self.assertFalse(can_approve(self.actor, self.request))

    def test_completed_request_cannot_be_approved(self):
        self.request["status"] = "completed"
        self.assertFalse(can_approve(self.actor, self.request))

    def test_amount_must_be_bounded_positive_integer(self):
        for value in (0, -1, 101, True, 1.5, "10", None):
            with self.subTest(amount=value):
                self.request["amount"] = value
                self.assertFalse(can_approve(self.actor, self.request))

    def test_amount_boundaries(self):
        for value in (1, 100):
            self.request["amount"] = value
            self.assertTrue(can_approve(self.actor, self.request))
