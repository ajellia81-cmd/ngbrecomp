import hashlib
import unittest
from unittest.mock import patch
from cryptography.exceptions import InvalidTag
import reusable_input as m

class InputTests(unittest.TestCase):
    def setUp(self):
        self.fixture = b"XBEH" + b"fixture"
        self.key = b"A" * 32
        self.settings = patch.multiple(m, EXPECTED_SIZE=len(self.fixture),
            EXPECTED_SHA256=hashlib.sha256(self.fixture).hexdigest(),
            ENVELOPE_SIZE=len(m.MAGIC)+12+len(self.fixture)+16)
        self.settings.start()
        self.addCleanup(self.settings.stop)

    def test_roundtrip_randomized(self):
        a = m.seal(self.fixture,self.key)
        self.assertNotEqual(a,m.seal(self.fixture,self.key))
        self.assertEqual(m.unseal(a,self.key),self.fixture)

    def test_reject_wrong_key_and_tampering(self):
        a = m.seal(self.fixture,self.key)
        for blob, key in [(a,b"B"*32),(a[:-1]+bytes([a[-1]^1]), self.key)]:
            with self.assertRaises(InvalidTag): m.unseal(blob,key)

    def test_reject_truncation_and_wrong_executable(self):
        with self.assertRaises(ValueError): m.unseal(m.seal(self.fixture,self.key)[:-1],self.key)
        with self.assertRaises(ValueError): m.seal(b"XBEH" + b"fixturX",self.key)

if __name__ == '__main__': unittest.main()
