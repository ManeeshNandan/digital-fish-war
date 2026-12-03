import asyncio, json, math, random, secrets, sqlite3, time, socket
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

BASE=Path(__file__).resolve().parent
app=FastAPI(title='Digital Fish War')
app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')
W,H=1100,650
COLORS=['#23e4ff','#ff527d','#8aff70','#ffce45','#bd8aff','#ff9955','#f5a9ff','#eeeeee']
LEVELS=[(0,100,10,0,210),(100,130,16,.05,220),(300,170,25,.1,210),(600,220,35,.2,195),(1000,300,50,.3,175)]
FOODS={'plankton':(5,5,0,0,10,'.'),'shrimp':(15,10,0,15,18,'*'),'fish':(30,25,0,0,25,'><>'),'heal':(5,5,25,0,12,'+'),'energy':(10,10,0,50,15,'&'),'treasure':(0,100,0,0,0,'$'),'poison':(0,0,-20,0,0,'x'),'gold':(100,75,0,0,45,'@'),'shield':(0,25,0,0,0,'[B]'),'speed':(0,25,0,0,0,'[S]')}
KINDS=list(FOODS); WEIGHTS=[38,24,14,8,5,3,3,1,2,2]
MAPS={'Coral Kingdom':[(430,140,70,100),(620,410,75,100)],'Dark Abyss':[(300,220,100,70),(720,360,100,70)],'Sunken Ship':[(440,180,220,40),(440,400,220,40)],'Volcanic Ocean':[(280,150,75,75),(740,420,75,75)],'Open Ocean':[]}
ROOMS={}; DT=1/30

def db():
    c=sqlite3.connect(BASE/'finwars.db'); c.execute('CREATE TABLE IF NOT EXISTS results (id INTEGER PRIMARY KEY, played_at TEXT DEFAULT CURRENT_TIMESTAMP, room TEXT, mode TEXT, winner TEXT, scores TEXT)'); return c

def stats(p): return LEVELS[p['level']-1]
def distance(a,b): return math.hypot(a['x']-b['x'],a['y']-b['y'])
def blocked(x,y,arena): return any(a-18<x<a+w+18 and b-18<y<b+h+18 for a,b,w,h in MAPS[arena])
def spot(arena):
    while True:
        x,y=random.uniform(55,W-55),random.uniform(55,H-55)
        if not blocked(x,y,arena): return x,y

def player(name,color,arena):
    x,y=spot(arena)
    return dict(name=name,color=color,x=x,y=y,dx=1,dy=0,hp=100,xp=0,score=0,level=1,stamina=100,hunger=100,kills=0,deaths=0,food=0,damage=0,alive=True,respawn=0,shield=0,speed=0,dash=0,protect=2,cd={},input={},pending=set(),ready=False,connected=True)

class Room:
    def __init__(self,code,host,settings):
        self.code=code; self.host=host; self.settings=settings; self.players={}; self.sockets={}; self.tokens={}; self.phase='lobby'; self.food=[]; self.projectiles=[]; self.events=[]; self.remaining=settings['duration']*60; self.spawn=0; self.winner=''; self.saved=False; self.task=None; self.event_timer=25; self.event=''; self.event_left=0; self.tick=0
    def say(self,msg): self.events.append(msg); self.events=self.events[-5:]
    def start(self):
        self.phase='playing'; self.remaining=self.settings['duration']*60; self.food=[]; self.projectiles=[]; self.events=[]; self.winner=''; self.saved=False; self.event_timer=25; self.event=''; self.event_left=0
        for k,p in list(self.players.items()):
            if not p['connected']: del self.players[k]; continue
            self.players[k]=player(p['name'],p['color'],self.settings['arena'])
        for _ in range(65): self.addfood()
        self.say('Battle begins! Eat to evolve.')
    def addfood(self):
        x,y=spot(self.settings['arena']); k=random.choices(KINDS,WEIGHTS)[0]; self.food.append(dict(x=x,y=y,kind=k,id=secrets.token_hex(4)))
    def evolve(self,p,xp):
        old=stats(p)[1]; p['xp']+=xp; level=max(i+1 for i,l in enumerate(LEVELS) if p['xp']>=l[0]);
        if level>p['level']:
            p['level']=level; p['hp']+=stats(p)[1]-old; self.say(f"{p['name']} evolved to level {level}!")
    def hurt(self,a,b,d):
        if not b['alive'] or b['protect']>0:return
        if b['shield']>0: b['shield']-=1; return
        d=min(b['hp'],round(d*(1-stats(b)[3]))); b['hp']=max(0,b['hp']-d); a['damage']+=d; a['score']+=15
        if b['hp']<=0:
            b['alive']=False; b['deaths']+=1; b['respawn']=5; a['kills']+=1; a['score']+=250; self.evolve(a,150); self.say(f"{a['name']} defeated {b['name']}!")
    def attack(self,k,p,key,cost,cd,level,reach,mult):
        if not p['alive'] or not (p['input'].get(key) or key in p['pending']) or p['level']<level or p['stamina']<cost or p['cd'].get(key,0)>0:return
        p['stamina']-=cost;p['cd'][key]=cd
        if key=='dash':p['dash']=.85;return
        if key in ('bubble','gun'):
            self.projectiles.append(dict(x=p['x'],y=p['y'],dx=p['dx'],dy=p['dy'],owner=k,ttl=1.2 if key=='gun' else 1.4,kind=key,damage=stats(p)[2]*(.85 if key=='gun' else 1.4)));return
        for j,b in self.players.items():
            if j==k or not b['alive'] or not b['connected'] or distance(p,b)>reach:continue
            if self.settings['mode']=='Team Battle' and COLORS.index(p['color'])%2==COLORS.index(b['color'])%2:continue
            if key=='bite' and (b['x']-p['x'])*p['dx']+(b['y']-p['y'])*p['dy']< -8:continue
            if key=='bite' and p['level']>=b['level']+2 and b['hp']<=stats(b)[1]*.2:
                self.hurt(p,b,10000); p['hp']=min(stats(p)[1],p['hp']+stats(p)[1]*.3); p['hunger']=min(100,p['hunger']+50)
            else:self.hurt(p,b,stats(p)[2]*mult*(.8 if p['hunger']<30 else 1))
    def step(self):
        if self.phase!='playing':return
        self.remaining-=DT;self.spawn+=DT;self.event_timer-=DT;self.event_left=max(0,self.event_left-DT)
        if self.event_timer<=0:
            self.event_timer=35;self.event=random.choice(['Food Rain','Treasure Rush','Toxic Tide']);self.event_left=10;self.say(self.event+'!')
            if self.event=='Food Rain':
                for _ in range(30):self.addfood()
            if self.event=='Treasure Rush':
                for _ in range(8):
                    self.addfood();self.food[-1]['kind']='treasure'
        if self.spawn>.14 and len(self.food)<100:self.spawn=0;self.addfood()
        for k,p in self.players.items():
            if not p['connected']:continue
            if not p['alive']:
                if self.settings['mode'] not in ('Duel','Survival'):
                    p['respawn']-=DT
                    if p['respawn']<=0:
                        p['xp']=int(p['xp']*.7);p['level']=max(i+1 for i,l in enumerate(LEVELS) if p['xp']>=l[0]);p.update(alive=True,hp=stats(p)[1],stamina=100,hunger=100,protect=3);p['x'],p['y']=spot(self.settings['arena'])
                continue
            for a in ('speed','dash','protect'):p[a]=max(0,p[a]-DT)
            for a in p['cd']:p['cd'][a]=max(0,p['cd'][a]-DT)
            p['stamina']=min(100,p['stamina']+12*DT);p['hunger']=max(0,p['hunger']-(.5+.12*(p['level']-1))*DT)
            if p['hunger']==0:p['hp']=max(0,p['hp']-2*DT)
            if p['hunger']>80:p['hp']=min(stats(p)[1],p['hp']+.6*DT)
            if self.event_left and self.event=='Toxic Tide' and (p['x']<100 or p['x']>W-100 or p['y']<100 or p['y']>H-100):p['hp']=max(0,p['hp']-8*DT)
            i=p['input'];dx=int(bool(i.get('right')))-int(bool(i.get('left')));dy=int(bool(i.get('down')))-int(bool(i.get('up')));mag=math.hypot(dx,dy)
            if mag:
                dx/=mag;dy/=mag;p['dx'],p['dy']=dx,dy;v=stats(p)[4]*(2.6 if p['dash'] else 1.8 if p['speed'] else 1)*(.75 if p['hunger']<10 else 1);x=max(25,min(W-25,p['x']+dx*v*DT));y=max(25,min(H-25,p['y']+dy*v*DT))
                if not blocked(x,p['y'],self.settings['arena']):p['x']=x
                if not blocked(p['x'],y,self.settings['arena']):p['y']=y
            for key,cost,cd,level,reach,mult in [('bite',8,.6,1,55,1),('dash',12,2.5,1,0,0),('gun',4,.24,1,0,0),('tail',18,3,1,90,1.2),('bubble',20,5,1,0,0),('rage',35,20,1,140,2)]:self.attack(k,p,key,cost,cd,level,reach,mult)
            p['pending'].clear()
            for f in self.food[:]:
                if distance(p,f)<20+3*p['level']:
                    self.food.remove(f);x,s,h,e,hu,_=FOODS[f['kind']];self.evolve(p,x);p['score']+=s;p['food']+=1;p['hp']=max(0,min(stats(p)[1],p['hp']+h));p['stamina']=min(100,p['stamina']+e);p['hunger']=min(100,p['hunger']+hu)
                    if f['kind']=='shield':p['shield']=3
                    if f['kind']=='speed':p['speed']=8
            if p['hp']<=0 and p['alive']:p.update(alive=False,respawn=5,deaths=p['deaths']+1);self.say(p['name']+' was lost to the ocean.')
        for q in self.projectiles[:]:
            q['ttl']-=DT;q['x']+=q['dx']*(720 if q['kind']=='gun' else 480)*DT;q['y']+=q['dy']*(720 if q['kind']=='gun' else 480)*DT
            if q['ttl']<=0 or not (0<q['x']<W and 0<q['y']<H) or blocked(q['x'],q['y'],self.settings['arena']):self.projectiles.remove(q);continue
            a=self.players.get(q['owner'])
            if not a:self.projectiles.remove(q);continue
            for k,b in self.players.items():
                if k!=q['owner'] and b['alive'] and b['connected'] and distance(q,b)<24 and not (self.settings['mode']=='Team Battle' and COLORS.index(a['color'])%2==COLORS.index(b['color'])%2):self.hurt(a,b,q['damage']);self.projectiles.remove(q);break
        ps=[p for p in self.players.values() if p['connected']];alive=[p for p in ps if p['alive']];mode=self.settings['mode'];winner=None
        if not ps:return
        if mode in ('Duel','Survival') and len(alive)<=1 and not any(not p['connected'] and p['alive'] and time.monotonic()-p.get('disconnected_at',0)<30 for p in self.players.values()):winner=alive[0]['name'] if alive else 'Draw'
        elif mode=='Food Frenzy' and max(p['score'] for p in ps)>=1000:winner=max(ps,key=lambda p:p['score'])['name']
        elif self.remaining<=0:
            if mode=='Team Battle':
                scores=[sum(p['score'] for p in ps if COLORS.index(p['color'])%2==i) for i in (0,1)];winner='Draw' if scores[0]==scores[1] else ('Team Aqua' if scores[0]>scores[1] else 'Team Ember')
            else:
                rank=lambda p:(p['kills'],p['score']) if mode=='Deathmatch' else (p['score'],p['kills']);top=sorted(ps,key=rank,reverse=True);winner='Draw' if len(top)>1 and rank(top[0])==rank(top[1]) else top[0]['name']
        if winner is not None:self.finish(winner)
    def finish(self,winner):
        self.phase='results';self.winner=winner
        try:
            with db() as c:c.execute('INSERT INTO results(room,mode,winner,scores) VALUES(?,?,?,?)',(self.code,self.settings['mode'],winner,json.dumps([{k:p[k] for k in ('name','score','kills','deaths','food','level')} for p in self.players.values()])))
        except sqlite3.Error:self.say('Match history could not be saved.')
    def snapshot(self):
        return dict(type='state',code=self.code,host=self.host,phase=self.phase,settings=self.settings,players={k:{a:v for a,v in p.items() if a not in ('input','pending')} for k,p in self.players.items()},food=self.food,projectiles=self.projectiles,events=self.events,remaining=max(0,self.remaining),winner=self.winner,obstacles=MAPS[self.settings['arena']],event=self.event if self.event_left else '')
    async def run(self):
        while self.sockets or (self.phase=='playing' and any(time.monotonic()-p.get('disconnected_at',0)<30 for p in self.players.values())):
            start=time.monotonic();self.step();self.tick+=1
            if self.tick%2==0 or self.phase!='playing':
                payload=json.dumps(self.snapshot());pairs=list(self.sockets.items())
                async def send(k,ws):
                    try:await asyncio.wait_for(ws.send_text(payload),.2)
                    except Exception:
                        if self.sockets.get(k) is ws:self.sockets.pop(k,None);self.players[k]['connected']=False;self.players[k]['disconnected_at']=time.monotonic();self.players[k]['input']={};self.players[k]['pending'].clear()
                await asyncio.gather(*(send(k,ws) for k,ws in pairs))
            await asyncio.sleep(max(0,DT-(time.monotonic()-start)))
        ROOMS.pop(self.code,None)

@app.get('/')
def home():return FileResponse(BASE/'static/index.html')
@app.get('/rooms')
def rooms():return [dict(code=r.code,players=len(r.sockets),**r.settings) for r in ROOMS.values() if r.phase=='lobby']
@app.get('/history')
def history():
    with db() as c:return [dict(played_at=a,mode=b,winner=d,scores=json.loads(e)) for a,b,d,e in c.execute('SELECT played_at,mode,winner,scores FROM results ORDER BY id DESC LIMIT 30')]
@app.websocket('/ws')
async def ws_endpoint(ws:WebSocket):
    await ws.accept();r=None;k=None
    try:
        m=await asyncio.wait_for(ws.receive_json(),15);action=m.get('action');name=str(m.get('name','Fish')).strip()[:20] or 'Fish'
        if action=='create':
            code=secrets.token_hex(3).upper();k=secrets.token_hex(16);s=dict(arena=m.get('arena'),mode=m.get('mode'),max_players=int(m.get('max_players',2)),duration=int(m.get('duration',3)))
            if s['mode']=='Duel':s['max_players']=2
            if s['arena'] not in MAPS or s['mode'] not in ('Duel','Free for All','Team Battle','Food Frenzy','Survival','Deathmatch') or not 2<=s['max_players']<=8 or not 1<=s['duration']<=15:raise ValueError('Invalid settings')
            r=ROOMS[code]=Room(code,k,s)
        else:
            r=ROOMS.get(str(m.get('code','')).upper());k=m.get('token')
            if not r:raise ValueError('Room not found')
            k=next((j for j,t in r.tokens.items() if t==k),None) if isinstance(k,str) else None
            if not (k in r.players and not r.players[k]['connected']):
                k=None
                if r.phase!='lobby' or len(r.sockets)>=r.settings['max_players']:raise ValueError('Room full or match already started')
                k=secrets.token_hex(16)
        if k not in r.players:
            used={p['color'] for p in r.players.values() if p['connected']};color=next((c for c in COLORS if c not in used),COLORS[0]);r.players[k]=player(name,color,r.settings['arena']);r.tokens[k]=secrets.token_hex(24)
        r.players[k]['connected']=True;r.sockets[k]=ws;await ws.send_json(dict(type='welcome',id=k,token=r.tokens[k],code=r.code));
        if r.task is None:r.task=asyncio.create_task(r.run())
        while True:
            m=await ws.receive_json();a=m.get('action');p=r.players[k]
            if a=='input' and isinstance(m.get('keys'),dict):
                new={x:bool(m['keys'].get(x)) for x in ('up','down','left','right','bite','dash','gun','tail','bubble','rage')}
                if r.phase=='playing':p['pending'].update(x for x in ('bite','dash','gun','tail','bubble','rage') if new[x] and not p['input'].get(x))
                p['input']=new
            elif a=='ready' and r.phase=='lobby':p['ready']=not p['ready']
            elif a=='start' and k==r.host and r.phase=='lobby' and len(r.sockets)>=2 and all(p['ready'] for j,p in r.players.items() if j!=k and p['connected']):
                if r.settings['mode']!='Team Battle' or len(r.sockets)%2==0:r.start()
            elif a=='rematch' and k==r.host and r.phase=='results':
                r.phase='lobby';r.players={j:p for j,p in r.players.items() if p['connected']};
                for p in r.players.values():p['ready']=False;p['input']={};p['pending'].clear()
    except (WebSocketDisconnect,asyncio.TimeoutError):pass
    except Exception as e:
        try:await ws.send_json(dict(type='error',message=str(e) if isinstance(e,ValueError) else 'Connection error'))
        except Exception:pass
    finally:
        if r and k and r.sockets.get(k) is ws:
            r.sockets.pop(k,None);r.players[k]['connected']=False;r.players[k]['disconnected_at']=time.monotonic();r.players[k]['input']={};r.players[k]['pending'].clear()
            if r.host==k and r.sockets:r.host=next(iter(r.sockets))
            if r.phase=='lobby':r.players.pop(k,None);r.tokens.pop(k,None)
        try:await ws.close()
        except Exception:pass

if __name__=='__main__':
    with db():pass
    print('\nDigital Fish War — open http://localhost:8000 on host. Other players use host LAN IP:8000.')
    try:
        s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('192.0.2.1',80));print('Possible LAN address: http://'+s.getsockname()[0]+':8000');s.close()
    except OSError:pass
    uvicorn.run(app,host='0.0.0.0',port=8000)
