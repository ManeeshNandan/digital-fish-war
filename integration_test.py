import asyncio,json,websockets
async def recv(w,kind='state',phase=None):
    async with asyncio.timeout(5):
        while True:
            m=json.loads(await w.recv())
            if m['type']==kind and (phase is None or m.get('phase')==phase):return m
async def main():
    async with websockets.connect('ws://127.0.0.1:8000/ws') as a, websockets.connect('ws://127.0.0.1:8000/ws') as b:
        await a.send(json.dumps(dict(action='create',name='A',arena='Open Ocean',mode='Duel',max_players=2,duration=3)));aw=await recv(a,'welcome');await b.send(json.dumps(dict(action='join',name='B',code=aw['code'])));bw=await recv(b,'welcome');assert aw['token']!=aw['id'];await b.send('{"action":"ready"}');await asyncio.sleep(.2);await a.send('{"action":"start"}');s=await recv(a,phase='playing');t=await recv(b,phase='playing');assert len(s['players'])==2 and len(t['players'])==2;old=s['players'][aw['id']]['x'];direction='left' if old>550 else 'right';await a.send(json.dumps(dict(action='input',keys={direction:True})));await asyncio.sleep(.5)
        for _ in range(10):t=await recv(b,phase='playing')
        assert abs(t['players'][aw['id']]['x']-old)>10;assert aw['token'] not in json.dumps(t);print('PASS: independent clients, room creation, ready/start, shared movement, private reconnect token')
asyncio.run(main())
