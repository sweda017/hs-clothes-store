import uuid

from django.core.management import call_command
from django.test import TestCase


class SeededTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_clothing", "--no-admin", verbosity=0)

    def setUp(self):
        self.sid = uuid.uuid4()
