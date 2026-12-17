# PEAKBAR H2O — FILL IT. ENJOY IT.

픽바 H2O 랜딩페이지예요. 첫 화면에서 **고르기 → 채우기 → 결합하기 → 즐기기** 네 단계가 3D로 저절로 재생돼서, 처음 보는 사람도 사용법을 한 번에 이해할 수 있게 만들었어요.

- 사이트: https://pueon01-max.github.io/peak/
- 3D 제품은 **Matter Lab**(4컷 → 3D 오브제)으로 픽바 공식 사진에서 만들었어요.

## 화면 구성

| 영역 | 내용 |
|---|---|
| 히어로 | 사용법 4단계 자동 재생 · 오른쪽 위에서 ICE / CLEAR, 3D 버전 A / B 전환 |
| VER. A 분리형 | 디바이스와 워터탱크를 따로 만든 3D예요. 탱크가 실제로 떨어지고, 물이 MAX 선까지 차오르고, 딸깍 결합돼요 |
| VER. B 키트형 | 키트를 한 덩어리로 만든 3D예요. 제품은 돌면서 보여주고, 채우는 양·MAX·분리형 안내는 2D 라벨로 보여줘요 |
| 라인업 | 공식몰의 보라 파일철·클립·별 스티커를 가져온 ICE / CLEAR 카드 |
| 특징 · 스펙 · 세척 · FAQ | 픽바 상세페이지 내용을 정리 |

## 디자인 시스템

- **폰트**: Inter 하나로 통일하고, 위계는 굵기(300–900)와 크기로만 잡았어요. Inter에는 한글 글자가 없어서, 한글은 Inter를 바탕으로 만든 Pretendard로 이어지게 했어요.
- **색**: 상세페이지의 하늘·물(블루), 바디 컬러(라임 `#c6ec5f`, 크림 `#ece6d8`), H2O 오렌지 `#ff8a1c`, 공식몰 보라 `#7b3cff`, MAX 레드 `#ff3b30`
- **결**: 유리 패널, 28px 라운드, 영문 eyebrow 라벨, 그레인

## 폴더

| 경로 | 내용 |
|---|---|
| `index.html` | 사이트 전체 (HTML · CSS · JS 한 파일, three.js는 jsDelivr CDN) |
| `models/` | Matter Lab에서 내보낸 GLB 5종 (텍스처 JPEG로 압축) |
| `img/` | 공식몰 제품 누끼, 라이프스타일 사진, 로고 |
| `matterlab/inputs/<모델>/` | Matter Lab에 넣은 5컷 (front · side · top · bottom · back, 투명 PNG) |
| `matterlab/cut/` | 5컷의 재료: 제품 사진 누끼, 360° 렌더에서 뽑은 디스플레이·로고·뒷면, 흡입구를 연 탱크 합성본 |
| `matterlab/tools/` | 5컷 만들기(`build_inputs.py`), Matter Lab 자동 내보내기(`ml_export.py`), GLB 텍스처 압축(`glb_pack.py`) |
| `matterlab/settings.json` | 재질 값과 측정한 비율 |

## 3D 비율은 이렇게 맞췄어요

- 공식몰 스펙 GIF가 기기를 360° 돌려 보여주는 렌더라서, 프레임마다 폭을 재서 실제 비율을 썼어요.
  - 로고 면 폭/높이 **0.352**, 디스플레이 면 폭/높이 **0.287**, 단면 모서리 반경 **0.083**
- 정면은 제품 사진, 옆면(디스플레이)·뒷면은 360° 렌더의 정면 프레임을 똑바로 세운 뒤 바디 색만 제품 사진 색으로 바꿨어요.
- 워터탱크 흡입구는 **열린 상태**로 모델링했어요. 공식 키트 사진의 열린 흡입구를 탱크 사진에 합성했어요.
- 모든 컷은 투명 PNG라서 Matter Lab이 윤곽을 그대로 써요. 유리 탱크 아래쪽이 바닥 반사로 잘리지 않게 '그림자 제거 · 바닥 반사 제거'를 꺼두었어요.

## 3D를 다시 만들 때

1. `python3 matterlab/tools/build_inputs.py` → `matterlab/inputs/` 5컷이 다시 만들어져요.
2. Matter Lab을 로컬 서버(8766 포트)로 띄운 뒤 `python3 matterlab/tools/ml_export.py` → `matterlab/out/`에 GLB가 나와요. 손으로 할 때는 4컷 → 3D 오브제 탭에 5장을 넣고, 각 사진의 윤곽 편집에서 '그림자 제거'와 '바닥 반사 제거'를 끈 다음 생성하면 돼요.
3. `python3 matterlab/tools/glb_pack.py matterlab/out/tank.glb models/tank.glb`처럼 텍스처를 줄여서 `models/`에 넣어요.

## 내 컴퓨터에서 열기

3D 모델을 불러와서 `index.html`을 더블클릭하면 안 열려요. 로컬 서버로 열어주세요.

- **VS Code**: Live Server 설치 → `index.html` 오른쪽 클릭 → *Open with Live Server*
- **터미널**: 이 폴더에서 `npx serve`

## 확인용 주소

- `?v=b` 키트형으로 열기 · `?p=clear` 클리어로 열기 · `?t=7` 7초 지점에서 멈춘 화면

## 알아둘 점

- 19세 미만 이용 불가 고지는 공식몰 문구를 그대로 넣었어요. 실제 운영 전 법령 기준 문구를 한 번 더 확인해주세요.
- 관측하지 못한 면(디바이스의 탱크 결합면 등)은 Matter Lab이 추정해서 채웠어요.
