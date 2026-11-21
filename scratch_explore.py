from src import loader, shots

res = {}
for gid in shots.game_ids():
    ev = loader.load_events(gid)
    ch = {c['id']: c for c in ev['chances']}
    for s in ev['shots']:
        c = ch[s['chanceId']]
        mchance = abs(c['homeStartScore'] - c['awayStartScore'])
        for name, clock, marg, per in [
            ('shotclock_chancemargin', s['startGameClock'], mchance, s['period']),
            ('chanceclock_chancemargin', c['startGameClock'], mchance, c['period']),
            ('endclock_chancemargin', s['endGameClock'], mchance, s['period']),
        ]:
            for b in (5, 6, 10):
                if clock is not None and per >= 4 and clock <= 300 and marg <= b:
                    res[(name, b)] = res.get((name, b), 0) + 1
for k in sorted(res):
    print(k, res[k])
