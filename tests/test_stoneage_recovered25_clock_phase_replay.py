import unittest
from tools.stoneage_recovered25_clock_phase_replay import (
    phase_intervals, descendant_clock, check_clock_samples, DESCENDANT_ERA,DAY,
)


class ClockPhaseTest(unittest.TestCase):
    def test_phase_domain_and_contiguous_intervals(self):
        v=[0]*100+[1]*200+[2]*724
        self.assertEqual(phase_intervals(v),[
            dict(first=0,last=99,phase=0),
            dict(first=100,last=299,phase=1),
            dict(first=300,last=1023,phase=2)])
        with self.assertRaises(ValueError):phase_intervals(v[:-1])
        with self.assertRaises(ValueError):phase_intervals(v[:-1]+[4])

    def test_periodicity_and_year_rollover(self):
        start=DESCENDANT_ERA+DAY*99
        rows=[descendant_clock(start+i) for i in range(DAY*2)]
        r=check_clock_samples(rows)
        self.assertEqual(r["distinct_hour_units"],1024)
        self.assertEqual(r["hour_rollover_indices"],[DAY])
        self.assertEqual(rows[DAY],(1,0,0))
        rows[DAY]=(0,99,0)
        with self.assertRaisesRegex(ValueError,"periodicity"):
            check_clock_samples(rows)


if __name__=="__main__":
    unittest.main()
