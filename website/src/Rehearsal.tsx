import {useEffect, useRef, useState} from 'react';
import {ArrowLeft, Compass, Play, Video} from 'lucide-react';
import {probabilityBand} from './visitor-text';
import './rehearsal.css';

type Frame = {at: number; visible: boolean; probability: number};
type RehearsalData = {start: number; end: number; video_bytes: number; frames: Frame[]};

export default function Rehearsal({eta}: {eta: number}) {
 const video = useRef<HTMLVideoElement>(null);
 const [source, setSource] = useState('');
 const [data, setData] = useState<RehearsalData | null>(null);
 const [frame, setFrame] = useState<Frame | null>(null);
 const [loaded, setLoaded] = useState(false);
 const [loading, setLoading] = useState(true);
 const [attempt, setAttempt] = useState(0);
 const [error, setError] = useState('');

 useEffect(() => {
  document.documentElement.lang = 'ko';
  document.title = 'Spot · 포큐파인 시연';
  const controller = new AbortController();
  setLoading(true);
  setError('');
  fetch('/api/porcupine/rehearsal?eta_minutes=' + eta.toFixed(2), {signal: controller.signal})
   .then(response => {
    if (!response.ok) throw new Error('Forecast unavailable');
    return response.json() as Promise<RehearsalData>;
   })
   .then(setData)
   .catch(() => {if (!controller.signal.aborted) setError('시연 데이터를 불러오지 못했어요.');})
   .finally(() => {if (!controller.signal.aborted) setLoading(false);});
  return () => controller.abort();
 }, [eta, attempt]);
 useEffect(() => () => {if (source) URL.revokeObjectURL(source);}, [source]);

 function openRecording(file: File | undefined) {
  setSource('');
  setLoaded(false);
  setFrame(null);
  setError('');
  if (!file || !data) return;
  if (file.size !== data.video_bytes || !file.name.toLowerCase().endsWith('.mp4')) {
   setError('기존 시연에 사용한 원본 porcupine.mp4를 선택해 주세요.');
   return;
  }
  setSource(URL.createObjectURL(file));
 }

 function showFrame() {
  const player = video.current;
  if (!player || !data) return;
  if (player.currentTime >= data.end && !player.paused) player.pause();
  const time = player.currentTime;
  if (time < data.start || time > data.end + 0.4) {setFrame(null); return;}
  let current = data.frames[0];
  for (const item of data.frames) {
   if (item.at > time) break;
   current = item;
  }
  setFrame(current ?? null);
 }

 function start() {
  const player = video.current;
  if (!player || !data || !loaded) return;
  player.currentTime = data.start;
  setFrame(data.frames[0]);
  void player.play().catch(() => setError('영상을 재생하지 못했어요. 원본 파일을 확인해 주세요.'));
 }

 return <main className="spot-rehearsal">
  <header><a href="/" className="spot-wordmark"><Compass size={22}/>Spot</a><a href="/"><ArrowLeft size={16}/> 지도</a></header>
  <div className="spot-rehearsal-body">
   <h1>포큐파인 영상 시연</h1>
   <div className="spot-rehearsal-controls">
    <label>시연 영상 선택 <input type="file" accept=".mp4,video/mp4" disabled={!data} onChange={event => {
     openRecording(event.currentTarget.files?.[0]);
     event.currentTarget.value = '';
    }}/></label>
    <button className="spot-primary" onClick={start} disabled={!loaded}><Play size={18}/>시연 시작</button>
    {loading && <p role="status">시연 데이터를 불러오는 중이에요.</p>}
    {error && <p role="alert">{error} {!data && !loading && <button className="spot-plain" onClick={() => setAttempt(value => value + 1)}>다시 시도</button>}</p>}
   </div>
   <div className="spot-rehearsal-grid">
    {source ? <video ref={video} src={source} controls playsInline preload="metadata" aria-label="포큐파인 시연 영상"
     onLoadedMetadata={event => {
      if (data && event.currentTarget.duration >= data.end) setLoaded(true);
      else setError('시연 구간이 포함된 원본 영상을 선택해 주세요.');
     }} onTimeUpdate={showFrame} onSeeked={showFrame}
     onError={() => setError('브라우저에서 영상을 열 수 없어요.')}/> :
     <div className="spot-rehearsal-placeholder"><Video size={28}/><p>원본 porcupine.mp4를 선택하면 영상이 여기에 열려요.</p></div>}
    <section className="spot-rehearsal-result" aria-label="관찰과 예측">
     <h2>아프리카포큐파인</h2>
     <div className="spot-rehearsal-observation">
      <span>영상 속 관찰</span><strong>{frame ? frame.visible ? '보임' : '안 보임' : '—'}</strong>
     </div>
     <div className={'spot-rehearsal-forecast spot-band-' + (frame ? probabilityBand(frame.probability) : 'low')}>
      <span>도착할 때 보일 확률</span><strong>{frame ? Math.round(frame.probability * 100) + '%' : '—'}</strong>
      <small>정문 방면에서 도보 약 {Math.ceil(eta)}분</small>
     </div>
     <p>녹화 영상의 분석 결과를 재생 시각에 맞춰 표시해요.</p>
    </section>
   </div>
  </div>
 </main>;
}
