"""Build the route graph from every displayed path, with explicit visitor-front targets."""
import json,math
from pathlib import Path
p=Path('src/data/park.json');park=json.loads(p.read_text());supp=json.loads(Path('src/data/zoo-walkways.json').read_text())
def dist(a,b):
 r=math.pi/180;dl=(b[0]-a[0])*r;dn=(b[1]-a[1])*r
 return 6371000*2*math.asin(min(1,math.sqrt(math.sin(dl/2)**2+math.cos(a[0]*r)*math.cos(b[0]*r)*math.sin(dn/2)**2)))
park['paths']=[p for p in park['paths'] if not p['id'].startswith('zoo-walk-')]
def inside(pt):
 y,x=pt;hit=False;boundary=park['boundary']
 for i,a in enumerate(boundary):
  b=boundary[i-1]
  if (a[0]>y)!=(b[0]>y) and x<(b[1]-a[1])*(y-a[0])/(b[0]-a[0])+a[1]:hit=not hit
 return hit
for i,walk in enumerate(supp['walks']):park['paths'].append({'id':f'zoo-walk-{i}','kind':'footway','points':[supp['points'][k] for k in walk],'source':supp['provenance']['source'],'verification':supp['provenance']['status'],'name':'동물원 관람로'})
nodes={};edges=[];pairs=set()
def node(pt):
 key='p_'+str(round(pt[0]*1e7))+'_'+str(round(pt[1]*1e7));nodes[key]=pt;return key
for path in park['paths']:
 for a,b in zip(path['points'],path['points'][1:]):
  length=dist(a,b);steps=max(1,math.ceil(length/6));last=node(a)
  for j in range(1,steps+1):
   pt=[round(a[k]+(b[k]-a[k])*j/steps,7) for k in (0,1)];current=node(pt);key=tuple(sorted([last,current]))
   if key not in pairs and last!=current and inside(nodes[last]) and inside(pt):edges.append([last,current,dist(nodes[last],pt)]);pairs.add(key)
   last=current
connected={key for edge in edges for key in edge[:2]};nodes={key:pt for key,pt in nodes.items() if key in connected}
park['nodes']=nodes;park['edges']=edges
for z in park['zones']:
 target=supp['points'][supp['destinations'][z['id']]];z['node']=node(target);z['approach_position']=target;z['destination_name']=z['name']+' 앞 관람로';z['route_location_status']='MAP_TRACED_VISITOR_FRONT';z['location_note']='지도상 관람 구역 앞 보행 지점. 현장 측량값은 아님.'
# Reconnect named starting points to the rebuilt graph without old, distant zone snaps.
starts=[]
for s in park['starts']:
 if s['id'] in supp['destinations']:continue
 s['node']=node(s['position']);starts.append(s)
for z in park['zones']:starts.append({'id':z['id'],'name':z['destination_name'],'position':z['approach_position'],'node':z['node'],'source':'zoo-walkways.json','snap_m':0,'group':'zoo'})
park['starts']=starts;park['route_status']='OSM_AND_MAP_TRACED_VISITOR_PATHS';park['navigation_provenance']=supp['provenance'];park['notes']='All displayed OSM paths retained, including formerly disconnected zoo paths. Supplemental visitor centerlines are map-traced, not surveyed. Route targets are visitor fronts, not nearest exterior nodes.'
p.write_text(json.dumps(park,ensure_ascii=False,separators=(',',':')))
Path('public/path_nodes.json').write_text(json.dumps({'nodes':nodes,'edges':edges}))
Path('public/enclosures.json').write_text(json.dumps(park['zones'],ensure_ascii=False))
Path('public/paths.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[{'type':'Feature','properties':{k:v for k,v in path.items() if k!='points'},'geometry':{'type':'LineString','coordinates':[[pt[1],pt[0]] for pt in path['points']]}} for path in park['paths']]},ensure_ascii=False))
print('paths',len(park['paths']),'nodes',len(nodes),'edges',len(edges),'starts',len(starts))
