# IFME AI API

IF:ME 앱의 AI 문장 생성 서버입니다. FastAPI와 Gemini로 만들었고, 앱(Android)이 보낸 선택/회고 데이터를 받아 화면에 띄울 짧은 요약 문장을 돌려줍니다.

| API | 경로 | 용도 |
| --- | --- | --- |
| 비교 노드 AI 요약 | `POST /v1/ai/compare-summary` | 비교 화면 두 탭(예상 vs 현실, 현실 vs 평행세계)의 좋은 점/아쉬운 점 목록 |
| 월드 비교 카드 AI 요약 | `POST /v1/ai/world-summary` | 세계 결과 화면의 요약 문장 + 선택한 길/선택하지 않은 길 카드 |
| 월간 의사결정 리포트 | `POST /v1/ai/decision-report` | 한 달 동안 회고한 세계를 모아 만든 리포트 (수치 + AI 코멘트) |

## 빠른 시작: Android Studio와 같이 로컬에서 띄우기

FastAPI 서버와 Android 앱을 **같은 PC에서** 돌리는 기준입니다.

### 1. 서버 준비 (처음 한 번)

Python **3.11 이상**이 필요합니다.

```bash
# 프로젝트 루트에서
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

> PowerShell에서 `Activate.ps1` 실행이 막히면 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 를 한 번 실행하세요.

### 2. `.env` 만들기

```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

`.env` 를 열어 값을 채웁니다. **필수는 `APP_API_KEY`, `GEMINI_API_KEY` 두 개**이고 나머지는 기본값 그대로 써도 됩니다.

| 변수 | 필수 | 설명 |
| --- | --- | --- |
| `APP_API_KEY` | O | 앱과 서버가 같이 쓰는 키. 아무 긴 랜덤 문자열이면 됩니다. `python -c "import secrets; print(secrets.token_urlsafe(32))"` 로 만들 수 있어요. **Android의 `AI_API_KEY` 와 똑같은 값**이어야 합니다. |
| `GEMINI_API_KEY` | O | Google AI Studio에서 발급한 Gemini 키 ([발급 방법](#gemini-api-키-발급)). 서버에만 둡니다. |
| `GEMINI_MODEL` | | 사용할 Gemini 모델 이름. 모델 이름은 자주 바뀌니 AI Studio에서 확인한 값으로 쓰세요. |
| `GEMINI_THINKING_LEVEL` | | `minimal` / `low` / `medium` / `high`. 비우면 모델 기본값. 높일수록 느려집니다. |
| `LLM_TIMEOUT_SECONDS` | | AI 생성 제한 시간(초). 넘기면 504. 기본 25 |
| `RATE_LIMIT_RETRY_AFTER_SECONDS` | | Gemini 호출 한도 초과(429) 때 `Retry-After` 헤더 기본값(초). 기본 60 |

두 줄이 `.env` 에 아예 없으면 서버가 시작할 때 에러로 멈춥니다. 줄은 있는데 값이 비어 있으면 서버는 뜨지만, `APP_API_KEY` 가 비면 모든 요청이 401, `GEMINI_API_KEY` 가 비면 AI 호출이 실패(5xx)합니다.

### 3. 서버 실행

**반드시 프로젝트 루트에서** 실행하세요. (`.env` 를 현재 폴더에서 찾습니다)

```bash
# 에뮬레이터로 시연할 때 (권장)
fastapi dev app/main.py

# 실제 휴대폰으로 시연할 때: 같은 Wi-Fi의 다른 기기에서 접속할 수 있게 엽니다
fastapi dev app/main.py --host 0.0.0.0
```

- 기본 포트는 `8000` 입니다. 다른 포트를 쓰려면 `--port 8001` 처럼 붙이고, 앱의 `AI_BASE_URL` 포트도 맞춰 주세요.
- `fastapi dev` 는 `.py` 파일이 바뀌면 자동으로 재시작하지만, **`.env` 를 고친 뒤에는 직접 껐다 켜야** 반영됩니다.
- 브라우저에서 http://127.0.0.1:8000/docs 가 열리면 서버가 잘 떠 있는 겁니다.

### 4. Android 앱 `local.properties` 설정

Android 프로젝트 루트의 `local.properties` 에 아래 두 줄을 넣습니다. (자세한 설명은 Android 프로젝트의 `local.properties.example` 참고)

```properties
AI_BASE_URL=http://10.0.2.2:8000
AI_API_KEY=<서버 .env의 APP_API_KEY 와 똑같은 값>
```

| 앱 실행 환경 | `AI_BASE_URL` | 서버 실행 명령 |
| --- | --- | --- |
| 에뮬레이터 (권장) | `http://10.0.2.2:8000` | `fastapi dev app/main.py` |
| 실제 휴대폰 | `http://<PC 사설 IP>:8000` (예: `http://192.168.0.10:8000`) | `fastapi dev app/main.py --host 0.0.0.0` |

- `10.0.2.2` 는 에뮬레이터 안에서 "PC의 localhost" 를 뜻합니다. `localhost` / `127.0.0.1` 을 적으면 에뮬레이터 자기 자신을 가리켜 연결되지 않습니다.
- 실제 휴대폰은 PC와 **같은 Wi-Fi** 에 있어야 하고, PC 방화벽에서 8000 포트를 허용해야 합니다.
  - PC IP 확인: Windows `ipconfig` (IPv4 주소), macOS `ipconfig getifaddr en0`
  - Windows 방화벽 허용 (관리자 PowerShell):
    `New-NetFirewallRule -DisplayName "IFME FastAPI 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow`
- 값을 바꾼 뒤에는 Android Studio에서 **File > Sync Project with Gradle Files** 후 **다시 빌드**해야 반영됩니다. (값이 빌드 시 `BuildConfig` 에 들어갑니다)
- 로컬 시연은 **debug 빌드**로 하세요. release 빌드는 `http://` 주소에 연결할 수 없습니다.

### 5. 연결 확인

1. 서버를 켜고, 앱에서 AI 요약 화면을 엽니다.
2. 서버 터미널에 `request_id=... path=/v1/ai/... status=200` 로그가 찍히면 성공입니다.

잘 안 될 때:

| 증상 | 확인할 것 |
| --- | --- |
| 앱에 "서버 인증에 실패했어요" / 서버 로그 `status=401` | `AI_API_KEY` 와 `APP_API_KEY` 가 글자 하나까지 같은지. 바꿨다면 앱 재빌드, 서버 재시작 |
| 서버 로그에 아무것도 안 찍힘 | `AI_BASE_URL` 주소/포트, 에뮬레이터면 `10.0.2.2` 인지, 휴대폰이면 `--host 0.0.0.0`·같은 Wi-Fi·방화벽 |
| `status=502` | Gemini 키가 틀렸거나 모델 이름이 바뀜. 서버 로그에 `INVALID_ARGUMENT` / `NOT_FOUND` 가 보이면 `GEMINI_MODEL` 을 AI Studio의 현재 모델 이름으로 변경 |
| `status=504` | Gemini 응답이 `LLM_TIMEOUT_SECONDS` 안에 안 옴. 잠시 후 다시 시도하거나 `GEMINI_THINKING_LEVEL` 을 낮추기 |
| `status=429` | Gemini 무료 호출 한도 초과. `Retry-After` 초만큼 기다렸다가 다시 시도 |
| `status=422` | 앱이 보낸 요청 형식이 명세와 다름. 응답의 `error.message` 에 어느 필드가 틀렸는지 나옵니다 |

## Swagger에서 직접 호출해 보기

앱 없이 서버만 확인할 때 씁니다.

1. http://127.0.0.1:8000/docs 접속
2. 오른쪽 위 **Authorize** 를 누르고 `.env` 의 `APP_API_KEY` 값을 입력
3. 원하는 API → **Try it out** → 아래 샘플 내용을 붙여 넣고 **Execute**
   - `compare-summary`, `world-summary`: `samples/compare-summary.json` (두 API는 요청 형식이 같습니다)
   - `decision-report`: `samples/decision-report.json`

## API 설명

### 공통 규칙

- **인증**: 모든 요청에 `Authorization: Bearer <APP_API_KEY>` 헤더가 필요합니다. 없거나 틀리면 401.
- **요청 ID**: 앱이 `X-Request-Id` 헤더(영문/숫자/`-`, 64자 이하)를 보내면 그 값을, 없으면 서버가 UUID를 만들어 응답 본문의 `request_id` 와 응답 헤더, 서버 로그에 똑같이 씁니다.
- **응답 공통 필드**: `request_id`, `model` (`google/<모델명>`), `generated_at` (epoch ms)
- **글자 수**: 프롬프트로 글자 수를 지시하고, 그래도 넘치면 서버가 잘라서 돌려줍니다.
- **재생성**: AI 응답이 형식에 맞지 않으면 서버가 자동으로 다시 생성합니다. 그래도 실패하면 502.
- **로그**: 요청 본문은 로그에 남기지 않습니다. (request_id, 경로, 상태 코드, 소요 시간, 토큰 수만)
- **에러 형식**: 모든 에러는 같은 형태입니다.

```json
{ "request_id": "...", "error": { "code": "UNAUTHORIZED", "message": "invalid or missing API key" } }
```

| HTTP | `error.code` | 의미 |
| --- | --- | --- |
| 401 | `UNAUTHORIZED` | API 키 없음/틀림 |
| 422 | `INVALID_INPUT` | 요청 형식(스키마) 위반 |
| 429 | `RATE_LIMITED` | Gemini 호출 한도 초과. `Retry-After` 헤더 포함 |
| 502 | `AI_PROVIDER_ERROR` | Gemini 오류 또는 AI 응답 형식 위반 |
| 504 | `AI_TIMEOUT` | 제한 시간(기본 25초) 안에 생성 못 함 |
| 404 / 405 / 500 | `NOT_FOUND` / `METHOD_NOT_ALLOWED` / `INTERNAL_ERROR` | 없는 경로 / 잘못된 메서드 / 예상 못 한 서버 오류 |

### 1. `POST /v1/ai/compare-summary` — 비교 노드 AI 요약

한 갈림길에서 **고른 노드**와 **고르지 않은 노드**를 받아, 비교 화면 두 탭에 띄울 짧은 목록을 돌려줍니다.

- **요청**: `world`(세계 정보), `chosen`(고른 노드, **`retrospect` 필수**), `other`(고르지 않은 형제 노드, 없으면 `null`), `locale`(기본 `ko-KR`)
- **응답**
  - `expect_vs_real`: "예상 vs 현실" 탭. `expect`(선택 전 기대/걱정), `real`(회고의 얻은 것/어려웠던 점)
  - `parallel`: "현실 vs 평행세계" 탭. `real` + `parallel`(고르지 않은 노드의 기대/걱정). **`other` 가 `null` 이면 `null`**
  - 각 카드는 `good` / `bad` 목록이며, 항목은 최대 4개, 각 12자 이내 명사형 짧은 구입니다.

### 2. `POST /v1/ai/world-summary` — 월드 비교 카드 AI 요약

요청 형식은 compare-summary와 **완전히 같고**, 세계 결과 화면의 카드 문장을 돌려줍니다.

- **응답**
  - `expect_summary`: 기대했던 점 vs 실제 성과 비교 문장 (40~83자, `~했습니다` 로 끝남)
  - `worry_summary`: 걱정했던 점 vs 실제 문제 비교 문장 (40~83자)
  - `ai_summary`: 선택 전체 한 줄 요약 (55자 이내)
  - `parallel_card`: 선택한 길(`chosen_path`) vs 선택하지 않은 길(`other_path`). 각각 `bullets` 2개(`[짧은 상태 25자, 설명 54자]`) + `tags` 3개(`#` 없이). **`other` 가 `null` 이면 `null`**

### 3. `POST /v1/ai/decision-report` — 월간 의사결정 리포트

특정 연/월에 회고한 세계 목록을 받아 리포트를 만듭니다. **숫자는 서버가 직접 계산**하고(AI 숫자 환각 방지), AI는 문장과 걱정 적중 여부 판정만 합니다.

- **요청**: `year`, `month`, `worlds[]` (각 항목: `world`, `nodes[]`, `chosen_satisfaction`, `parallel_satisfaction`), `locale`. 전체 노드 중 **회고가 있는 노드가 최소 1개** 있어야 합니다.
- **응답**
  - `type`: 이번 달 선택 유형 `title`(25자), `description`(70자), `keywords` 3개 — AI
  - `satisfaction`: 회고한 노드의 예상/실제 만족도 평균 `expected_avg`, `actual_avg`, `gap`(= 예상 − 실제) — 서버 계산 / `comment`(차이가 가장 컸던 세계 언급, 50자) — AI
  - `top_values`: 회고한 노드의 지향 가치 TOP 4 (`name`, `count`) — 서버 계산
  - `worry_hit`: 걱정을 적은 노드 수 `total`, 그중 실제로 일어난 수 `happened` — AI 판정 후 서버 합산
  - `choose_again`: 회고한 세계 수 `total`, 다시 선택해도 같은 선택을 할 세계 수 `same` — 서버 계산
  - `one_liner`: 다음 선택을 위한 AI 한 마디 (90자 이내)

## 폴더 구조

```
IFME_FastAPI/
├── app/
│   ├── main.py              # 서버 시작점: 미들웨어, 에러 처리기, 라우터 등록
│   ├── dependencies.py      # API 키 검사, request_id, AI 클라이언트 주입
│   ├── core/
│   │   ├── config.py        # .env 설정 읽기
│   │   ├── errors.py        # 공통 에러 형식
│   │   ├── request_id.py    # X-Request-Id 처리 + 접근 로그
│   │   └── text.py          # 글자 수 자르기
│   ├── schemas/             # 요청/응답 모델 + AI 출력 검증용 모델 (API별 파일)
│   ├── prompts/             # API별 시스템 프롬프트, 사용자 데이터 구성
│   ├── llm/
│   │   ├── base.py          # AI 제공사 공통 인터페이스 (교체 지점)
│   │   └── gemini.py        # Gemini 호출 (JSON 강제, 검증, 에러 변환)
│   ├── services/            # API별 로직: 재생성, 제한 시간, 자르기, 응답 조립
│   └── routers/             # API별 엔드포인트 (compare, world_summary, decision_report)
├── samples/                 # Swagger에서 쓸 요청 예시
├── .env.example
└── requirements.txt
```

요청은 `routers` → `services` → `prompts` + `llm` → `services`(자르기/집계) → 응답 순서로 처리됩니다.

## Gemini API 키 발급

1. https://aistudio.google.com/apikey 에 Google 계정으로 로그인합니다.
2. 처음 쓰는 계정이면 약관에 동의할 때 Google Cloud 프로젝트와 API 키가 자동으로 만들어집니다.
3. 이미 Google Cloud를 써 본 계정이면 왼쪽 **Dashboard** → **Projects** → **Import projects** 로 프로젝트를 가져온 뒤, **API Keys** 페이지에서 **Create API key** 를 누릅니다.
4. 만들어진 키를 `.env` 의 `GEMINI_API_KEY` 에 넣습니다.

주의할 점:

- 키 옆에 **Unrestricted** 표시가 있으면 마우스를 올려 **Add restrictions** → **Restrict to Gemini API only** 를 선택하세요.
- Gemini 키는 **서버의 `.env` 에만** 둡니다. Android 앱(`local.properties`, APK)이나 GitHub에 넣지 마세요. 앱에는 `APP_API_KEY` 만 들어갑니다.

## 다른 AI 제공사로 바꾸기

1. `app/llm/` 에 새 클라이언트 클래스를 만들고 `generate_json()` 을 구현합니다. (`llm/base.py` 의 예외 3종으로 에러를 바꿔 던지기)
2. `app/dependencies.py` 의 `get_llm_client()` 에서 그 클래스를 반환하게 바꿉니다.

서비스, 라우터, 프롬프트는 고칠 필요가 없습니다.
