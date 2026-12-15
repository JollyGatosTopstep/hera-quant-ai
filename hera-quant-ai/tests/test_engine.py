import unittest
from engine import run,load
class Smoke(unittest.TestCase):
    def test_empty(self): self.assertEqual(run([],{}),[])
    def test_missing_session(self):
        from datetime import datetime,timezone
        self.assertEqual(run([(datetime.now(timezone.utc),1,2,0,1)],{}),[])
if __name__=='__main__': unittest.main()
