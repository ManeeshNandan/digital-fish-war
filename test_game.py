import unittest
from main import Room,player,stats
class GameTests(unittest.TestCase):
    def setUp(self):
        self.r=Room('TEST','a',dict(arena='Open Ocean',mode='Duel',max_players=2,duration=3))
        self.r.players={'a':player('A','#23e4ff','Open Ocean'),'b':player('B','#ff527d','Open Ocean')};self.r.start()
    def test_evolution(self):
        p=self.r.players['a'];self.r.evolve(p,300);self.assertEqual(p['level'],3);self.assertEqual(p['hp'],170)
    def test_food(self):
        p=self.r.players['a'];p.update(x=200,y=200);self.r.players['b'].update(x=900,y=500);self.r.food=[dict(x=200,y=200,kind='gold',id='1')];self.r.step();self.assertEqual(p['xp'],100);self.assertEqual(p['score'],75);self.assertEqual(p['level'],2)
    def test_bite(self):
        p,b=self.r.players.values();p.update(x=200,y=200,dx=1,dy=0,protect=0,input={'bite':True});b.update(x=230,y=200,protect=0);self.r.food=[];self.r.step();self.assertLess(b['hp'],100);self.assertEqual(p['score'],15)
    def test_shield(self):
        a,b=self.r.players.values();b.update(shield=1,protect=0);self.r.hurt(a,b,50);self.assertEqual(b['hp'],100);self.assertEqual(b['shield'],0)
    def test_boost_level_one(self):
        a,b=self.r.players.values();a.update(x=200,y=200,input={'right':True,'dash':True});b.update(x=900,y=500);self.r.food=[];self.r.step();x=a['x'];self.r.step();self.assertGreater(a['x']-x,15);self.assertGreater(a['dash'],0)
    def test_gun_short_tap(self):
        a,b=self.r.players.values();a.update(x=200,y=200,dx=1,dy=0,protect=0);b.update(x=320,y=200,protect=0);self.r.food=[];a['pending'].add('gun');self.r.step();self.assertEqual(len(self.r.projectiles),1)
        for _ in range(8):self.r.step()
        self.assertLess(b['hp'],100);self.assertFalse(a['pending'])
    def test_all_abilities_level_one(self):
        a,b=self.r.players.values();a.update(x=200,y=200,protect=0,input={'tail':True,'bubble':True,'rage':True});b.update(x=250,y=200,protect=0);self.r.food=[];self.r.step();self.assertTrue(all(a['cd'].get(k,0)>0 for k in ('tail','bubble','rage')))
if __name__=='__main__':unittest.main()
