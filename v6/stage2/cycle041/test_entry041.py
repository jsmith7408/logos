import unittest
from unittest.mock import patch
from logos_stage2 import cli041, __main__, run

class Entry(unittest.TestCase):
    def test_shared_entry(self):
        self.assertIs(cli041.main, __main__.main)
        self.assertIs(__main__.run, run)
    def test_current_arithmetic(self):
        self.assertEqual(run('{"operation":"add","input":["1/3","1/6"]}')['value'], '1/2')
