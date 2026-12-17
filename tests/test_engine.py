import unittest
from pathlib import Path
from engine import Scene,Engine,Point,leg
from unittest.mock import patch
import server

class Motion(unittest.TestCase):
    def setUp(self):
        self.s=Scene.model_validate_json(Path('examples/chengdu.json').read_text('utf-8-sig'))
        self.s.points=[Point(x=0,y=0),Point(x=.05,y=0),Point(x=.05,y=.05)]
    def test_clock(self):
        server.engine=e=Engine(self.s)
        server.last=0
        e.running=True
        with patch('server.clock',return_value=360): server.tick()
        self.assertEqual(e.elapsed,3600)
        self.assertAlmostEqual(e.distance,4500)
        e.running=False
        state=e.state()
        with patch('server.clock',return_value=400): server.tick()
        self.assertEqual(state,e.state())
        e.running=True
        with patch('server.clock',return_value=401): server.tick()
        self.assertAlmostEqual(e.distance,4512.5)

    def test_repeatability(self):
        e=Engine(self.s)
        f=Engine(Scene.model_validate_json(self.s.model_dump_json()))
        e.advance(5000)
        for i in range(5000): f.advance(1)
        self.assertLess(leg(e.pos,f.pos)[0],.001)
        self.assertAlmostEqual(e.heading,0)
        e.advance(5000)
        self.assertTrue(e.done)
        self.assertEqual(e.pos,self.s.points[-1])
    def test_wait(self):
        self.s.points[1].wait=30
        e=Engine(self.s)
        e.advance(e.length/2/1.25+10)
        self.assertAlmostEqual(e.wait,20)
        e.advance(21)
        self.assertAlmostEqual(e.distance,e.length/2+1.25)
    def test_manual(self):
        e=Engine(self.s)
        e.steer(1,1,True)
        e.advance(10)
        self.assertAlmostEqual(e.heading,45)
        self.assertAlmostEqual(e.distance,25)
        e.steer(0,0)
        e.advance(10)
        self.assertAlmostEqual(e.distance,25)
    def test_cycles(self):
        for mode in ('loop','return'):
            self.s.repeat=mode
            e=Engine(self.s)
            e.advance(e.length/1.25+10)
            self.assertAlmostEqual(e.progress,12.5)

