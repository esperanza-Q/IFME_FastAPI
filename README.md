# IFME AI API

IF:ME 앱의 AI 문장 생성 서버입니다. FastAPI와 Gemini로 만들었고, 지금은 **API 1. 비교 노드 AI 요약** (`POST /v1/ai/compare-summary`)만 구현되어 있습니다.

## 폴더 구조

```
ifme-ai-api/
├── app/
│   ├── main.py                  # 서버 시작점: 미들웨어, 에러 처리기, 라우터 등록
│   ├── dependencies.py          # 공통 의존성: API 키 검사, request_id, AI 클라이언트 주입
│   ├── core/
│   │   ├── config.py            # .env 설정 읽기
│   │   ├── errors.py            # 공통 에러 형식 { request_id, error: { code, message } }
│   │   ├── request_id.py        # X-Request-Id 처리 + 접근 로그 (본문은 남기지 않음)
│   │   └── text.py              # 글자 수 자르기
│   ├── schemas/
│   │   ├── common.py            # WorldInput, NodeInput, RetrospectInput, 에러 응답 모델
│   │   └── compare.py           # API 1 요청/응답 모델 + AI 출력용 모델
│   ├── prompts/
│   │   └── compare.py           # API 1 시스템 프롬프트, 사용자 데이터 구성
│   ├── llm/
│   │   ├── base.py              # AI 제공사 공통 인터페이스 (교체 지점)
│   │   └── gemini.py            # Gemini 호출 (JSON 강제, 검증, 에러 변환)
│   ├── services/
│   │   └── compare_service.py   # API 1 로직: 재생성 1회, 25초 제한, 자르기, 응답 조립
│   └── routers/
│       └── compare.py           # POST /v1/ai/compare-summary
├── tests/
│   ├── conftest.py              # 가짜 AI 클라이언트
│   └── test_compare.py          # API 1 테스트 15개
├── samples/
│   └── compare-summary.json     # 명세의 요청 예시
├── .env.example
├── .gitignore
└── requirements.txt
```

요청이 처리되는 순서는 `routers` → `services` → `prompts` + `llm` → `services`(자르기) → 응답입니다.

## 처음 실행하기

Python 3.11 이상이 필요합니다.

**1. 가상환경 만들고 패키지 설치**

```bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Mac / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

**2. `.env` 만들기**

```bash
# Windows
copy .env.example .env
# Mac / Linux
cp .env.example .env
```

`.env`를 열어서 두 값을 채웁니다.

- `APP_API_KEY`: 앱과 서버가 같이 쓰는 키. 아무 긴 랜덤 문자열이면 됩니다. (`python -c "import secrets; print(secrets.token_urlsafe(32))"`로 만들 수 있어요)
- `GEMINI_API_KEY`: 아래 "Gemini API 키 발급"에서 받은 키

**3. 서버 실행**

```bash
fastapi dev app/main.py
```

**4. Swagger에서 호출해 보기**

1. http://127.0.0.1:8000/docs 접속
2. 오른쪽 위 **Authorize** 버튼을 누르고 `.env`의 `APP_API_KEY` 값을 입력
3. `POST /v1/ai/compare-summary` → **Try it out** → `samples/compare-summary.json` 내용을 붙여 넣고 **Execute**

## Gemini API 키 발급

1. https://aistudio.google.com/apikey 에 Google 계정으로 로그인합니다.
2. 처음 쓰는 계정이면 약관에 동의할 때 Google Cloud 프로젝트와 API 키가 자동으로 만들어집니다.
3. 이미 Google Cloud를 써 본 계정이면 기본 프로젝트가 만들어지지 않습니다. 왼쪽 **Dashboard** → **Projects** → **Import projects**에서 프로젝트를 가져온 뒤, **API Keys** 페이지에서 **Create API key**를 누릅니다.
4. 만들어진 키를 복사해서 `.env`의 `GEMINI_API_KEY`에 넣습니다.

주의할 점:

- 키 옆에 **Unrestricted** 표시가 있으면 그 표시에 마우스를 올려 **Add restrictions** → **Restrict to Gemini API only**를 선택하세요. 제한 없는 일반 키는 Gemini API가 거부합니다.
- 키는 **서버의 `.env`에만** 둡니다. Android 앱 코드, APK, GitHub에 넣지 마세요. (`.env`는 `.gitignore`에 들어 있습니다)
- 모델 이름은 자주 바뀝니다. 호출이 502로 실패하고 서버 로그에 `INVALID_ARGUMENT`나 `NOT_FOUND`가 보이면 AI Studio에서 현재 모델 이름을 확인해 `.env`의 `GEMINI_MODEL`을 바꾸세요.

## 테스트

실제 Gemini 키 없이 가짜 AI로 돌아갑니다.

```bash
pytest -v
```

확인하는 내용: 정상 응답, `other`가 null이면 `parallel`도 null, 글자 수 자르기, 형식 위반 시 1회 재생성, 502, 504, 429(Retry-After), 401, 422, 프롬프트 데이터 구분, request_id 처리.

## 명세 규칙과 구현 위치

| 명세 규칙                                                         | 구현 위치                                             |
| ----------------------------------------------------------------- | ----------------------------------------------------- |
| `Authorization: Bearer <APP_API_KEY>`, 틀리면 401                 | `dependencies.py` `verify_app_api_key`                |
| `X-Request-Id`를 응답과 로그에 그대로 사용                        | `core/request_id.py`                                  |
| 모든 에러를 같은 본문으로, FastAPI 기본 422도 변환                | `core/errors.py`                                      |
| 고른 노드에 회고 필수                                             | `schemas/compare.py` `CompareRequest`                 |
| `other`가 null이면 `parallel`도 null                              | `services/compare_service.py` (AI에 다른 스키마 전달) |
| LLM에 JSON 출력 강제, Pydantic 검증                               | `llm/gemini.py`                                       |
| 검증 실패 시 1회 재생성, 그래도 실패하면 502                      | `services/compare_service.py` `_generate_with_retry`  |
| 25초 안에 못 끝내면 504                                           | `services/compare_service.py` (`LLM_TIMEOUT_SECONDS`) |
| 글자 수는 프롬프트에 적고 초과분은 서버가 자름                    | `schemas/compare.py` description + `core/text.py`     |
| 사용자 입력은 데이터로 구분, 그 안의 지시는 따르지 않음           | `prompts/compare.py`                                  |
| 요청 본문은 로그에 남기지 않음 (request_id, 소요 시간, 토큰 수만) | `core/request_id.py`, `services/compare_service.py`   |

명세에 없지만 형식을 맞추려고 넣은 에러 코드: `NOT_FOUND`(404), `METHOD_NOT_ALLOWED`(405), `INTERNAL_ERROR`(500).

## 앱 연동 메모

- 에뮬레이터에서는 `http://10.0.2.2:8000/`으로 PC의 서버에 접속됩니다. `fastapi dev` 기본 설정 그대로 됩니다.
- 실제 휴대폰에서 테스트할 때는 `fastapi dev app/main.py --host 0.0.0.0`으로 실행하고, PC의 내부 IP(예: `http://192.168.0.10:8000/`)로 접속합니다. 휴대폰과 PC가 같은 와이파이에 있어야 합니다.

## 다른 AI 제공사로 바꾸기

1. `app/llm/`에 새 클라이언트 클래스를 만들고 `generate_json()`을 구현합니다. (`llm/base.py`의 예외 3종으로 에러를 바꿔 던지기)
2. `app/dependencies.py`의 `get_llm_client()`에서 그 클래스를 반환하게 바꿉니다.

서비스, 라우터, 프롬프트는 고칠 필요가 없습니다.

## 다음 API 추가 순서 (API 2, 3, 4)

1. `schemas/common.py`에 `Branch`, `WorldStats` 같은 공통 모델 추가
2. `schemas/<이름>.py`: 요청/응답 모델 + AI 출력용 모델
3. `prompts/<이름>.py`: 시스템 프롬프트, 사용자 데이터 구성
4. `services/<이름>_service.py`: API 1의 `compare_service.py`와 같은 흐름
5. `routers/<이름>.py` 만들고 `main.py`에서 `include_router`
