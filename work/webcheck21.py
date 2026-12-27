import sys,time,os,json
from pathlib import Path
here=Path(__file__).parent.resolve()
sys.path.insert(0,str(here/'src'))
from PySide6.QtWidgets import QApplication
from challenge import Reader,approve
app=QApplication([])
import challenge
old=challenge.PublicOnly.interceptRequest
def show(self,r):
 u=r.requestUrl()
 if u.host()=='lm.ikale.io' and u.hasQuery():print('query path',u.path()[:65])
 old(self,r)
challenge.PublicOnly.interceptRequest=show
r=Reader()
t=time.monotonic()
pages=[]
def got(txts,error):
    global t
    if error:
        print('ERROR',error,flush=True);app.exit(1);return
    print('verified',approve(txts),[len(x) for x in txts],round(time.monotonic()-t,2),flush=True)
    pages.append(txts)
    if len(pages)==2:
        print('new set',pages[0]!=pages[1],flush=True)
        app.quit()
    else:
        t=time.monotonic()
        r.fetch(got)
r.fetch(got)
sys.exit(app.exec())
