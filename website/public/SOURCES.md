# 자료 출처와 이용 범위

확인일: 2026-11-20. 이 파일은 현재 전시/통행 상태를 보증하지 않습니다.

## 공식 동물 등록 목록

서울시설공단 서울어린이대공원 동물현황:

- https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/mammals.jsp
- https://www.sisul.or.kr/open_content/childrenpark/bbs/bbsMsgList.do?bcd=animal&cate1=01&pgno=2
- https://www.sisul.or.kr/open_content/childrenpark/bbs/bbsMsgList.do?bcd=animal&cate1=01&pgno=3
- https://www.sisul.or.kr/open_content/childrenpark/bbs/bbsMsgList.do?bcd=animal&cate1=02
- https://www.sisul.or.kr/open_content/childrenpark/bbs/bbsMsgList.do?bcd=animal&cate1=03

이 목록은 포유류 29, 조류 1, 파충류 7의 **등록 게시글**입니다. 상세 정보의 게시 연도가 오래된 항목도 있어 실제 전시를 입증하지 않습니다. 미확인 종을 OPEN으로 표시하지 않았습니다. 사자·호랑이는 이 37종 목록에 없어 포함하지 않았습니다.

## 구역과 관람 안내

- 공식 공원 지도: https://www.sisul.or.kr/open_content/childrenpark/introduce/map03.jsp
- 관람 안내: https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/guide.jsp
- 원숭이마을(일본원숭이 명시): https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/zone_monkey.jsp
- 꼬마동물마을: https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/zone_midget.jsp
- 열대동물관: https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/zone_tropical.jsp

아프리카포큐파인은 공식 겨울철 관람 기준 표에 꼬마동물마을로 안내됩니다. 바위너구리는 공식 동물현황에 등록되지만, 위 구역 소개만으로 현재 위치를 확인할 수 없습니다. 팀의 기존 열대동물관 위치를 데모 구역으로 사용하고 미확인을 명시했습니다.

2026년 재조성 계획 자료:

https://ms.smc.seoul.kr/attach/record/SEOUL/appendix/a11/A0071466.pdf?time=20260603125514

일본원숭이·바위너구리 등의 이동 계획이 있어 현재 위치는 현장 확인이 필요합니다. 계획을 이동 완료로 해석하지 않았습니다.

## 지도 데이터와 라이선스

- © OpenStreetMap contributors, ODbL 1.0: https://www.openstreetmap.org/copyright
- 공원 경계 원본: https://www.openstreetmap.org/way/202365904
- 꼬마동물마을 구역: https://www.openstreetmap.org/way/1020822310
- 원숭이마을 구역: https://www.openstreetmap.org/way/629007077
- 열대동물관 건물: https://www.openstreetmap.org/way/629022501
- 바다동물관 구역: https://www.openstreetmap.org/way/629324591
- 수집 API: https://www.openstreetmap.org/api/0.6/map?bbox=127.074,37.539,127.091,37.553

공원 내부의 원래 OSM 보행로 66개를 모두 유지합니다. 이전 버전의 가장 큰 연결 성분만 남기는 방식은 동물원 내부 길을 누락시키므로 폐기했습니다. OSM에 중심선이 없는 관람 공간은 제공된 지도 화면과 OSM 건물·동물사·녹지 경계 사이의 보행 공간을 따라 중심선 15개를 수동 보완했습니다. `src/data/zoo-walkways.json`에 원본 좌표와 MAP_TRACED_UNSURVEYED 출처를 기록하고, `scripts/build-navigation.py`가 표시용 경로와 길찾기 그래프를 함께 생성합니다. 모든 간선은 6m 이하로 세분화하고 공원 밖 간선은 제외합니다. 새 중심선은 건물·동물사·수면·녹지 폴리곤 내부를 통과하지 않는지 1m 간격으로 검사합니다. 현장 측량이나 통행 허가 확인을 대신하지 않습니다. `src/data/park.json`과 `public/paths.geojson`, `path_nodes.json`, `enclosures.json`의 OSM 파생 데이터에도 ODbL 조건이 적용됩니다. 공식 측량 경계, 현장 통행 검증 또는 접근성 인증 자료는 아닙니다. 계단/서비스 길이 포함되어 무장애 경로로 표시하지 않습니다.

## 그래픽과 참고 사이트

방문객 화면의 동물 이미지는 37종 모두 실제 종 대표 사진으로 교체했습니다. 제공된 참고 사이트에 표시된 원저작자·원본 링크·Creative Commons 또는 Public Domain 조건을 유지한 사진 파일을 사용합니다. 사진마다 적용되는 라이선스는 shared/photo-credits.json 및 사이트 /photo-credits.html에 표시합니다. 현장 카메라의 현재 프레임은 아닙니다. 참고 사이트 자체는 수정하지 않았습니다.

기존 참고 사이트 https://spot-wander-zoo-map.reedydock1.chatgpt.site/ 는 브라우저에서 지도·구역 마커·목록·출발지·시연실 구성을 확인하는 용도로만 열었습니다. 해당 사이트는 관찰 서비스 오프라인 상태였으며, 화면의 보유 동물 수는 공식 최신 등록 목록과 같다고 단정하지 않았습니다.

UI: React, Leaflet, lucide-react. 원래 라이선스는 각 패키지에 유지됩니다. 지도 출처 표시는 화면에 포함되어 있습니다.

## 구역 탐색 UI의 추가 분류

`shared/zone-guide.mjs`는 37종을 빠짐없이 7개 구역 목록에서 찾을 수 있게 하는 안내용 분류입니다. 기존 catalog의 미확인 현재 위치를 검증된 값으로 바꾸지 않습니다. 열대동물관에 묶은 파충류 등은 탐색용 묶음으로 실제 전시 입구를 뜻하지 않습니다.

추가 OSM 지형: 맹수마을 건물 way/629126221~629126224, 물새장 way/629022478, 사슴마을 way/629126184. 초식동물마을은 사슴마을 지형을 참고한 안내용 지점이며 지도 아이콘에 위치 확인 중을 표시합니다.

추가 공식 참고: https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/zone_grazer.jsp (과나코·붉은캥거루·알파카), https://www.sisul.or.kr/open_content/publicity/youtubeDetail.do?yt_id=A5_B9VLxwn0 (맹수마을 스라소니·검은등자칼·붉은여우). 이 안내를 최신 이동 완료 정보로 해석하지 않습니다.

## 기상청 지역 온습도

기상청 날씨누리의 능동(행정동 코드 1121578000) 현재 날씨 공개 응답을 서버에서 읽습니다.
https://www.weather.go.kr/w/wnuri-fct2021/main/current-weather.do?code=1121578000&unit=m%2Fs&aws=N

기온·습도·관측 기준 시각을 파싱하고 조회 시각을 별도 기록합니다. 서버 캐시는 5분이며 웹 화면은 1분 간격으로 재조회합니다. 지역 관측값이며 동물사 내부 센서값이 아닙니다. 실패 시 숫자를 생성하지 않고 연결 상태를 표시합니다. 행정동 코드 참고: https://golmok.seoul.go.kr/images/adstrd_code.pdf

## 지도 회전

leaflet-rotate 0.5.4 (GPL-3.0), https://github.com/Raruto/leaflet-rotate . 라이선스는 public/licenses/leaflet-rotate-LICENSE.txt에 포함합니다. 라이브러리의 원본 소스는 고정된 package-lock.json 버전과 위 프로젝트에서 확인할 수 있습니다.

## 관 앞 목적지와 보완 보행로

원래 구역 중심점과 가장 가까운 외부 연결 노드를 목적지로 사용하는 오류를 수정했습니다. 7개 관의 `approach_position`과 `destination_name`은 지도상 관람 구역 앞 관람로이며, 실제 출입문 측량 좌표로 표현하지 않습니다. 마커의 구역 대표 위치와 길찾기 도착 지점은 용도를 구분합니다. 동일한 7개 지점을 출발지 목록에 제공합니다.

2026-11-20 추가 확인한 OSM 원본 API:
https://api.openstreetmap.org/api/0.6/map?bbox=127.0795,37.5465,127.0845,37.5505
원본 응답은 `src/data/sources/zoo-osm-2026-11-20.osm`에 보관했습니다. 공식 구역 이름은 서울시설공단 안내에서 대조했지만, 공식 상세 안내도 이미지의 직접 내려받기는 503 오류로 완료하지 못했습니다. 보완 중심선은 공식 실측 자료로 표기하지 않습니다.
