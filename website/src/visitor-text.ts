export type Language = 'ko' | 'en';
export const zoneNames: Record<string, string> = {
 midget: 'Small Animal Village', monkey: 'Monkey Village', tropical: 'Tropical Animal House',
 sea: 'Marine Animal House', fierce: 'Predator Village', waterfowl: 'Waterfowl Aviary', herbivore: 'Herbivore Village',
};
export function zoneLabel(id: string, name: string, lang: Language) {
 return lang === 'en' ? zoneNames[id] ?? 'Zoo area' : name;
}
export function probabilityBand(p: number): 'high' | 'medium' | 'low' {
 return p >= .6 ? 'high' : p >= .3 ? 'medium' : 'low';
}
export const wording = {
 ko: {
  park: '서울어린이대공원', startTitle: '어디서 출발하나요?', editStartTitle: '출발 위치 변경', routeUpdated: '새 위치에서 길안내를 계속해요.',
  gps: '지금 내 위치에서 출발', chooseStart: '출발지 직접 선택', skip: '그냥 둘러볼게요', cancel: '취소', change: '위치 변경',
  start: '출발지', startMap: '지도에서 선택', gpsLocation: '현재 GPS 위치', mapLocation: '지도에서 고른 출발지',
  previousStart: '지난 출발지', approximate: '대략적인 위치',
  mainStart: '정문 방면 보행로', westStart: '서문 방면 보행로', routeFrom: '출발 경로',
  all: '전체 동물', viewingStatus: '동물 관람 상태', closed: '관람 중단',
  loading: '도착 확률을 계산하고 있어요.', unavailable: '현재 도착 확률을 확인할 수 없어요.',
  back: '뒤로', map: '지도', high: '볼 가능성 높아요', medium: '볼 수도 있어요', low: '볼 가능성 낮아요', percent: '도착할 때 보일 확률',
  observation: '현재 관람 상태', recordedObservation: '영상 속 관찰',
  visible: '보임', hidden: '안 보임', unknown: '확인 정보 없음',
  sourceNote: '포큐파인과 일본원숭이의 도착 확률은 합성 데이터로 학습한 모델로 계산해요.',
  viewingSourceNote: '일부 관람 상태와 바위너구리의 도착 확률에는 체험용 데이터가 사용돼요.',
  rain: '도착할 때 비 예보', weatherImpact: '날씨 영향',
  timeImpact: '시간대 영향', activity: '관찰 상태 영향', walkImpact: '도보 시간 영향', weekend: '평일·주말 영향', cold: '0℃ 미만 관람 기준',
  coldNow: '기온이 0℃ 미만이라 지금은 방사하지 않아요.', coldArrival: '도착할 때 0℃ 미만이면 방사하지 않을 수 있어요.',
  noRoute: '이 출발지에서 이어지는 보행 경로를 찾지 못했어요.', navigate: '길안내 시작', endNav: '안내 끝내기', navTitle: '보행 안내',
  left: '왼쪽', right: '오른쪽', straight: '직진', arrive: '도착', remaining: '남은 거리', steps: '단계별 안내',
  preview: '경로 미리보기', pause: '미리보기 멈추기', previewDone: '경로 미리보기 완료', arriveDone: '관람로 앞에 도착했어요',
  gpsWait: '현재 위치를 확인하고 있어요.', gpsFail: '위치를 확인할 수 없어요. 출발지를 직접 골라 주세요.',
  gpsOutside: '공원 안의 정확한 GPS 위치가 필요해요. 출발지를 직접 고를 수 있어요.',
  pickInvalid: '공원 안, 보행로에 가까운 위치를 선택해 주세요.', about: '지도 및 데이터 안내',
  aboutText: '지도는 OpenStreetMap 보행로를 사용해요. 동물관 핀과 경로는 관람 구역 앞쪽을 안내해요.',
  language: 'English', close: '닫기', offline: '연결을 다시 확인해 주세요.',
  mapLabel: '서울어린이대공원 지도', zoomIn: '지도 확대', zoomOut: '지도 축소', overview: '동물원 전체 보기', parkView: '어린이대공원 전체 보기', mapGps: '현재 GPS 위치 사용', layers: '구역 색상 표시 전환',
  rotateLeft: '지도를 왼쪽으로 회전', rotateRight: '지도를 오른쪽으로 회전', north: '북쪽으로 맞추기', pickHint: '공원 안 보행로를 눌러 출발지를 정하세요.',
  expandList: '동물 목록 펼치기', collapseList: '동물 목록 접기', handled: '동물 목록 높이 조절',
 },
 en: {
  park: 'Seoul Children’s Grand Park', startTitle: 'Where are you starting?', editStartTitle: 'Change starting point', routeUpdated: 'Directions updated from your new starting point.',
  gps: 'Start from my location', chooseStart: 'Pick a starting point', skip: 'Just browse', cancel: 'Cancel', change: 'Change location',
  start: 'Starting point', startMap: 'Choose on the map', gpsLocation: 'Current GPS location', mapLocation: 'Point selected on the map',
  previousStart: 'Last starting point', approximate: 'Approximate location',
  mainStart: 'Path near the Main Gate', westStart: 'Path near the West Gate', routeFrom: 'Your route',
  all: 'All animals', viewingStatus: 'Animal viewing status', closed: 'Viewing closed',
  loading: 'Calculating arrival forecasts…', unavailable: 'Arrival forecasts are unavailable right now.',
  back: 'Back', map: 'Map', high: 'Likely to see', medium: 'You might see it', low: 'Unlikely to see', percent: 'Chance of seeing it on arrival',
  observation: 'Current viewing status', recordedObservation: 'Observation in footage',
  visible: 'Visible', hidden: 'Not visible', unknown: 'No confirmed observation',
  sourceNote: 'Porcupine and macaque arrival forecasts use models trained on synthetic data.',
  viewingSourceNote: 'Some viewing statuses and the rock hyrax arrival chance use demonstration data.',
  rain: 'Rain forecast at arrival', weatherImpact: 'Weather effect',
  timeImpact: 'Time of day effect', activity: 'Observation effect', walkImpact: 'Walking time effect', weekend: 'Weekday or weekend effect', cold: 'Below-freezing viewing rule',
  coldNow: 'The temperature is below 0°C. The animal may be kept indoors.', coldArrival: 'The animal may be kept indoors if it is below 0°C when you arrive.',
  noRoute: 'A walking route from this starting point is unavailable.', navigate: 'Start directions', endNav: 'End directions', navTitle: 'Walking directions',
  left: 'Turn left', right: 'Turn right', straight: 'Go straight', arrive: 'Arrive', remaining: 'Distance remaining', steps: 'Route steps',
  preview: 'Preview walk', pause: 'Pause preview', previewDone: 'Route preview complete', arriveDone: 'You reached the viewing path',
  gpsWait: 'Checking your location…', gpsFail: 'Location is unavailable. Pick a starting point on the map or from the list.',
  gpsOutside: 'An accurate GPS fix inside the park is needed. You can also pick a starting point.',
  pickInvalid: 'Choose a point near a walking path inside the park.', about: 'Map and data information',
  aboutText: 'The map uses OpenStreetMap walking paths. Pins and routes point to the visitor paths near each viewing area.',
  language: '한국어', close: 'Close', offline: 'Check your connection and try again.',
  mapLabel: 'Map of Seoul Children’s Grand Park', zoomIn: 'Zoom in', zoomOut: 'Zoom out', overview: 'Show zoo', parkView: 'Show entire park', mapGps: 'Use GPS', layers: 'Toggle area colours',
  rotateLeft: 'Rotate map left', rotateRight: 'Rotate map right', north: 'Reset map to north', pickHint: 'Tap a walking path inside the park to start.',
  expandList: 'Expand animal list', collapseList: 'Collapse animal list', handled: 'Resize the animal list',
 },
};
