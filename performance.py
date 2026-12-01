from datetime import date, timedelta
import json

def report(c):
    def rows(group):
        return [json.loads(r[0]) for r in c.execute('SELECT payload FROM records WHERE category=?',(group,))]
    workers={r['id']: {'id':r['id'],'name':r['name'],'service':r['detail'],'jobs':[]} for r in rows('providers')}
    for b in rows('bookings'):
        wid=b.get('worker_id')
        if not wid: continue
        if wid not in workers: workers[wid]={'id':wid,'name':b.get('worker_name',wid),'service':'Booking participant','jobs':[]}
        workers[wid]['jobs'].append({k:b.get(k) for k in ('id','name','status','date','completed_date','amount','rating','on_time')})
    return sorted(workers.values(),key=lambda w:w['name'])
