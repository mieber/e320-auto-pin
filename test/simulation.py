#!/usr/bin/env python3
"""Spielt das Tasmota-Skript gegen einen nachgebauten Landis+Gyr E320 durch.

Aufruf:  python3 simulation.py [skriptdatei]

Fuehrt das echte Skript (>F alle 100 ms, >S jede Sekunde) mit einem kleinen
Scripter-Interpreter aus und prueft Stromausfaelle, WLAN-/MQTT-Luecken, falsche
PIN, Haenger usw. Am Ende steht "ERGEBNIS", Exitcode 0 = alles bestanden.

Grenzen: Nur der hier benutzte Teil der Skriptsprache ist nachgebaut, das
Zaehlermenue ist vereinfacht (PIN -> Menue 1 -> InF -> PIN-Sperre -> normal).
Der Test am echten Zaehler wird dadurch nicht ersetzt.
"""
import os,re,sys
HIER=os.path.dirname(os.path.abspath(__file__))
DATEI=sys.argv[1] if len(sys.argv)>1 else os.path.join(HIER,'..','tasmota','e320_auto_pin.txt')
SRC=open(DATEI,encoding='utf-8').read()
TEST_PIN=[3,7,0,2]  # Fantasie-PIN, die 0 ist Absicht
ANIMATION=3.2       # s bis die erste 0 erscheint
sec={};cur=None
for l in SRC.split('\n'):
    if l.startswith('>'): cur=l.split()[0]; sec[cur]=[]
    elif l.strip() and not l.startswith(';'): sec[cur].append(l.strip())
def parse(L,i=0):
    out=[]
    while i<len(L):
        l=L[i]
        if l in('endif','else'): return out,i
        if l.startswith('if '):
            conds=[('if',l[3:])];i+=1
            while L[i]!='then':
                a,b=L[i].split(' ',1); assert a in('and','or'); conds.append((a,b)); i+=1
            A,i=parse(L,i+1);B=[]
            if L[i]=='else': B,i=parse(L,i+1)
            assert L[i]=='endif'; out.append(('if',conds,A,B))
        else: out.append(('s',l))
        i+=1
    return out,i
P={k:parse(sec[k])[0] for k in('>F','>S')}
class Meter:
    def __init__(m): m.on=True;m.inf=True;m.lock=False;m.st='normal';m.t=0;m.last=0;m.lon=None;m.log=[];m.dig=[];m.anim=0;m.e=1000.0
    def outage(m): m.on=False
    def back(m): m.on=True;m.inf=False;m.lock=True;m.st='normal';m.dig=[];m.lon=None
    def light(m,on,t):
        if not m.on: m.lon=None; return
        if on and m.lon is None: m.lon=t
        if not on and m.lon is not None:
            d=t-m.lon;m.lon=None;m.pulse(d,t)
    def tick(m,t):
        if m.st=='pin' and t>m.anim and m.lon is None and t-max(m.last,m.anim)>=3:
            m.dig.append(m.cur);m.cur=0;m.last=t
            if len(m.dig)==4:
                ok=m.dig==TEST_PIN; m.log.append((round(t,1),'PIN',m.dig,ok)); m.st='m1' if ok else 'normal';m.dig=[]
        if m.st!='normal' and t-max(m.last,m.anim)>120: m.st='normal'
    def pulse(m,d,t):
        k='lang' if d>5 else 'kurz' if d<2 else '??'; m.last=t
        if m.st=='normal':
            if k=='kurz':
                m.anim=t+ANIMATION
                m.st='pin' if m.lock else 'm1'; m.cur=0;m.dig=[]
        elif m.st=='pin':
            if t>m.anim: m.cur=(m.cur+1)%10
        elif k=='lang':
            if m.st=='inf': m.inf=not m.inf;m.log.append((round(t,1),'InF',m.inf))
            if m.st=='lock': m.lock=not m.lock;m.log.append((round(t,1),'PIN-Sperre',m.lock))
        else: m.st={'m1':'inf','inf':'lock','lock':'normal'}[m.st]
class Head:
    def __init__(h,w,flash): h.w=w;h.flash=flash;h.boot()
    def boot(h):
        h.v={};h.s={}
        for l in sec['>D']:
            pm=l.startswith('p:'); n,x=(l[2:] if pm else l).split('=',1)
            if x[0]=='"': h.v[n]=x.strip('"')
            else: h.v[n]=h.flash.get(n,float(x)) if pm else float(x)
        h.sml=[0]*5;h.val=[0]*5;h.led=False;h.t0=h.w.t
    def ev(h,e):
        e=e.strip()
        m=re.fullmatch(r'"([^"]*)"\+s\(1\.0(\w+)\)\+"([^"]*)"',e)
        if m: return m[1]+str(int(h.v[m[2]]))+m[3]
        if e[0]=='"': return e.strip('"')
        tk=re.findall(r'\w+\[\d\]|\w+|[-+*/]',e);val=None;op='+';neg=False
        for x in tk:
            if x in '+-*/' :
                if val is None: neg=True
                else: op=x
                continue
            if x.startswith('sml['): y=h.sml[int(x[4])]
            elif x.startswith('smlv['):
                n=int(x[5])
                if n==0: h.val=[0]*5;y=0
                else: y=h.val[n]
            elif x=='millis': y=(h.w.t-h.t0)*1000
            elif x in('mqtts','wifis'): y=h.w.mqtt if x=='mqtts' else h.w.wifi
            elif x[0].isdigit(): y=float(x)
            else: y=h.v[x]
            if val is None: val=-y if neg else y
            else: val={'+':val+y,'-':val-y,'*':val*y,'/':val/y if y else 0}[op]
        return val
    def cond(h,c):
        r=None
        for a,x in c:
            m=re.fullmatch(r'(.+?)(==|!=|>=|<=|>|<)(.+)',x);l,rr=h.ev(m[1]),h.ev(m[3])
            b={'==':l==rr,'!=':l!=rr,'>=':l>=rr,'<=':l<=rr,'>':l>rr,'<':l<rr}[m[2]]
            r=b if r is None else (r and b) if a=='and' else (r or b)
        return r
    def run(h,B):
        for n in B:
            if n[0]=='if': h.run(n[2] if h.cond(n[1]) else n[3]); continue
            l=n[1]
            if l.startswith('=>'):
                h.w.cmd(l[2:])
            elif l.startswith('spin'):
                if l.startswith('spin('): h.led=l=='spin(1 0)'
            elif l=='svars':
                for k in('kz1','kz2','kz3','kz4','pok','zver'): h.flash[k]=h.v[k]
            else:
                m=re.fullmatch(r'(\w+)([-+*/]?=)(.+)',l);assert m and m[1] in h.v,l
                y=h.ev(m[3]);o=h.v[m[1]]
                h.v[m[1]]={'=':lambda:y,'+=':lambda:o+y,'-=':lambda:o-y}[m[2]]()
class World:
    def __init__(w,pin=True):
        w.t=0.0;w.n=0;w.mqtt=1;w.wifi=1;w.m=Meter();w.out=[];w.autos=0;w.on=True;w.mounted=True;w.freeze=0;w.stat=None
        w.h=Head(w,dict([('kz%d'%(i+1),float(z)) for i,z in enumerate(TEST_PIN)],pok=4711.,zver=0.) if pin else {})
    def cmd(w,c):
        if c.startswith('Publish2'):
            assert w.mqtt; w.out.append((round(w.t,1),'MQTT '+c.split()[-1]))
        elif c=='MqttRetry 300': w.autos+=w.h.v['zman']==0
        elif c.startswith('Discover'): 
            w.out.append((round(w.t,1),'Discover gueltig=%s'%w.h.val[1:]))
    def go(w,sec):
        end=w.t+sec
        while w.t<end-1e-9:
            w.n+=1;w.t=round(w.n*.1,1)
            m,h=w.m,w.h
            if w.n%10==3 and m.on:
                m.e+=0.0005
                if w.on and w.mounted:
                    h.sml[2]=round(m.e,3) if m.inf else int(m.e);h.sml[1]=5
                    for k in(1,2,4):h.val[k]=1
                    if m.inf: h.sml[3]=w.pw(w.n);h.val[3]=1
            if w.freeze>0: w.freeze-=.1
            elif w.on:
                h.run(P['>F'])
                if w.n%10==0: h.run(P['>S'])
            m.light(w.on and w.mounted and h.led,w.t); m.tick(w.t)
    pw=staticmethod(lambda n:1500+(n//10)%7)
    def press(w,b): w.h.v[b]=1.
    def kopf(w,on):
        w.on=on
        if on: w.h.boot()
        else: w.h.led=False
FEHLER=[]
def rep(name,w,inf,lock,nruns=None):
    runs=w.autos
    ok=(w.m.inf,w.m.lock)==(inf,lock) and (nruns is None or runs==nruns)
    if not ok: FEHLER.append(name)
    print(('OK   ' if ok else 'FAIL ')+name,'| InF',w.m.inf,'Sperre',w.m.lock,'Automatik-Starts',runs,'|',w.h.v['ztxt'],'zver',w.h.v['zver']);print('      ',[x for x in w.out],w.m.log if not ok else '')
def start(**k): w=World(**k);w.go(90);w.out.clear();return w
def outage(w,kopf,d=60):
    w.m.outage()
    if not kopf: w.kopf(False)
    w.go(d);w.m.back()
    if not kopf: w.kopf(True)
w=World();w.go(600);rep('Normalbetrieb',w,True,False,0)
w=World();w.pw=lambda n:0;w.go(900);rep('Leistung konstant 0 W',w,True,False,0)
w=start();outage(w,False);w.go(420);rep('Ausfall, Kopf down, HA up',w,True,False,1)
w=start();outage(w,True);w.go(420);rep('Ausfall, Kopf up',w,True,False,1)
w=start();outage(w,True,13);w.go(420);rep('Ausfall 13 s, Kopf up',w,True,False,1)
w=start();w.mqtt=0;outage(w,False);w.go(7200);a=len(w.m.log);w.mqtt=1;w.go(400);rep('HA 2 h weg, Kopf down (vorher Impulse: %d)'%a,w,True,False,1)
w=start();w.mqtt=0;outage(w,True);w.go(1800);w.mqtt=1;w.go(400);rep('HA weg, Kopf up',w,True,False,1)
w=start();w.mqtt=w.wifi=0;outage(w,False);w.go(1800);rep('WLAN dauerhaft weg -> wartet',w,False,True,0)
w=start();w.mqtt=0;w.go(900);w.mqtt=1;w.go(300);rep('Strom da, HA weg',w,True,False,0)
w=start();w.kopf(False);w.go(100);w.kopf(True);w.go(600);rep('Strom da, Kopf Neustart',w,True,False,0)
w=start();w.mounted=False;w.go(600);rep('Kopf abgenommen',w,True,False,0);w.mounted=True;w.go(600);rep(' wieder aufgesetzt',w,True,False,0)
w=start();w.mounted=False;outage(w,False);w.go(1000);a=len(w.m.log);w.mounted=True;w.go(420);rep('Ausfall, Kopf nicht aufgesetzt (Impulse %d)'%a,w,True,False,1)
w=start();w.m.inf=False;w.go(900);rep('InF von Hand aus',w,False,False,0)
w=start(pin=False);outage(w,False);w.go(600);rep('keine PIN gespeichert',w,False,True,0)
w=start();w.h.flash['kz1']=8.;outage(w,False);w.go(600);rep('falsche PIN',w,False,True,1)
for i in range(4): outage(w,False);w.go(600)
rep(' 5 Ausfaelle, max 3 Versuche',w,False,True,3)
w=start();outage(w,True);w.go(215);w.mounted=False;w.go(60);w.mounted=True;w.go(600);rep('Kopf mitten in PIN abgenommen',w,True,False,2)
w=start();outage(w,True);w.go(215);outage(w,False);w.go(500);rep('zweiter Ausfall im Ablauf',w,True,False,2)
w=start();outage(w,True);w.go(215);w.freeze=3;w.go(600);rep('Haenger 3 s im Ablauf -> Abbruch',w,False,True,1)
w=start();outage(w,True);w.go(60);w.press('b06');w.go(600);rep('manuell gedrueckt -> Automatik ruht',w,False,True,0);outage(w,True);w.go(420);rep(' naechster Ausfall',w,True,False,1)
w=start();w.mqtt=0;outage(w,False);w.go(60);w.h.v['zfrei']=1.;w.press('ball');w.go(200);rep('Knopf umschalten ohne HA',w,True,False,0);w.mqtt=1;w.go(400);rep(' danach HA zurueck',w,True,False,0)
w=start();outage(w,True);w.go(30)
for b in('ball','bpin'): w.press(b);w.go(5)
def felder(w,x): w.h.v.update(pz1=x,pz2=x,pz3=x,pz4=x)
def check(name,ok):
    if not ok: FEHLER.append(name)
    print(('OK   ' if ok else 'FAIL ')+name)
felder(w,5.);w.press('bsav');w.go(5)
check('gesperrt: Knoepfe wirkungslos, PIN unveraendert',w.h.v['zman']==0 and w.h.v['pph']==0 and w.h.v['kz1']==TEST_PIN[0])
w.go(420);rep('gesperrt: Automatik laeuft trotzdem',w,True,False,1)
w=start();w.h.v['zfrei']=1.;felder(w,5.);w.press('bsav');w.go(2)
check('freigegeben: PIN gespeichert, Haken bleibt',w.h.v['kz1']==5 and w.h.v['zfrei']==1)
w.press('bsav');w.go(2);check('leere Felder loeschen die PIN',w.h.v['pok']==0)
w.kopf(False);w.kopf(True);check('Haken nach Neustart aus',w.h.v['zfrei']==0)

print('ERGEBNIS:', 'alle bestanden' if not FEHLER else 'FEHLER in '+str(FEHLER)); sys.exit(bool(FEHLER))
