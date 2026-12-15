"""Reproducibly turn the downloaded OSM XML into a bounded local map and graph."""
import xml.etree.ElementTree as ET
import json, math
from pathlib import Path
root=ET.parse('research_osm.txt').getroot()
nodes={x.attrib['id']:[float(x.attrib['lat']),float(x.attrib['lon'])] for x in root.findall('node')}
def tags(x): return {y.attrib['k']:y.attrib['v'] for y in x.findall('tag')}
ways={x.attrib['id']:x for x in root.findall('way')}
def coords(w):return [nodes[n.attrib['ref']] for n in w.findall('nd')]
boundary=coords(ways['202365904'])
def inside(p):
 y,x=p; result=False
 for i,a in enumerate(boundary):
  b=boundary[i-1]
  if (a[0]>y)!=(b[0]>y) and x<(b[1]-a[1])*(y-a[0])/(b[0]-a[0])+a[1]:result=not result
 return result
def dist(a,b):
 return math.hypot((a[0]-b[0])*111195,(a[1]-b[1])*111195*math.cos(a[0]*math.pi/180))
paths=[]; graphnodes={}; edges=[]; areas=[]; pois=[]
for wid,w in ways.items():
 t=tags(w); ps=coords(w)
 if not any(inside(p) for p in ps):continue
 if t.get('highway') in ['footway','path','pedestrian','steps','service'] and t.get('access') not in ['private','no'] and t.get('foot')!='no':
  refs=[n.attrib['ref'] for n in w.findall('nd')]
  for a,b in zip(refs,refs[1:]):
   if not inside(nodes[a]) or not inside(nodes[b]):continue
   graphnodes[a]=nodes[a];graphnodes[b]=nodes[b]
   edges.append([a,b,round(dist(nodes[a],nodes[b]),2)])
  paths.append({'id':wid,'points':ps,'kind':t['highway']})
 if ps[0]==ps[-1] and (t.get('building') or t.get('natural') in ['water','wood'] or t.get('landuse') in ['forest','grass'] or t.get('leisure') in ['pitch','garden'] or t.get('attraction')=='animal' or t.get('tourism')=='zoo'):
  areas.append({'id':wid,'points':ps,'kind':'water' if t.get('natural')=='water' else 'building' if t.get('building') else 'animal' if t.get('attraction')=='animal' or t.get('tourism')=='zoo' else 'green','name':t.get('name','')})
 if t.get('name') and (t.get('building') or t.get('attraction') or t.get('tourism') or t.get('leisure')):
  pois.append({'id':wid,'name':t['name'],'position':[sum(p[i] for p in ps[:-1])/max(1,len(ps)-1) for i in (0,1)]})
# Preserve OSM topology; never draw synthetic connectors between disconnected ways.
adj={i:[] for i in graphnodes}
for a,b,_ in edges:adj[a].append(b);adj[b].append(a)
components=[];seen=set()
for n in adj:
 if n in seen:continue
 stack=[n];comp=set()
 while stack:
  k=stack.pop()
  if k in comp:continue
  comp.add(k);stack.extend(adj[k])
 seen.update(comp);components.append(comp)
main=max(components,key=len)
graphnodes={k:v for k,v in graphnodes.items() if k in main};edges=[e for e in edges if e[0] in main and e[1] in main]
# Densify existing segments without changing geometry or joining unrelated ways.
dense=[]
for idx,(a,b,w) in enumerate(edges):
 pa,pb=graphnodes[a],graphnodes[b]; steps=max(1,math.ceil(w/8)); last=a
 for j in range(1,steps):
  key=f'interp_{idx}_{j}';graphnodes[key]=[pa[k]+(pb[k]-pa[k])*j/steps for k in (0,1)]
  dense.append([last,key,w/steps]);last=key
 dense.append([last,b,w/steps])
edges=dense
def nearest(p):return min(graphnodes,key=lambda k:dist(graphnodes[k],p))
zones=[]
for key,wid in [('midget','1020822310'),('monkey','629007077'),('tropical','629022501'),('sea','629324591'),('fierce','629126222'),('waterfowl','629022478'),('herbivore','629126184')]:
 ps=coords(ways[wid])[:-1];center=[sum(p[i] for p in ps)/len(ps) for i in (0,1)]
 zones.append({'id':key,'name':'초식동물마을' if key=='herbivore' else tags(ways[wid])['name'],'position':center,'osm_way':wid,'node':nearest(center),'location_status':'GUIDE_AREA_UNVERIFIED' if key=='herbivore' else 'OSM_ZONE_ONLY','enclosure_verified':False,'location_note':'OSM 사슴마을 일대의 안내용 분류. 현재 초식동물마을 위치는 현장 확인 필요.' if key=='herbivore' else 'OSM 구역 대표 지점; 종별 현재 위치는 미확인.'})
# Named building / mapped gate points. No guessed entrance coordinates.
startpoints=[('main','정문',coords(ways['416764452'])[0],'way/416764452')]
for n in root.findall('node'):
 t=tags(n)
 if t.get('barrier')=='gate' and inside(nodes[n.attrib['id']]):
  startpoints.append((n.attrib['id'],t.get('name','공원 출입 지점 (OSM)'),nodes[n.attrib['id']],'node/'+n.attrib['id']))
starts=[{'id':i,'name':name+f' 방면 보행로 (입구에서 {round(dist(p,graphnodes[nearest(p)]))}m)','position':graphnodes[nearest(p)],'node':nearest(p),'source':source,'snap_m':round(dist(p,graphnodes[nearest(p)]))} for i,name,p,source in startpoints]
starts += [{'id':z['id'],'name':z['name']+' 주변','position':graphnodes[z['node']],'node':z['node'],'source':'way/'+z['osm_way'],'snap_m':0} for z in zones[:3]]
data={'source':'© OpenStreetMap contributors · ODbL 1.0','retrieved_at':'2026-11-20','boundary_source':'OSM way/202365904 (official surveyed boundary not provided)','boundary':boundary,'paths':paths,'areas':areas,'pois':pois,'zones':zones,'starts':starts,'nodes':graphnodes,'edges':edges,'route_status':'OSM_UNVERIFIED_DEMO','notes':'OpenStreetMap topology only. Not surveyed. Core species markers refer to historical named zones, not verified current enclosures.'}
Path('src/data/park.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
Path('public/paths.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[{'type':'Feature','properties':{'osm_way':p['id'],'verification':'OSM_UNVERIFIED_DEMO'},'geometry':{'type':'LineString','coordinates':[[x[1],x[0]] for x in p['points']]}} for p in paths]},ensure_ascii=False))
Path('public/path_nodes.json').write_text(json.dumps({'nodes':graphnodes,'edges':edges}))
Path('public/enclosures.json').write_text(json.dumps(zones,ensure_ascii=False))
print(json.dumps({'nodes':len(graphnodes),'edges':len(edges),'paths':len(paths),'areas':len(areas),'zones':zones,'starts':starts},ensure_ascii=False,indent=2))
