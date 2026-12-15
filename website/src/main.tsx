import React, {useEffect, useMemo, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {
 ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Check, ChevronDown, ChevronRight, ChevronUp, CircleHelp, Code2, Compass, Eye, EyeOff, Footprints, Languages, LockKeyhole,
 LocateFixed, MapPin, Navigation, Pause, Play, Video, WifiOff, X,
} from 'lucide-react';
import {catalog} from '../shared/catalog.mjs';
import {FEATURED_ANIMALS, HYRAX_ID, withVisitorObservation} from '../shared/visitor-observation.mjs';
import {arrivalProgress, gpsDecision, route, snap} from '../shared/navigation.mjs';
import {guideForAnimal} from '../shared/zone-guide.mjs';
import parkData from './data/park.json';
import 'leaflet/dist/leaflet.css';
import './style.css';
import './visitor.css';
import ZooMap from './ZooMap';
import Rehearsal from './Rehearsal';
import {routeSteps} from './route-steps.mjs';
import {probabilityBand, wording, zoneLabel, type Language} from './visitor-text';

type Point = [number, number];
type Animal = {
 animal_id: string; name_ko: string; name_en: string; zone: string | null; zone_name: string; image: string | null;
 core: boolean; visibility: string; official_status: string; data_source: string;
 camera_connected?: boolean; camera?: {kind?: string; reason?: string; status?: string; demo_holding?: boolean; replay_policy?: string};
 display_visibility?: string; display_visibility_source?: 'DEFAULT' | 'RECORDED' | 'OBSERVED' | 'SIMULATED';
 demo_arrival_probability?: number;
};
type Origin = {id: string; node: string; position: Point; name: string; mode: 'MANUAL' | 'GPS'};
type Walk = {ids: string[]; points: Point[]; distance: number; eta_minutes: number};
type Forecast = {
 probability: number | null; prediction_status: string; mode?: string; model_version?: string; animal_state_source?: string;
 forecast_weather?: string; message?: string; temperature_limited?: boolean;
 reason_factors?: {key: string; direction: 'LOWER' | 'HIGHER'}[];
 input_meta?: {forecast_source?: string; weather_source?: string; light_source?: string; crowd_value?: number};
};
type NavigationPlan = {walk: Walk; index: number; preview: boolean};
type View = 'map' | 'all' | 'detail' | 'navigation';
type ViewingStatus = 'visible' | 'hidden' | 'unknown' | 'closed';

const park = parkData as unknown as {
 starts: Omit<Origin, 'mode'>[]; zones: {id: string; name: string; position: Point; approach_position: Point; node: string; destination_name: string}[];
 nodes: Record<string, Point>; boundary: Point[]; edges: [string, string, number][];
};
const animalCatalog = catalog as Animal[];
const featuredIds = FEATURED_ANIMALS as string[];
const defaultOrigin: Origin = {...park.starts[0], mode: 'MANUAL'};
const supportedAnimals = ['african_porcupine', 'japanese_macaque'];
const forecastInterval = 60_000;
const activeForecastInterval = 30_000;
const scenarioId = new URLSearchParams(location.search).get('presentation') ?? '';
const presentation = ['feeding_soon', 'wait_then_watch', 'active_now'].includes(scenarioId) ? scenarioId : '';
const isLab = location.pathname === '/lab' || new URLSearchParams(location.search).get('lab') === '1';

function readSavedOrigin(): Origin | null {
 try {
  const saved = localStorage.getItem('spot:start');
  const place = park.starts.find(start => start.id === saved);
  if (place) return {...place, mode: 'MANUAL'};
  if (saved?.startsWith('map:')) {
   const node = saved.slice(4);
   if (Object.hasOwn(park.nodes, node)) return {id: saved, node, position: park.nodes[node], name: '', mode: 'MANUAL'};
  }
 } catch { /* Storage may be disabled. */ }
 return null;
}

function initialLanguage(): Language {
 if (new URLSearchParams(location.search).get('lang') === 'en') return 'en';
 try {return localStorage.getItem('spot:lang') === 'en' ? 'en' : 'ko';} catch {return 'ko';}
}

const featuredIcons = new Map([
 ['african_porcupine', 'porcupine'], ['japanese_macaque', 'macaque'], [HYRAX_ID, 'hyrax'],
]);
const catalogAnimalIds = new Set(animalCatalog.map(animal => animal.animal_id));

function iconFor(id: string) {
 const name = featuredIcons.get(id) ?? (catalogAnimalIds.has(id) ? id : 'animal');
 return '/images/icons/' + name + '.svg';
}

const animalName = (a: Animal, lang: Language) => lang === 'en' ? a.name_en : a.name_ko;
const animalZone = (a: Animal) => guideForAnimal(a.animal_id);
const areaName = (a: Animal, lang: Language) => zoneLabel(animalZone(a)?.id ?? '', animalZone(a)?.name ?? a.zone_name, lang);
function startName(start: Origin | Omit<Origin, 'mode'>, lang: Language) {
 const t = wording[lang];
 if ('mode' in start && start.mode === 'GPS') return t.gpsLocation;
 if (start.id === 'main') return t.mainStart;
 if (start.id === '5940082115') return t.westStart;
 if (start.id.startsWith('map:')) return t.mapLocation;
 return lang === 'en' ? `${zoneLabel(start.id, start.name, lang)} viewing path` : start.name;
}

function minutes(eta: number, lang: Language) {
 if (eta < 1) return lang === 'en' ? '<1 min' : '1분 미만';
 return lang === 'en' ? `${Math.ceil(eta)} min` : `${Math.ceil(eta)}분`;
}
async function request<T>(path: string, signal: AbortSignal, init?: RequestInit) {
 const read = async (url: string, options?: RequestInit) => {
  const response = await fetch(url, {...options, cache: 'no-store', signal: AbortSignal.any([signal, AbortSignal.timeout(12_000)])});
  if (!response.ok) throw Error('Request failed');
  return {status: response.status, body: await response.json()};
 };
 let result = await read(path, init);
 const deadline = Date.now() + 35_000;
 while (result.status === 202 && result.body.request_id && Date.now() < deadline) {
  await new Promise(resolve => setTimeout(resolve, 600));
  if (signal.aborted) throw signal.reason;
  result = await read('/api/porcupine/result?id=' + encodeURIComponent(result.body.request_id));
 }
 if (result.status === 202) throw Error('Response pending');
 return result.body as T;
}

function AnimalArt({animal, className = ''}: {animal: Animal; className?: string}) {
 return <span className={`animal-art ${animal.animal_id} ${className}`}><img alt="" src={iconFor(animal.animal_id)}/></span>;
}

function viewingStatus(animal: Animal): ViewingStatus {
 if (animal.official_status === 'CLOSED') return 'closed';
 const visibility = animal.display_visibility ?? animal.visibility;
 return visibility === 'VISIBLE' ? 'visible' : visibility === 'INVISIBLE' ? 'hidden' : 'unknown';
}

const viewingIcons = {visible: Eye, hidden: EyeOff, unknown: CircleHelp, closed: LockKeyhole};

function ViewingBadge({animal, lang}: {animal: Animal; lang: Language}) {
 const status = viewingStatus(animal);
 const Icon = viewingIcons[status];
 return <span className="spot-observation-status" data-status={status}>
  <Icon size={15} aria-hidden="true"/>{wording[lang][status]}
 </span>;
}

function AnimalRow({animal, lang, onClick}: {animal: Animal; lang: Language; onClick?: () => void}) {
 const content = <>
  <AnimalArt animal={animal}/>
  <span className="spot-card-name">
   <strong>{animalName(animal, lang)}</strong>
   <small>{areaName(animal, lang)}</small>
  </span>
  <ViewingBadge animal={animal} lang={lang}/>
 </>;
 return <li>{onClick
  ? <button type="button" className="spot-animal-row" onClick={onClick}>{content}</button>
  : <div className="spot-animal-row">{content}</div>}
 </li>;
}

function AnimalRows({featured, others, lang, onAnimal}: {
 featured: Animal[]; others: Animal[]; lang: Language; onAnimal: (id: string) => void;
}) {
 return <ul className="spot-animal-list">
  {featured.map(animal => <AnimalRow key={animal.animal_id} animal={animal} lang={lang} onClick={() => onAnimal(animal.animal_id)}/>)}
  {others.map(animal => <AnimalRow key={animal.animal_id} animal={animal} lang={lang}/>)}
 </ul>;
}

type SheetDrag = {id: number; y: number; startHeight: number; maxHeight: number; previous: number | null; moved: boolean};

function AnimalSheet({height, onHeight, collapsed, lang, children}: {
 height: number | null; onHeight: (height: number | null) => void; collapsed: boolean; lang: Language; children: React.ReactNode;
}) {
 const t = wording[lang];
 const panel = useRef<HTMLElement>(null);
 const drag = useRef<SheetDrag | null>(null);
 const lastHeight = useRef<number | null>(null);
 const suppressClick = useRef(false);
 const [dragging, setDragging] = useState(false);
 const headerHeight = 57;

 function startDrag(event: React.PointerEvent<HTMLButtonElement>) {
  if (event.button !== 0 || drag.current || !panel.current?.parentElement) return;
  const desktop = matchMedia('(min-width: 900px)').matches;
  drag.current = {id: event.pointerId, y: event.clientY, startHeight: panel.current.clientHeight,
   maxHeight: Math.max(headerHeight, panel.current.parentElement.clientHeight - (desktop ? 32 : 105)),
   previous: height, moved: false};
  suppressClick.current = false;
  event.currentTarget.setPointerCapture(event.pointerId);
 }

 function dragTo(event: React.PointerEvent<HTMLButtonElement>) {
  const gesture = drag.current;
  if (!gesture || event.pointerId !== gesture.id) return;
  const delta = gesture.y - event.clientY;
  if (!gesture.moved && Math.abs(delta) < 7) return;
  if (!gesture.moved) {gesture.moved = true; setDragging(true);}
  onHeight(Math.min(gesture.maxHeight, Math.max(headerHeight, gesture.startHeight + delta)));
 }

 function finishDrag(event: React.PointerEvent<HTMLButtonElement>, cancelled = false) {
  const gesture = drag.current;
  if (!gesture || event.pointerId !== gesture.id) return;
  drag.current = null;
  setDragging(false);
  if (!gesture.moved) return;
  suppressClick.current = true;
  if (cancelled) {onHeight(gesture.previous); return;}
  const nextHeight = Math.min(gesture.maxHeight, Math.max(headerHeight, gesture.startHeight + gesture.y - event.clientY));
  if (nextHeight < 115) {
   if (gesture.startHeight > 115) lastHeight.current = gesture.startHeight;
   onHeight(0);
  } else {
   lastHeight.current = nextHeight;
   onHeight(nextHeight);
  }
 }

 return <aside ref={panel} className="spot-panel spot-animal-sheet" data-collapsed={collapsed} data-dragging={dragging}
  aria-labelledby="spot-animal-sheet-title" style={height ? {'--spot-sheet-height': height + 'px'} as React.CSSProperties : undefined}>
  <header className="spot-sheet-header">
   <h1 id="spot-animal-sheet-title">{t.viewingStatus}</h1>
   <button type="button" className="spot-sheet-handle" aria-controls="spot-animal-sheet-content" aria-expanded={!collapsed}
    aria-label={collapsed ? t.expandList : t.collapseList} title={t.handled}
    onPointerDown={startDrag} onPointerMove={dragTo} onPointerUp={finishDrag}
    onPointerCancel={event => finishDrag(event, true)} onLostPointerCapture={event => finishDrag(event, true)}
    onClick={event => {
     if (suppressClick.current && event.detail !== 0) {suppressClick.current = false; return;}
     if (collapsed) onHeight(lastHeight.current ?? (innerWidth < 900 ? 320 : 540));
     else {lastHeight.current = height; onHeight(0);}
    }}>
    <span aria-hidden="true"/>{collapsed ? <ChevronUp size={22} aria-hidden="true"/> : <ChevronDown size={22} aria-hidden="true"/>}
   </button>
  </header>
  <div id="spot-animal-sheet-content" className="spot-sheet-content" hidden={collapsed}>{children}</div>
 </aside>;
}

function Observation({animal, lang}: {animal: Animal; lang: Language}) {
 const t = wording[lang];
 const label = animal.display_visibility_source === 'RECORDED' ? t.recordedObservation : t.observation;
 return <div className="spot-observation">
  <div><Video size={19}/><h3>{label}</h3><ViewingBadge animal={animal} lang={lang}/></div>
 </div>;
}

function ForecastDetail({animal, walk, forecast, origin, lang, onBack, onNavigate, onChangeOrigin, loading}: {
 animal: Animal; walk: Walk | null; forecast?: Forecast; origin: Origin; lang: Language;
 onBack: () => void; onNavigate: () => void; onChangeOrigin: () => void; loading: boolean;
}) {
 const t = wording[lang];
 const p = forecast?.probability;
 const band = typeof p === 'number' ? probabilityBand(p) : null;
 const simulated = forecast?.prediction_status === 'SIMULATED_VISIBILITY';
 const labels: Record<string, string> = {
  rhythm: t.timeImpact, weather: forecast?.forecast_weather === '비' &&
   forecast?.input_meta?.forecast_source === 'EXISTING_FORECAST' &&
   forecast.reason_factors?.find(factor => factor.key === 'weather')?.direction === 'LOWER' ? t.rain : t.weatherImpact,
  walk: t.walkImpact, weekend: t.weekend, temperature: t.cold,
 };
 if (animal.camera_connected && forecast?.animal_state_source && forecast.animal_state_source !== 'EXAMPLE_STATE') {
  labels.activity = t.activity;
 }
 const reasons = forecast?.reason_factors?.filter(factor => labels[factor.key]).slice(0, 2) ?? [];
 return <section className="spot-detail" aria-label={animalName(animal, lang)}>
  <div className="spot-panel-bar"><button className="spot-plain" onClick={onBack}><ArrowLeft size={17}/>{t.back}</button></div>
  <div className="spot-detail-heading"><AnimalArt animal={animal}/><div><h1>{animalName(animal, lang)}</h1>
   <p>{areaName(animal, lang)}{walk && ` · ${lang === 'ko' ? minutes(walk.eta_minutes, lang) + ' 뒤 도착' : 'Arrive in ' + minutes(walk.eta_minutes, lang)}`}</p>
  </div></div>
  <Observation animal={animal} lang={lang}/>
  {band && typeof p === 'number' ? <div className={`spot-detail-probability spot-band-${band}`}>
   <p>{t.percent}</p>
   <div><strong>{Math.round(p * 100)}<span>%</span></strong>{!simulated && <span className="spot-band-label">{t[band]}</span>}</div>
  </div> : <p className="spot-empty">{walk ? loading ? t.loading : t.unavailable : t.noRoute}</p>}
  {forecast?.temperature_limited && <p className="spot-cold">{forecast.message?.startsWith('도착') ? t.coldArrival : t.coldNow}</p>}
  {reasons.length > 0 && <div className="spot-reasons">{reasons.map(factor =>
   <span key={factor.key} data-direction={factor.direction}>
    {factor.direction === 'HIGHER' ? <ArrowUp size={14}/> : <ArrowDown size={14}/>}
    {labels[factor.key]}
   </span>)}</div>}
  <div className="spot-detail-route">
   <div className="spot-route-origin">
    <p><Footprints size={17}/> {startName(origin, lang)}{walk && ` · ${Math.round(walk.distance)} m · ${minutes(walk.eta_minutes, lang)}`}</p>
    <button className="spot-change" onClick={onChangeOrigin}>{t.change}</button>
   </div>
   {walk && <button className="spot-primary" disabled={animal.official_status === 'CLOSED'} onClick={onNavigate}><Navigation size={18}/>{t.navigate}</button>}
  </div>
 </section>;
}

function StartingPointPicker({lang, initial, selected, previous, onLanguage, onChoose, onSkip, onGps, onMap, onCancel}: {
 lang: Language; initial: boolean; selected: Origin; previous: Origin | null; onLanguage: () => void;
 onChoose: (origin: Origin) => void; onSkip: () => void; onGps: () => void; onMap: () => void; onCancel: () => void;
}) {
 const t = wording[lang];
 const heading = useRef<HTMLHeadingElement>(null);
 useEffect(() => {heading.current?.focus();}, []);
 return <div className={`spot-start-layer ${initial ? 'is-initial' : ''}`}>
  <section className="spot-start-picker" role="dialog" aria-modal="true" aria-labelledby="spot-start-heading"
   onKeyDown={event => {if (event.key === 'Escape' && !initial) onCancel();}}>
   <div className="spot-start-top"><span className="spot-wordmark"><Compass size={23}/>Spot</span>
    <button className="spot-language" onClick={onLanguage}><Languages size={16}/>{t.language}</button>
    {!initial && <button className="spot-icon" aria-label={t.cancel} onClick={onCancel}><X size={20}/></button>}
   </div>
   <div className="spot-start-illustration" aria-hidden="true">
    <svg viewBox="0 0 560 150" preserveAspectRatio="xMidYMid slice">
     <path d="M0 122 65 94l58 18 58-31 94 30 84-22 94-23 107 34v50H0Z" fill="#b4d5af"/>
     <path d="M0 150 79 117l87 18 65-15 67-32 81 9 77 24 104-27v56Z" fill="#8cb88a"/>
     <path d="M215 159c21-26 83-32 85-49 2-16-63-13-51-27 5-6 22-10 42-13" fill="none" stroke="#fff1d5" strokeWidth="15" strokeLinecap="round"/>
     <circle cx="284" cy="44" r="18" fill="#ffe29c"/>
     <path d="M91 106V62m-16 19 16-29 15 29zm350 12V47m-18 24 18-35 19 35z" fill="#5d8e64" stroke="#5d8e64" strokeWidth="5" strokeLinejoin="round"/>
    </svg>
    <img alt="" src="/images/icons/porcupine.svg"/><img alt="" src="/images/icons/macaque.svg"/>
   </div>
   <div className="spot-start-copy"><p>{t.park}</p><h1 id="spot-start-heading" ref={heading} tabIndex={-1}>{initial ? t.startTitle : t.editStartTitle}</h1></div>
   <button className="spot-primary spot-gps-start" onClick={onGps}><LocateFixed size={22}/>{t.gps}</button>
   {initial && previous && <button className="spot-previous-start" onClick={() => onChoose(previous)}>
    <MapPin size={18}/><span><small>{t.previousStart}</small><strong>{startName(previous, lang)}</strong></span><ChevronRight size={17}/>
   </button>}
   <h2>{t.chooseStart}</h2>
   <div className="spot-start-options">{park.starts.map(start =>
    <button key={start.id} onClick={() => onChoose({...start, mode: 'MANUAL'})}>
     <MapPin size={18}/><span>{startName(start, lang)}</span>
     {!initial && selected.node === start.node ? <Check size={17}/> : <ChevronRight size={17}/>}
    </button>)}</div>
   <div className="spot-start-actions"><button className="spot-plain" onClick={onMap}><MapPin size={17}/>{t.startMap}</button>
    {initial ? <button className="spot-plain" onClick={onSkip}>{t.skip}<ChevronRight size={16}/></button> :
     <button className="spot-plain" onClick={onCancel}>{t.cancel}</button>}
   </div>
  </section>
 </div>;
}

function WalkingPanel({plan, animal, lang, playing, arrived, gpsMode, onPreview, onEnd, onChangeOrigin}: {
 plan: NavigationPlan; animal: Animal; lang: Language; playing: boolean; arrived: boolean;
 gpsMode: boolean; onPreview: () => void; onEnd: () => void; onChangeOrigin: () => void;
}) {
 const t = wording[lang];
 const {steps, metersAt} = useMemo(() => routeSteps(plan.walk, park.zones), [plan.walk]);
 const index = Math.min(plan.index, metersAt.length - 1);
 const active = steps.findIndex(step => step.end > index);
 const current = steps[active];
 const next = steps[active + 1];
 const remaining = Math.max(0, plan.walk.distance - (metersAt[index] ?? 0));
 const stepDirection = (direction: string) => direction === 'left' ? t.left : direction === 'right' ? t.right : t.straight;
 const direction = next ? stepDirection(next.direction) : t.arrive;
 const ahead = current ? Math.max(0, Math.round(metersAt[current.end] - metersAt[index])) : 0;
 const landmark = (step: typeof current) => step?.landmark && zoneLabel(step.landmark.id, step.landmark.name, lang);
 return <>
  <div className="spot-turn-card">
   <span className="spot-direction-icon">{next?.direction === 'left' ? <ArrowLeft size={26}/> : next?.direction === 'right' ? <ArrowRight size={26}/> : current ? <ArrowUp size={26}/> : <MapPin size={25}/>}</span>
   <div><strong>{arrived ? plan.preview ? t.previewDone : t.arriveDone : current ? lang === 'ko' ? `${ahead}m 앞 ${direction}` : `${direction} in ${ahead} m` : t.arrive}</strong>
    <span>{landmark(current) || areaName(animal, lang)}</span></div>
  </div>
  <section className="spot-directions" aria-label={t.navTitle}>
   <h1>{lang === 'ko' ? `${animalName(animal, lang)}까지 ${minutes(remaining / 70, lang)}` : `${minutes(remaining / 70, lang)} to the ${animalName(animal, lang)}`}</h1>
   <div className="spot-route-origin">
    <p>{t.remaining} {Math.round(remaining)} m</p>
    <button className="spot-change" onClick={onChangeOrigin}>{t.change}</button>
   </div>
   <h2>{t.steps}</h2>
   <ol>{steps.map((step, i) => {
    const done = step.end <= index;
    const StepIcon = done ? Check : step.direction === 'left' ? ArrowLeft : step.direction === 'right' ? ArrowRight : ArrowUp;
    return <li key={step.id} className={done ? 'done' : i === active ? 'active' : ''} aria-current={!done && i === active ? 'step' : undefined}>
     <StepIcon size={18}/><span>{stepDirection(step.direction)} · {landmark(step)}</span><small>{Math.round(step.meters)} m</small>
    </li>;
   })}<li className={arrived ? 'done' : ''}><MapPin size={18}/><span>{areaName(animal, lang)} · {t.arrive}</span></li></ol>
   <div className="spot-nav-actions">{!gpsMode && !arrived && <button className="spot-plain" onClick={onPreview}>
    {playing ? <Pause size={17}/> : <Play size={17}/>} {playing ? t.pause : t.preview}
   </button>}<button className="spot-primary" onClick={onEnd}>{t.endNav}</button></div>
  </section>
 </>;
}

function App() {
 const [lang, setLang] = useState(initialLanguage);
 const t = wording[lang];
 const [previousStart] = useState(readSavedOrigin);
 const [origin, setOrigin] = useState<Origin | null>(() => presentation || isLab ? previousStart ?? defaultOrigin : null);
 const [originOpen, setOriginOpen] = useState(!origin);
 const [picking, setPicking] = useState(false);
 const [view, setView] = useState<View>(presentation ? 'detail' : 'map');
 const [selectedId, setSelectedId] = useState(presentation ? 'african_porcupine' : '');
 const [backView, setBackView] = useState<'all' | 'map'>('map');
 const [zoneFilter, setZoneFilter] = useState<string | null>(null);
 const [animals, setAnimals] = useState<Animal[]>(() => animalCatalog.map(animal => withVisitorObservation(animal, Date.now()) as Animal));
 const [offline, setOffline] = useState(false);
 const [lab, setLab] = useState(isLab);
 const [info, setInfo] = useState(false);
 const [toast, setToast] = useState('');
 const [apiConnected, setApiConnected] = useState(false);
 const [zoomed, setZoomed] = useState(false);
 const [listHeight, setListHeight] = useState<number | null>(null);
 const [gps, setGps] = useState<{point: Point; accuracy: number} | null>(null);
 const [plan, setPlan] = useState<NavigationPlan | null>(null);
 const [playing, setPlaying] = useState(false);
 const [arrived, setArrived] = useState(false);
 const [focus, setFocus] = useState(0);
 const watch = useRef<number | null>(null);
 const pendingWatch = useRef<number | null>(null);
 const arrival = useRef({since: null as number | null, count: 0, arrived: false});
 const planRef = useRef(plan);
 const viewRef = useRef(view);
 planRef.current = plan;
 viewRef.current = view;

 const currentStart = origin ?? defaultOrigin;
 const selected = animals.find(a => a.animal_id === selectedId);
 const selectedWalk = useMemo(() => {
  const zone = park.zones.find(area => area.id === guideForAnimal(selectedId)?.id);
  return zone ? route(park, currentStart.node, zone.node) as Walk | null : null;
 }, [currentStart.node, selectedId]);
 const forecastId = origin && !offline && view === 'detail' && supportedAnimals.includes(selectedId) ? selectedId : '';
 const forecastEta = selectedWalk?.eta_minutes.toFixed(2);
 const requestedKey = forecastId && forecastEta ? forecastId + '|' + forecastEta : '';
 const activeObservation = selected?.camera_connected === true;
 // A fresh heartbeat alone should not cause the forecast to redraw.
 const observationKey = activeObservation ? [selected.camera?.kind, selected.visibility, selected.camera?.demo_holding].join(':') : '';
 const [forecastState, setForecastState] = useState<{key: string; value: Forecast}>();
 const modelForecast = requestedKey && forecastState?.key === requestedKey ? forecastState.value : undefined;
 const forecast = selectedId === HYRAX_ID && typeof selected?.demo_arrival_probability === 'number' && selectedWalk
  ? {probability: selected.demo_arrival_probability, prediction_status: 'SIMULATED_VISIBILITY'} : modelForecast;
 const loading = !!requestedKey && !modelForecast;

 useEffect(() => {document.documentElement.lang = lang;}, [lang]);
 useEffect(() => {if (!toast) return; const id = setTimeout(() => setToast(''), 6300); return () => clearTimeout(id);}, [toast]);
 useEffect(() => {
  if (offline) return;
  const control = new AbortController();
  let timer: ReturnType<typeof setTimeout>;
  const poll = async () => {
   let delay = 2000;
   try {
    const data = await request<{animals: Animal[]}>('/api/animals' + (presentation ? '?presentation=' + presentation : ''), control.signal);
    const replay = data.animals.find(animal => animal.animal_id === 'african_porcupine');
    if (replay?.camera_connected && replay.camera?.replay_policy === 'TRACKER_REPLAY' && !replay.camera.demo_holding) delay = 750;
    if (!control.signal.aborted) {setAnimals(data.animals); setApiConnected(true);}
   } catch {
    if (!control.signal.aborted) {
     setApiConnected(false);
     setAnimals(previous => previous.map(animal => featuredIds.includes(animal.animal_id)
      ? withVisitorObservation({...animal, visibility: 'UNKNOWN', camera_connected: false}, Date.now()) as Animal
      : animal.data_source === 'FIXED_DEMO' ? animal : {...animal, visibility: 'UNKNOWN', camera_connected: false}));
    }
   } finally {
    if (!control.signal.aborted) timer = setTimeout(poll, delay);
   }
  };
  void poll();
  return () => {control.abort(); clearTimeout(timer);};
 }, [offline]);
 useEffect(() => {
  if (!requestedKey || !forecastEta) return;
  const control = new AbortController();
  let timer: ReturnType<typeof setTimeout>;
  const refresh = async () => {
   let value: Forecast;
   try {
    const query = new URLSearchParams({animal_id: forecastId, eta_minutes: forecastEta});
    if (presentation && forecastId === 'african_porcupine') query.set('presentation', presentation);
    value = await request<Forecast>('/api/predict?' + query, control.signal);
   } catch {
    value = {probability: null, prediction_status: 'DATA_UNAVAILABLE'};
   }
   if (control.signal.aborted) return;
   setForecastState({key: requestedKey, value});
   timer = setTimeout(refresh, observationKey ? activeForecastInterval : forecastInterval);
  };
  void refresh();
  return () => {control.abort(); clearTimeout(timer);};
 }, [requestedKey, forecastId, forecastEta, observationKey]);
 useEffect(() => {
  if (selected?.official_status !== 'CLOSED' || view !== 'navigation') return;
  setPlaying(false);
  setPlan(null);
  setArrived(false);
  setView('detail');
 }, [selected?.official_status, view]);
 useEffect(() => () => {
  if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
  if (pendingWatch.current !== null) navigator.geolocation.clearWatch(pendingWatch.current);
 }, []);
 useEffect(() => {
  if (!plan || !playing || arrived || originOpen || picking) return;
  const timer = setTimeout(() => {
   const last = plan.walk.ids.length - 1;
   const index = Math.min(last, plan.index + Math.max(1, Math.ceil(last / 15)));
   setPlan({...plan, index, preview: true});
   if (index === last) {setArrived(true); setPlaying(false);}
  }, 700);
  return () => clearTimeout(timer);
 }, [plan, playing, arrived, originOpen, picking]);

 function switchLanguage() {
  const next = lang === 'ko' ? 'en' : 'ko';
  setLang(next);
  try {localStorage.setItem('spot:lang', next);} catch { /* Continue without storage. */ }
 }
 function cancelPendingGps() {
  if (pendingWatch.current === null) return;
  navigator.geolocation.clearWatch(pendingWatch.current);
  pendingWatch.current = null;
 }
 function resetNavigation(walk: Walk, mode: Origin['mode']) {
  setPlan({walk, index: 0, preview: false});
  setPlaying(false);
  setArrived(mode === 'MANUAL' && walk.ids.length === 1);
  arrival.current = {since: null, count: 0, arrived: false};
  setFocus(value => value + 1);
 }
 function applyOrigin(next: Origin) {
  if (viewRef.current === 'navigation') {
   const destination = planRef.current?.walk.ids.at(-1);
   const walk = destination ? route(park, next.node, destination) as Walk | null : null;
   if (!walk) {setToast(t.noRoute); return false;}
   resetNavigation(walk, next.mode);
   setToast(t.routeUpdated);
  } else setToast('');
  setOrigin(next);
  setOriginOpen(false);
  setPicking(false);
  return true;
 }
 function chooseStart(next: Origin, remember = true) {
  cancelPendingGps();
  if (!applyOrigin(next)) return;
  if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
  watch.current = null;
  setGps(null);
  if (remember) {
   try {localStorage.setItem('spot:start', next.id);} catch { /* Continue without storage. */ }
  }
 }
 function tryGps() {
  if (!navigator.geolocation) {setToast(t.gpsFail); return;}
  cancelPendingGps();
  setToast(t.gpsWait);
  const id = navigator.geolocation.watchPosition(position => {
   const pending = pendingWatch.current === id;
   if (!pending && watch.current !== id) return;
   const point: Point = [position.coords.latitude, position.coords.longitude];
   const accuracy = position.coords.accuracy;
   const closest = snap(point, park.nodes);
   if (gpsDecision(point, accuracy, park.boundary) !== 'INSIDE' || !closest.node || closest.distance > 35) {
    if (pending) setToast(t.gpsOutside);
    else {
     arrival.current = {since: null, count: 0, arrived: false};
     setGps(null);
    }
    return;
   }
   const next: Origin = {id: 'gps', mode: 'GPS', node: closest.node, position: closest.position as Point, name: ''};
   if (pending) {
    if (!applyOrigin(next)) {cancelPendingGps(); return;}
    if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
    watch.current = id;
    pendingWatch.current = null;
    setGps({point, accuracy});
    return;
   }
   setGps({point, accuracy});
   setOrigin(next);
   const active = planRef.current;
   if (viewRef.current !== 'navigation' || !active) return;
   const target = active.walk.points.at(-1);
   if (!target) return;
   const index = active.walk.ids.indexOf(closest.node);
   if (index >= active.index) setPlan(previous => previous && {...previous, index});
   else if (index < 0) {
    const rerouted = route(park, closest.node, active.walk.ids.at(-1)!) as Walk | null;
    if (rerouted) setPlan({walk: rerouted, index: 0, preview: false});
   }
   arrival.current = arrivalProgress(arrival.current, point, target, accuracy, Date.now());
   if (arrival.current.arrived) setArrived(true);
  }, () => {
   if (pendingWatch.current === id) cancelPendingGps();
   else if (watch.current === id) setGps(null);
   else return;
   setToast(t.gpsFail);
  }, {enableHighAccuracy: true, maximumAge: 0, timeout: 12_000});
  pendingWatch.current = id;
 }
 function cancelOriginChange() {
  cancelPendingGps();
  setToast('');
  setOriginOpen(false);
 }
 function startPicking() {
  cancelPendingGps();
  setToast('');
  setPicking(true);
  setOriginOpen(false);
 }
 function cancelPicking() {
  cancelPendingGps();
  setToast('');
  setPicking(false);
  setOriginOpen(true);
 }
 function pickOnMap(point: Point) {
  const closest = snap(point, park.nodes);
  if (gpsDecision(point, 0, park.boundary) !== 'INSIDE' || !closest.node || closest.distance > 60) {
   setToast(t.pickInvalid);
   return;
  }
  chooseStart({id: 'map:' + closest.node, name: '', mode: 'MANUAL', node: closest.node, position: closest.position as Point});
 }
 function openAnimal(id: string) {
  setBackView(view === 'all' ? 'all' : 'map');
  setSelectedId(id);
  setView('detail');
 }
 function openAnimals(zone: string | null) {
  setZoneFilter(zone);
  setView('all');
 }
 function beginWalk() {
  if (!selectedWalk || selected?.official_status === 'CLOSED') return;
  resetNavigation(selectedWalk, currentStart.mode);
  setView('navigation');
 }
 function endWalk() {
  setPlan(null);
  setPlaying(false);
  setArrived(false);
  setView('detail');
 }
 async function updateDemo(animal: Animal, visibility: string, closed = false) {
  const signal = AbortSignal.timeout(10_000);
  try {
   await request('/api/demo/visibility', signal, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({animal_id: animal.animal_id, visibility, closed}),
   });
   setToast(animal.name_ko + ' 테스트 상태를 저장했어요.');
  } catch {
   setToast('테스트 상태를 저장하지 못했어요.');
  }
 }
 const navigation = view === 'navigation' && !!plan && !!selected;
 const remainingWalk = useMemo(() => navigation && plan ? {...plan.walk, points: plan.walk.points.slice(plan.index)} : null, [navigation, plan]);
 const mapOrigin = !picking && navigation && plan && plan.preview ? {...currentStart, position: plan.walk.points[plan.index]} : currentStart;
 const trail = useMemo(() => navigation && plan ? plan.walk.points.slice(0, plan.index + 1) : [], [navigation, plan]);
 const featuredAnimals = featuredIds.flatMap(id => {
  const animal = animals.find(a => a.animal_id === id);
  return animal ? [animal] : [];
 });
 const displayedAnimals = zoneFilter ? animals.filter(animal => animalZone(animal)?.id === zoneFilter) : animals;
 const displayedFeatured = featuredAnimals.filter(animal => !zoneFilter || animalZone(animal)?.id === zoneFilter);
 const moreAnimals = displayedAnimals.filter(animal => !featuredIds.includes(animal.animal_id));
 const collapsedList = listHeight === 0 || (listHeight === null && zoomed);
 const chosenZone = park.zones.find(zone => zone.id === zoneFilter);
 const modalOpen = originOpen && !picking;
 const inset = view === 'map' && !collapsedList && innerWidth < 900 ? Math.min(listHeight ?? 295, 295) : innerWidth < 900 && navigation ? 240 : 30;

 return <div className={`spot-app ${navigation ? 'spot-navigation' : ''}`}>
  <div className="spot-site" inert={modalOpen || info}>
   <header className="spot-header">
    <button className="spot-wordmark" onClick={() => {setPlaying(false); setZoneFilter(null); setView('map');}}><Compass size={24}/>Spot</button>
    <button className="spot-origin" aria-label={t.editStartTitle + " · " + startName(currentStart, lang)} onClick={() => {if (picking) cancelPicking(); else setOriginOpen(true);}}>
     <MapPin size={18}/><span><small>{t.start}</small><strong>{startName(currentStart, lang)}</strong></span>
     <span className="spot-change">{t.change}</span>
    </button>
    <button className="spot-language" aria-label={t.language} onClick={switchLanguage}><Languages size={17}/><span>{t.language}</span></button>
    <button className="spot-icon" aria-label={t.about} onClick={() => setInfo(true)}><span className="spot-info-icon">i</span></button>
   </header>
   <main className={`spot-layout spot-view-${view}${picking ? " spot-picking" : ""}`}>
    <div className="spot-map-column">
     <ZooMap selected={selected} onZone={id => {if (!picking && !navigation) openAnimals(id);}} activeZone={zoneFilter}
      origin={mapOrigin} walk={picking ? null : remainingWalk} trail={picking ? [] : trail} gps={gps} picking={picking}
      onPick={pickOnMap} onGps={tryGps} onZoomChange={setZoomed}
      focus={focus} bottomInset={inset} navigating={navigation && !picking} lang={lang}/>
     {picking && <button className="spot-pick-cancel spot-plain" onClick={cancelPicking}>{t.cancel}</button>}
    </div>
    {!picking && view === 'map' && <AnimalSheet height={listHeight} onHeight={setListHeight} collapsed={collapsedList} lang={lang}>
     <AnimalRows featured={featuredAnimals} others={animals.filter(animal => !featuredIds.includes(animal.animal_id))}
      lang={lang} onAnimal={openAnimal}/>
    </AnimalSheet>}
    {!picking && view !== 'map' && <aside className="spot-panel">
     {view === 'all' && <section className="spot-all" aria-label={t.viewingStatus}>
      <div className="spot-panel-bar"><button className="spot-plain" onClick={() => {setView('map'); setZoneFilter(null);}}><ArrowLeft size={17}/>{t.all}</button></div>
      <h1>{chosenZone ? zoneLabel(chosenZone.id, chosenZone.name, lang) : t.viewingStatus}</h1>
      <AnimalRows featured={displayedFeatured} others={moreAnimals} lang={lang} onAnimal={openAnimal}/>
     </section>}
     {view === 'detail' && selected && origin && <ForecastDetail animal={selected} walk={selectedWalk} forecast={forecast}
      origin={origin} lang={lang} loading={loading} onBack={() => setView(backView)} onNavigate={beginWalk} onChangeOrigin={() => setOriginOpen(true)}/>}
     {navigation && plan && selected && <WalkingPanel plan={plan} animal={selected} lang={lang} playing={playing} arrived={arrived}
      gpsMode={currentStart.mode === 'GPS'} onPreview={() => setPlaying(!playing)} onEnd={endWalk} onChangeOrigin={() => setOriginOpen(true)}/>}
    </aside>}
    {lab && <section className="lab-panel" aria-label="개발자 테스트 패널">
     <div className="lab-title"><Code2 size={23}/><h2>상태 연동 테스트</h2><button className="spot-icon" aria-label={t.close} onClick={() => setLab(false)}><X size={20}/></button></div>
     <div className="lab-health"><span>상태 API<b>{apiConnected && !offline ? '연결됨' : '연결 안 됨'}</b></span></div>
     {animals.filter(a => a.core).map(a => <div className="lab-animal" key={a.animal_id}><div><b>{a.name_ko}</b><span>{a.visibility}</span></div>
      <code>{a.animal_id}</code>
      {supportedAnimals.includes(a.animal_id) ? <>
       <small className="lab-camera">{a.camera?.kind ?? '영상 미연결'} · {a.camera?.status ?? a.camera?.reason ?? '—'}</small>
       {a.animal_id === selectedId && modelForecast && <details><summary>예측에 쓴 입력</summary>
        <p>관찰 상태: {modelForecast.animal_state_source ?? '—'}</p>
        <p>날씨: {modelForecast.input_meta?.weather_source === 'DEMO_FALLBACK' || modelForecast.input_meta?.forecast_source === 'DEMO_FALLBACK'
         ? '예비값 포함' : modelForecast.input_meta?.forecast_source ?? '—'}</p>
       </details>}
       <a href="/connect">카메라 연결 관리</a>
      </> : <div className="lab-buttons">
       {[['VISIBLE', '보임'], ['INVISIBLE', '안 보임'], ['UNKNOWN', '확인 불가']].map(([state, label]) =>
        <button key={state} onClick={() => void updateDemo(a, state)} className={a.visibility === state ? 'active' : ''}>{label}</button>)}
       <button onClick={() => void updateDemo(a, 'UNKNOWN', a.official_status !== 'CLOSED')}>{a.official_status === 'CLOSED' ? '관람 재개 테스트' : '관람 중단 테스트'}</button>
      </div>}
     </div>)}
     <label className="offline-toggle"><input type="checkbox" checked={offline} onChange={event => setOffline(event.target.checked)}/><WifiOff size={17}/>이 화면의 API 연결 끊김 시험</label>
     <a href="/AI_INTEGRATION.md">AI 연결 매뉴얼 열기</a>
    </section>}
   </main>
  </div>
  {modalOpen && <StartingPointPicker lang={lang} initial={!origin} selected={currentStart} onLanguage={switchLanguage} onChoose={chooseStart}
   previous={previousStart} onSkip={() => chooseStart(defaultOrigin, false)} onGps={tryGps} onMap={startPicking} onCancel={cancelOriginChange}/>}
  {info && <div className="spot-start-layer"><section className="spot-info-panel" role="dialog" aria-modal="true" aria-label={t.about}>
   <div className="spot-panel-bar"><h1>{t.about}</h1><button className="spot-icon" aria-label={t.close} onClick={() => setInfo(false)}><X size={21}/></button></div>
   <p>{t.aboutText}</p><p>{t.sourceNote}</p><p>{t.viewingSourceNote}</p><div className="spot-info-links">
    <a href="https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/mammals.jsp" target="_blank" rel="noreferrer">{lang === 'ko' ? '서울시설공단 동물현황' : 'Official animal directory'}</a>
    <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap · ODbL</a>
    <a href="/photo-credits.html">{lang === 'ko' ? '동물 사진 출처' : 'Animal photo credits'}</a>
    <a href="/SOURCES.md">{lang === 'ko' ? '프로젝트 자료 출처' : 'Project sources'}</a>
   </div>
  </section></div>}
  {toast && <div className="spot-toast" role="status">{toast}<button className="spot-icon" aria-label={t.close} onClick={() => setToast('')}><X size={18}/></button></div>}
 </div>;
}
const root = createRoot(document.getElementById('root')!);
if (location.pathname === '/rehearsal') {
 const destination = park.zones.find(area => area.id === guideForAnimal('african_porcupine')?.id);
 const walk = destination && route(park, defaultOrigin.node, destination.node);
 root.render(<Rehearsal eta={walk?.eta_minutes ?? 9}/>);
} else root.render(<App/>);
