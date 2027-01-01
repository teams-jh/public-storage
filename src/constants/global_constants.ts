/**
 * ============================================================================
 * [GLOBAL CONSTANTS] 전역 상수 및 설정 관리 파일 (public-storage)
 * ============================================================================
 * 이 파일은 앱 내의 모든 광고 설정, 비즈니스/기능 로직 상수, 시스템 설정을 중앙 집중식으로 관리합니다.
 * 향후 추가되는 모든 상수는 본 파일에 정의하고 명확한 주석을 작성해야 합니다.
 */

// ============================================================================
// 1. 광고(Ad) 관련 상수 및 설정
// ============================================================================

/** 앱 전체에서 사용하는 식별 이름. 변경하면 광고 및 앱 설정에서 참조하는 이름이 함께 바뀌어요. */
export const CURRENT_APP_NAME = "lotto-viewer-mobile";

/** 원격 광고 데이터 JSON URL */
export const NEW_ADS_INFO_URL =
  "https://raw.githubusercontent.com/teams-jh/public-storage/refs/heads/main/json/ad_info.json";

/** 공용 에셋 및 스토리지 베이스 URL */
export const PUBLIC_STORAGE_BASE_URL =
  "https://raw.githubusercontent.com/teams-jh/public-storage/refs/heads/main";

/** 기본 더미 로고 이미지 경로 */
export const DEFAULT_DUMMY_LOGO = "/personal-ad/dummy.png";

/** 신규 광고 원격 동기화 기능 On/Off 여부 (true일 때 하루 1회 최초 접속 시 광고 갱신) */
export const NEW_AD_FEATURE_ON = true;

/** 자동 광고 롤링 시 토스 배너 광고가 선택될 확률 (0.0 ~ 1.0, 0.2 = 20%) */
export const TOSS_AD_AUTO_RANDOM_CHANCE = 0.2;

/** 스와이프 광고 전환 시 토스 배너 광고가 선택될 확률 (0.0 ~ 1.0, 0.1 = 10%) */
export const TOSS_AD_SWIPE_RANDOM_CHANCE = 0.1;

/** 토스 배너 광고 1회 노출 유지 시간 (단위: 초) */
export const TOSS_AD_DURATION_SEC = 15;

/** 자체/하우스 배너 광고 1회 노출 유지 시간 (단위: 초) */
export const PERSONAL_AD_DURATION_SEC = 10;

/** 자체 광고 노출 시 시각적 임팩트 효과 발동 확률 (0.0 ~ 1.0, 0.8 = 80%) */
export const PERSONAL_AD_EFFECT_CHANCE = 0.8;

/** 전면(Interstitial) 광고 진입 전 안내 카운트다운 시간 (단위: 초) */
export const INTERSTITIAL_AD_COUNTDOWN_SEC = 3;

/** 보상형(Reward) 광고 진입 전 카운트다운 시간 (단위: 초) */
export const REWARD_AD_COUNTDOWN_SEC = 2;

/** 광고 시청 완료 후 재노출 방지 쿨다운 시간 (단위: 밀리초, 1분 = 60,000ms) */
export const AD_COOLDOWN_MS = 60 * 1000;

// ============================================================================
// 2. 공용 스토리지 및 에셋 관리 상수
// ============================================================================

/** 단일 파일 최대 업로드 허용 용량 (단위: MB) */
export const MAX_UPLOAD_FILE_SIZE_MB = 50;

/** 원격 에셋 캐시 만료 주기 (단위: 시간) */
export const CACHE_EXPIRY_HOURS = 24;

/** 이미지 미리보기 최대 가로 해상도 (단위: px) */
export const PREVIEW_IMAGE_MAX_WIDTH = 1200;

/** 1페이지당 파일 목록 표시 개수 */
export const DEFAULT_PAGE_SIZE = 20;

// ============================================================================
// 3. UI 및 인터랙션 관련 상수
// ============================================================================

/** 기본 토스트 팝업 노출 시간 (단위: 밀리초) */
export const TOAST_DURATION_MS = 2500;

/** 모달 애니메이션 트랜지션 시간 (단위: 밀리초) */
export const MODAL_TRANSITION_MS = 200;


// ============================================================================
// 4. 로컬 스토리지(LocalStorage) 키 관리
// ============================================================================

export const STORAGE_KEYS = {
  /** 마지막 광고 시청 타임스탬프 저장 키 */
  LAST_AD_SHOWN_TIMESTAMP: "last_ad_shown_timestamp",
  /** 마지막 원격 광고 fetch 날짜 키 */
  AD_LAST_FETCH_DATE: "ait_ad_last_fetch_date",
  /** 저장된 광고 로고 키 */
  AD_SAVED_LOGO: "ait_ad_saved_logo",
  /** 저장된 신규 광고 데이터 키 */
  AD_SAVED_NEW_ADS: "ait_ad_saved_new_ads",
  /** 앱 설정 저장 키 */
  USER_SETTINGS: "public-storage_user_settings",
} as const;

// ============================================================================
// 5. 로또 당첨 번호 자동 갱신 설정
// ============================================================================

/** 동행복권 로또 6/45 회차 조회 API 주소. 변경하면 자동 갱신 데이터의 출처가 바뀌어요. */
export const LOTTO_RESULT_API_URL =
  "https://www.dhlottery.co.kr/lt645/selectPstLt645InfoNew.do";

/** 전체 로또 데이터 파일의 저장소 루트 기준 경로. 변경하면 갱신 대상 파일이 바뀌어요. */
export const LOTTO_NUMBER_JSON_PATH = "json/lottoNumber.json";

/** 간소화 로또 데이터 파일의 저장소 루트 기준 경로. 변경하면 앱이 읽는 갱신 대상이 바뀌어요. */
export const COMPACT_LOTTO_NUMBER_JSON_PATH = "json/compactLottoNumber.json";

/** 동행복권 API 요청 제한 시간(단위: ms). 늘리면 느린 응답을 더 오래 기다려요. */
export const LOTTO_REQUEST_TIMEOUT_MS = 15_000;

/** 동행복권 API 요청 실패 시 최대 재시도 횟수(단위: 횟수). 늘리면 일시 장애 복구 가능성과 실행 시간이 함께 늘어요. */
export const LOTTO_REQUEST_MAX_RETRIES = 3;

/** 동행복권 API 재시도 사이의 기본 대기 시간(단위: ms). 실제 대기 시간은 시도 횟수에 비례해 늘어나요. */
export const LOTTO_REQUEST_RETRY_DELAY_MS = 1_000;

/** 동행복권 API 요청에 사용하는 User-Agent 값. 변경하면 사이트에서 요청을 식별하는 방식이 달라질 수 있어요. */
export const LOTTO_REQUEST_USER_AGENT =
  "public-storage-lotto-updater/1.0 (+https://github.com/teams-jh/public-storage)";

// ============================================================================
// 6. MP3 및 이미지의 MP4 변환 설정
// ============================================================================

/**
 * make_mp4.py가 MP3와 PNG/JPG를 찾는 입력 폴더 (단위: macro/make_mp4 기준 상대 경로).
 * 값을 바꾸면 같은 이름의 음원과 이미지를 검색하는 위치가 달라져요.
 * 입력 폴더 바로 아래 파일만 처리해요.
 */
export const MAKE_MP4_INPUT_FOLDER = "merge_1hour";

/**
 * macro/make_mp4의 오디오 반복 종료 기준 (단위: 초).
 * 완성 영상은 이 길이와 같아도 부족하며 반드시 초과해야 해요.
 * 값을 늘리면 MP3 반복 횟수와 출력 MP4 크기 및 변환 시간이 함께 늘어나요.
 */
export const MAKE_MP4_MIN_DURATION_SECONDS = 3600;

/**
 * FFmpeg가 MP3 길이를 소수점 둘째 자리까지 표시할 때의 최대 반올림 오차 (단위: 초).
 * 이 값을 줄이면 한 시간 경계에 가까운 파일의 반복 횟수가 부족해질 수 있어요.
 */
export const MAKE_MP4_DURATION_ROUNDING_SECONDS = 0.005;

/**
 * macro/make_mp4의 정지 이미지 영상 프레임 빈도 (단위: 초당 프레임).
 * 값을 늘리면 MP4 인코딩 시간과 파일 크기가 늘어나요.
 */
export const MAKE_MP4_VIDEO_FPS = 1;

/**
 * make_k_pop.py 가사 영상의 프레임 빈도 (단위: 초당 프레임).
 * 높이면 가사 전환 시점이 정밀해지고 인코딩 시간과 파일 크기가 늘어나요.
 * 기존 1시간 영상의 MAKE_MP4_VIDEO_FPS와 독립적으로 조절해요.
 */
export const MAKE_K_POP_VIDEO_FPS = 30;

/**
 * macro/make_mp4의 AAC 오디오 비트레이트 (단위: kbps).
 * 값을 늘리면 음질과 출력 파일 크기가 함께 늘어나요.
 */
export const MAKE_MP4_AUDIO_BITRATE_KBPS = 192;

/**
 * make_dreamcore.py의 입력, 출력, 효과 설정이에요. Python에서 JSON으로 읽어요.
 * - images_folder, mp3_folder, output_folder: 스크립트 기준 상대 경로예요. 바꾸면 기본 입력 위치와 저장 위치가 달라져요.
 * - masks_folder_name: 이미지 폴더 옆 수면 마스크 폴더의 이름이에요. 바꾸면 자동으로 찾는 마스크 위치가 달라져요.
 * - width, height: 출력 해상도(짝수 픽셀)예요. 높이면 프레임당 처리량과 인코딩 시간이 늘어요.
 * - vhs_width_px: 확대 전 사진과 노이즈의 가로 해상도(픽셀)예요. 낮추면 윤곽이 부드러워지고 입자가 넓어져요.
 * - fps: 출력 프레임 빈도(프레임/초)예요. 높이면 움직임이 부드러워지고 인코딩 시간이 늘어요.
 * - transition_seconds: 장면이 겹치는 시간(초)이에요. 늘리면 디졸브가 길어지고 단독으로 보이는 시간이 짧아져요.
 * - zoom_fraction, pan_fraction: 기본 배율과 화면 너비 대비 변화량(0~1)이에요. 높이면 카메라 이동이 커져요.
 * - water_displacement_px: 출력 기준 물결 변위의 최대 크기(픽셀)예요. 높이면 물이 더 많이 움직여요.
 * - water_wavelength_px, water_period_seconds: 물결 간격(픽셀)과 한 주기(초)예요. 높이면 물결이 더 넓고 느려져요.
 * - water_glint_levels: 물빛의 최대 밝기 증가량(0~255 중 단계)이에요. 높이면 반짝임이 뚜렷해져요.
 * - desaturation_fraction: 채도를 빼는 비율(0~1)이에요. 높이면 색이 더 옅어져요.
 * - bloom_threshold, bloom_radius_px, bloom_strength: 빛 번짐의 밝기 기준(0~255), 블러 표준편차(픽셀), 합성 비율(0~1)이에요. 기준을 낮추면 번짐이 더 많은 곳에 생기고, 반경과 강도를 높이면 넓고 선명해져요.
 * - brightness_period_seconds, brightness_fraction: 밝기 변화의 목표 주기(초)와 최대 변화 비율(0~1)이에요. 높이면 더 느리거나 뚜렷하게 변해요.
 * - grain_levels, grain_shadow_levels: 밝은 곳과 어두운 곳에서의 흑백 노이즈 최대 변화량(0~127 중 명암 단계)이에요. 높이면 각 영역에서 입자가 더 뚜렷해져요.
 * - grain_shadow_ceiling, grain_interval_frames: 그림자 추가 노이즈가 사라지는 명암값(1~255)과 새 패턴 사이 간격(프레임)이에요. 높이면 추가 노이즈가 더 밝은 영역까지 보이거나 패턴이 더 천천히 바뀌어요.
 * - tracking_gap_min_seconds, tracking_gap_max_seconds: 가로 띠 사이의 최소·최대 대기 시간(초)이에요. 높이면 띠가 드물게 나타나요.
 * - tracking_min_frames, tracking_max_frames: 가로 띠가 유지되는 최소·최대 프레임 수예요. 높이면 흔들림이 길어져요.
 * - tracking_height_min_px, tracking_height_max_px: 가로 띠의 최소·최대 높이(출력 픽셀)예요. 높이면 세로로 더 넓은 영역이 흔들려요.
 * - tracking_shift_min_px, tracking_shift_max_px: 띠 가운데의 최소·최대 좌우 이동량(출력 픽셀)이에요. 높이면 띠 안의 흔들림이 커져요.
 * - tracking_band_levels: 띠 가운데의 최대 밝기 증가량(0~255 중 단계)이에요. 높이면 가로 띠가 선명해져요.
 * - video_crf, encoder_preset: H.264 품질 값(0~51)과 속도 프리셋 이름이에요. CRF를 낮추면 화질과 파일 크기가 올라가고, 빠른 프리셋을 고르면 인코딩 시간이 줄어요.
 */
export const MAKE_DREAMCORE_CONFIG = {
  "images_folder": "dreamcore/images",
  "mp3_folder": "dreamcore/mp3",
  "output_folder": "result/dreacore",
  "masks_folder_name": "masks",
  "width": 1920,
  "height": 1080,
  "vhs_width_px": 960,
  "fps": 30,
  "transition_seconds": 2,
  "zoom_fraction": 0.04,
  "pan_fraction": 0.01,
  "water_displacement_px": 1.6,
  "water_wavelength_px": 156,
  "water_period_seconds": 5,
  "water_glint_levels": 2.5,
  "desaturation_fraction": 0.09,
  "bloom_threshold": 211,
  "bloom_radius_px": 9,
  "bloom_strength": 0.22,
  "brightness_period_seconds": 8,
  "brightness_fraction": 0.007,
  "grain_levels": 2,
  "grain_shadow_levels": 6,
  "grain_shadow_ceiling": 115,
  "grain_interval_frames": 2,
  "tracking_gap_min_seconds": 3,
  "tracking_gap_max_seconds": 8,
  "tracking_min_frames": 2,
  "tracking_max_frames": 4,
  "tracking_height_min_px": 7,
  "tracking_height_max_px": 15,
  "tracking_shift_min_px": 1,
  "tracking_shift_max_px": 3,
  "tracking_band_levels": 2,
  "video_crf": 18,
  "encoder_preset": "veryfast"
} as const;

/**
 * make_cutter.py에서 쓸 대사 감지와 MP4 저장 설정이에요.
 * - input_folder, output_folder: 스크립트 기준 입력·출력 폴더 이름이에요. 바꾸면 영상을 찾거나 저장하는 위치가 달라져요.
 * - sample_rate_hz: 음성 분석의 초당 샘플 수(Hz)예요. Silero VAD와 Whisper가 사용하는 16kHz에 맞춰요.
 * - scan_seconds, scan_context_seconds: 한 번에 분석할 길이(초)와 앞뒤에서 이어 붙일 길이(초)예요. 늘리면 분석 경계에 필요한 문맥이나 메모리 사용량이 늘어요.
 * - detection_pause_ms: 음성 감지에서 대사 끝으로 볼 최소 쉼(ms)이에요. 높이면 아주 짧은 쉼이 대사에 더 많이 포함돼요.
 * - pause_ms: 대사를 별도 구간으로 나누는 최소 쉼(ms)이에요. 높이면 짧은 쉼을 더 많이 합쳐요.
 * - speech_padding_ms: 대사 시작과 끝에 남길 여유(ms)예요. 높이면 대사 주변 소리가 더 길게 남아요.
 * - minimum_edge_seconds: 영상의 맨 앞뒤에서 따로 저장할 최소 길이(초)예요. 높이면 시작과 끝의 짧은 구간이 인접 장면에 더 많이 포함돼요.
 * - video_crf: H.264 품질 값(0~51)이에요. 낮추면 화질과 파일 크기가 올라가요.
 * - encoder_preset: H.264 인코딩 속도 설정 이름이에요. 빠를수록 같은 품질에서 파일 크기가 커질 수 있어요.
 * - audio_bitrate_kbps: AAC 오디오 트랙 하나의 비트레이트(kbps)예요. 높이면 음질과 파일 크기가 올라가요.
 * - number_width: 장면 번호를 채울 최소 자릿수예요. 늘리면 파일명 앞의 0이 많아져요.
 * - subtitle_order: 원본 언어별 SRT의 두 줄 순서예요. 키는 Whisper 언어 코드며, 바꾸면 자동 감지와 명령줄에서 선택할 수 있는 언어가 달라져요.
 * - audio_language_tags: MP4 오디오에 기록된 언어를 Whisper 언어 코드로 바꿔요. 추가하면 더 많은 언어 표기를 바로 알아볼 수 있어요.
 * - language_sample_seconds: 언어 정보가 없는 영상에서 언어 감지에 쓸 대사의 최대 길이(초)예요. 늘리면 언어 감지에 쓰는 오디오가 길어져요.
 * - whisper_model, whisper_device, whisper_compute_type: 자막에 사용할 모델 이름, 실행 장치, 연산 형식이에요. 큰 모델은 처리 시간과 메모리가 더 필요해요.
 * - translation_model, translation_tags: 로컬 NLLB 번역 모델과 언어 코드예요. 바꾸면 번역 품질이나 번역에 사용하는 언어가 달라져요.
 * - translation_batch_size, translation_max_new_tokens: 한 번에 번역할 자막 개수와 자막당 최대 생성 토큰 수예요. 높이면 메모리와 처리 시간이 늘어날 수 있어요.
 */
export const MAKE_CUTTER_CONFIG = {
  "input_folder": "example",
  "output_folder": "result",
  "sample_rate_hz": 16000,
  "scan_seconds": 60,
  "scan_context_seconds": 3,
  "detection_pause_ms": 250,
  "pause_ms": 2000,
  "speech_padding_ms": 250,
  "minimum_edge_seconds": 0.25,
  "video_crf": 18,
  "encoder_preset": "veryfast",
  "audio_bitrate_kbps": 192,
  "number_width": 4,
  "subtitle_order": { "ko": ["ko", "en"], "en": ["en", "ko"], "ja": ["ko", "ja"] },
  "audio_language_tags": { "kor": "ko", "eng": "en", "jpn": "ja" },
  "language_sample_seconds": 30,
  "whisper_model": "small",
  "whisper_device": "cpu",
  "whisper_compute_type": "int8",
  "translation_model": "facebook/nllb-200-distilled-600M",
  "translation_tags": { "ko": "kor_Hang", "en": "eng_Latn", "ja": "jpn_Jpan" },
  "translation_batch_size": 8,
  "translation_max_new_tokens": 192
} as const;

/**
 * 합치기 영상에서 --merge의 반복 횟수를 생략했을 때 적용하는 최소 재생 시간(초).
 * 하위 폴더의 곡 묶음을 통째로 반복해 이 시간 이상을 채워요.
 * 값을 높이면 필요한 반복 횟수와 인코딩 시간, 파일 크기가 늘어날 수 있어요.
 */
export const MAKE_POP_MERGE_MIN_DURATION_SECONDS = 3600;

/**
 * 합치기 영상에 사용하는 공통 오디오 샘플링 주파수(Hz).
 * 원본 음원의 주파수가 달라도 같은 형식으로 이어 붙일 수 있어요.
 * 값을 바꾸면 출력 오디오의 주파수와 변환 중 임시 파일의 크기가 달라져요.
 */
export const MAKE_POP_MERGE_AUDIO_SAMPLE_RATE_HZ = 48000;

/**
 * 합치기 영상에 사용하는 공통 오디오 채널 수(개). 2는 스테레오예요.
 * 값을 바꾸면 출력 오디오의 채널 구성과 원본 음원의 믹싱 방식이 달라져요.
 */
export const MAKE_POP_MERGE_AUDIO_CHANNELS = 2;

/**
 * 개별·합치기 가사 영상에서 곡마다 맞출 평균 체감 음량(LUFS).
 * 값을 높이면 곡이 더 크게 들려요. 가장 큰 소리가 제한을 넘으면 증폭을 줄여요.
 */
export const MAKE_POP_MERGE_TARGET_LOUDNESS_LUFS = -16;

/**
 * 개별·합치기 가사 영상의 오디오 변환 전 실제 최대 피크 상한(dBTP).
 * 값을 낮추면 소리가 잘리는 것을 막을 여유가 늘고, 피크가 큰 곡은 목표 음량보다 작게 들릴 수 있어요.
 */
export const MAKE_POP_MERGE_MAX_TRUE_PEAK_DBTP = -2;

/**
 * 한국 음악 합치기 타임스탬프를 저장할 파일 경로(단위: macro/make_mp4 기준 상대 경로).
 * 값을 바꾸면 --timestamp 보고서의 저장 위치와 파일명이 달라져요.
 */
export const MAKE_K_POP_MERGE_TIMESTAMP_OUTPUT = "result/timestamp_result.txt";

/**
 * 영어 음악 합치기 타임스탬프를 저장할 파일 경로(단위: macro/make_mp4 기준 상대 경로).
 * 값을 바꾸면 영어 음악 --timestamp 보고서의 저장 위치와 파일명이 달라져요.
 */
export const MAKE_ENG_POP_MERGE_TIMESTAMP_OUTPUT = "result/eng_pop_timestamp_result.txt";

/**
 * 타임스탬프에서 한 시간을 환산하는 기준(단위: 초/시간).
 * 값을 바꾸면 누적 재생 시간에서 시간으로 넘어가는 경계가 달라져요.
 */
export const MAKE_POP_MERGE_SECONDS_PER_HOUR = 3600;

/**
 * 타임스탬프에서 한 분을 환산하는 기준(단위: 초/분).
 * 값을 바꾸면 누적 재생 시간에서 분으로 넘어가는 경계가 달라져요.
 */
export const MAKE_POP_MERGE_SECONDS_PER_MINUTE = 60;

/**
 * MP4에서 한글·영어 가사에 쓸 기본 글꼴 이름(문자열)이에요.
 * Noto Sans KR Bold(700)는 "noto_sans_kr_bold", 카페24 동동체는 "cafe24_dongdong"으로 이 값만 바꿔 주세요.
 * 바꾼 글꼴은 새로 렌더링하는 가사에 적용돼요. 기존 한 곡 영상에 적용하려면 --force로 다시 만들어 주세요.
 */
export const MAKE_MP4_LYRICS_FONT = "noto_sans_kr_bold";

/**
 * 가사 영상 생성 설정. Python에서 JSON으로 읽으므로 키와 문자열은 큰따옴표를 사용해요.
 * input_folder/output_folder: make_mp4 폴더 기준 입력/결과 경로. 바꾸면 검색할 음원과 저장할 영상의 위치가 달라져요.
 * merge_input_folder/merge_output_folder: 합치기 모드의 make_mp4 기준 입력/결과 상대 경로. 바꾸면 하위 폴더 검색 위치와 합친 MP4의 저장 위치가 달라져요.
 * hour_suffix: 반복 영상 파일명에 붙일 문자열. 바꾸면 한 곡 영상과 구분하는 이름이 달라져요.
 * repeat_duration_seconds: 반복 영상이 반드시 초과해야 하는 기준 길이(초). 곡 전체 단위로 반복하며 마지막 곡을 자르지 않아요. 늘리면 반복 횟수와 파일 크기가 늘어나요.
 * repeat_gap_seconds: 반복되는 곡 사이의 무음 길이(초). 늘리면 곡 사이의 대기 시간이 길어져요. 첫 곡 앞과 마지막 곡 뒤에는 붙이지 않아요.
 * rect: 이미지 기준 x/y/너비/높이 비율(0~1). 바꾸면 한영 가사 영역이 이동해요.
 * font_presets: 글꼴 이름별 파일 경로와 렌더링 설정이에요. file은 make_mp4 기준 상대 경로예요.
 * font_presets의 line_height_ratio는 글자 크기 대비 줄 높이의 최소 비율(0 초과)이에요. 1.0이면 글자 크기만큼 높이를 잡고, 실제 글자가 더 높으면 그만큼 늘려요. 값을 높이면 줄 사이 여백이 넓어져요. 생략하면 글꼴의 기본 높이를 써요.
 * font_candidates: 선택한 글꼴 파일이 없을 때 쓸 한영 글꼴 경로 목록이에요. 앞에서부터 처음 있는 파일을 사용해요.
 * font_ratio/min_font_ratio: 이미지 높이 대비 기본/최소 글자 크기 비율. 한글·영어 각각 명시한 줄바꿈을 유지하며 줄별 너비와 묶음 높이에 맞춰 줄여요. 최소값을 낮추면 더 긴 문장이 들어가요.
 * source_language/target_language: 인식할 원문/번역 언어 코드. source_label/target_label은 안내에 표시할 언어 이름이에요. 바꾸면 인식·번역 방향과 화면의 위아래 언어가 달라져요.
 * romanization_language: 원문과 번역 사이에 표시할 발음 표기(로마자) JSON 키 이름이에요. null이면 발음 표기 줄을 쓰지 않아요.
 * romanization_font_scale: 원문 글자 크기 대비 발음 표기(rom) 글자 크기 비율(0~1). 줄이면 가운데 발음 표기가 더 작게 보여요.
 * romanization_language_gap_ratio: 원문·발음 표기·번역 3줄을 함께 표시할 때 원문 글자 크기 대비 줄 묶음 사이 간격 비율(0 이상). 늘리면 세 줄 사이가 넓어져요.
 * deduplicate_same_translation: 원문과 번역 문장이 같을 때(예: 영어만 부르는 구간) 원문 한 줄만 표시할지 여부(불리언)예요. false면 같은 문장도 함께 표시해요.
 * translation_font_scale: 원문 글자 크기 대비 번역 글자 크기 비율(0~1). 줄이면 아래쪽 번역이 더 작게 보여요.
 * context_radius: 현재 가사 앞뒤에 표시할 가사 개수(각 방향 기준 개). 1이면 이전·현재·다음 최대 3개를 표시해요.
 * context_opacity: 이전·다음 가사와 발화 전 대기 가사의 불투명도(0~1). 낮추면 흐려지고 노래 중인 현재 가사는 불투명하게 표시해요.
 * context_slot_gap_ratio: 각 가사 영역 높이 대비 비워 둘 간격 비율(0~1). 늘리면 가사 묶음 사이 간격이 넓어져요.
 * context_cue_gap_ratio: 원문 글자 크기 대비 이전·현재·다음 가사 묶음 사이의 최대 간격 비율(0 이상). 줄이면 묶음 사이 빈 여백이 줄어요. null이면 칸 높이 기준 간격을 그대로 써요.
 * uniform_cue_box_height: 1줄·2줄·3줄 가사가 번갈아 나올 때도 모든 가사 칸과 강조 띠 높이를 기본 줄 수(rom이 있으면 3줄, 없으면 2줄)에 맞춰 일정하게 유지할지 여부(불리언)예요. true면 1줄 가사도 위아래에 균등한 여백을 두고 가운데에 배치해요.
 * line_gap_ratio/language_gap_ratio: 글자 크기 대비 줄/언어 사이 간격 비율. 늘리면 더 넓게 배치해요.
 * text_color/panel_color: 가사 글자와 가사 영역 배경의 RGB 색상 문자열이에요. 바꾸면 모든 언어에 적용돼요.
 * panel_opacity/highlight_opacity: 검은 패널과 현재 가사 띠의 불투명도(0~1)예요. 현재 가사 띠는 사진 위에 바로 합성해요. 각 값을 낮추면 해당 영역에 사진이 더 비쳐요.
 * panel_padding_ratio: 이미지 높이 대비 가사 패널 여백 비율(0~1)이에요. 높이면 가사 위치는 그대로 두고 패널을 상하좌우로 넓혀요. 이미지 가장자리까지만 넓어져요.
 * highlight_sample_size: 색을 뽑을 사진 영역을 줄일 때 쓰는 최대 변 길이(픽셀)예요. 늘리면 작은 색 영역을 더 잘 살리지만 색 계산이 느려져요.
 * highlight_palette_size: 사진 영역에서 비교할 대표 색 개수(1~256개)예요. 늘리면 여러 색을 더 세분해 비교해요.
 * highlight_saturation_scale: 선택한 색의 채도를 유지하는 비율(0~1)이에요. 높이면 강조 띠의 색이 선명해져요.
 * highlight_value_range: 사진에서 뽑은 강조색의 HSV 명도를 제한하는 [최소, 최대] 비율(0~1)이에요. 최소값을 높이면 어두운 색이 더 밝아지고, 최대값을 낮추면 밝은 색이 더 어두워져요.
 * text_padding_ratio/min_text_padding_px: 가사 줄 주변 여백을 계산할 글자 크기 대비 비율(0 이상)과 최소 여백(픽셀)이에요. 높이면 긴 줄이 더 일찍 줄바꿈되거나 작아져요.
 * model/device/compute_type: 로컬 음성 인식 모델·장치·연산 형식. 큰 모델은 메모리와 시간이 더 필요해요.
 * beam_size: 음성 인식 탐색 후보 수(개). 늘리면 탐색 시간이 늘어나요.
 * max_chars/max_cue_seconds: 자동 가사 한 구간의 글자 수/길이(초) 상한. 줄이면 더 자주 바뀌어요.
 * translation_timeout_seconds: 번역 요청 제한 시간(초). 늘리면 응답을 더 오래 기다려요.
 * translation_backend: 기본 번역 방식(local/google). local은 내려받은 모델로 PC에서 번역해요.
 * translation_model: 로컬 한국어→영어 모델 ID 또는 폴더 경로. 변경하면 번역 품질과 다운로드 용량이 달라져요.
 * translation_max_new_tokens: 한 문장에서 생성할 최대 토큰 수(개). 늘리면 긴 번역을 생성할 수 있어요.
 * encoder_preset/crf: H.264 속도 설정/품질 지수(0~51). 느린 preset과 낮은 crf는 변환 비용이 늘어요.
 * title_subtitle_text: 최초 가사 시작 전 인트로 화면에서 노래 제목 아래에 표시할 부제 문구예요.
 * title_min_duration_seconds: 노래 시작 직후 가사가 나오더라도 인트로 제목을 최소한으로 보여 줄 시간(단위: 초)이에요. 0.5이면 첫 가사가 0초에 시작해도 0.5초 동안 제목을 표시해요.
 * title_area_left_ratio/title_area_right_ratio: 4:6 분할 화면에서 인트로 제목·부제를 배치할 오른쪽 영역의 가로 시작·끝 비율(0~1)이에요. 0.4~1.0이면 오른쪽 60% 영역을 사용해요.
 * title_light_bg_luminance_threshold: 오른쪽 배경 영역을 밝은 배경으로 판단할 상대 휘도 기준(0~1)이에요. 기준 미만인 어두운 배경에서는 밝은 제목 그라데이션 조합을 자동으로 선택해요.
 * title_latin_fonts_folder/title_korean_fonts_folder: 영문·한글 노래 제목 전용 폰트 폴더(macro/make_mp4 기준 상대 경로)예요. 이 폴더 안의 .ttf/.otf 파일 중에서 곡별 시드로 랜덤 선택해요.
 * title_latin_font_candidates/title_korean_font_candidates: 전용 폰트 폴더가 비어 있을 때 대신 쓸 예비 글꼴 경로 목록이에요.
 * title_subtitle_font_candidates: 부제(HAN/ROM/ENG Lyrics)에 사용할 깔끔한 산세리프 글꼴 후보 목록이에요.
 * title_gradient_palettes/title_dark_bg_gradient_palettes: 밝은 배경/어두운 배경에서 인트로 노래 제목에 랜덤으로 적용할 2색 그라데이션 조합 목록이에요.
 * title_max_font_ratio/title_min_font_ratio: 캔버스 높이 대비 인트로 노래 제목의 최대·최소 글자 크기 비율(0~1)이에요.
 * title_subtitle_font_ratio/title_subtitle_tracking_ratio/title_subtitle_gap_px: 부제 글자 크기 비율, 자간 비율, 제목과 부제 사이 간격(픽셀, 1080p 기준)이에요.
 * title_padding_x_ratio: 인트로 제목 영역 너비 대비 좌우 여백 비율(0~0.5)이에요.
 * title_area_top_padding_px/title_area_bottom_padding_px: 인트로 제목 영역의 위·아래 최소 여백(픽셀, 1080p 기준)이에요.
 * title_extrude_depth_px/title_shadow_offset_px/title_shadow_blur_px/title_shadow_opacity: 인트로 제목의 3D 음영 깊이와 부드러운 그림자 설정이에요.
 * subtitle_extrude_depth_px/subtitle_shadow_offset_px/subtitle_shadow_blur_px/subtitle_shadow_opacity: 부제의 3D 음영 깊이와 부드러운 그림자 설정이에요.
 */
export const MAKE_K_POP_LYRICS_CONFIG = {
  "source_language": "ko",
  "target_language": "en",
  "romanization_language": "rom",
  "source_label": "한글",
  "target_label": "영어",
  "deduplicate_same_translation": true,
  "input_folder": "k_pop",
  "output_folder": "result/k_pop",
  "merge_input_folder": "k_pop_merge",
  "merge_output_folder": "result/k_pop_merge",
  "hour_suffix": "_1hour",
  "repeat_duration_seconds": 3600,
  "repeat_gap_seconds": 3,
  "rect": [0.42, 0.16, 0.54, 0.68],
  "font_presets": {
    "noto_sans_kr_bold": { "file": "NotoSansKR-Bold.otf", "line_height_ratio": 1.0 },
    "cafe24_dongdong": { "file": "Cafe24DongdongRegular.ttf" }
  },
  "font_candidates": ["C:/Windows/Fonts/malgun.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc"],
  "font_ratio": 0.044,
  "min_font_ratio": 0.002,
  "romanization_font_scale": 0.85,
  "translation_font_scale": 0.93,
  "context_radius": 1,
  "context_opacity": 0.25,
  "context_slot_gap_ratio": 0.1,
  "context_cue_gap_ratio": 1.2,
  "uniform_cue_box_height": true,
  "line_gap_ratio": 0.3,
  "language_gap_ratio": 0.8,
  "romanization_language_gap_ratio": 0.35,
  "text_color": "#ffffff",
  "panel_color": "#000000",
  "panel_opacity": 0.5,
  "panel_padding_ratio": 0.038,
  "highlight_opacity": 0.78,
  "highlight_sample_size": 64,
  "highlight_palette_size": 12,
  "highlight_saturation_scale": 0.8,
  "highlight_value_range": [0.4, 0.52],
  "text_padding_ratio": 0.04,
  "min_text_padding_px": 2,
  "model": "large-v3",
  "device": "cpu",
  "compute_type": "int8",
  "beam_size": 5,
  "max_chars": 28,
  "max_cue_seconds": 7,
  "translation_timeout_seconds": 30,
  "translation_backend": "local",
  "translation_model": "Helsinki-NLP/opus-mt-ko-en",
  "translation_max_new_tokens": 128,
  "encoder_preset": "veryfast",
  "crf": 20,
  "title_subtitle_text": "HAN/ROM/ENG Lyrics",
  "title_min_duration_seconds": 0.5,
  "title_area_left_ratio": 0.4,
  "title_area_right_ratio": 1.0,
  "title_light_bg_luminance_threshold": 0.22,
  "title_latin_fonts_folder": "title_fonts/en",
  "title_korean_fonts_folder": "title_fonts/ko",
  "title_latin_font_candidates": [
    "C:/Windows/Fonts/Montserrat-Black.ttf",
    "C:/Windows/Fonts/BarlowCondensed-Black.ttf",
    "C:/Windows/Fonts/BebasNeue-Regular.ttf",
    "C:/Windows/Fonts/Oswald-Bold.ttf",
    "C:/Windows/Fonts/Raleway-Black.ttf",
    "C:/Windows/Fonts/Lato-Black.ttf",
    "C:/Windows/Fonts/RobotoSlab-Black.ttf",
    "C:/Windows/Fonts/Dosis-ExtraBold.ttf",
    "C:/Windows/Fonts/BAUHS93.TTF"
  ],
  "title_korean_font_candidates": [
    "NotoSansKR-Bold.otf",
    "C:/Windows/Fonts/NanumGothicExtraBold.ttf",
    "C:/Windows/Fonts/KoPubDotumBold.ttf",
    "C:/Windows/Fonts/NanumMyeongjoExtraBold.ttf",
    "C:/Windows/Fonts/KoPubBatangBold.ttf",
    "C:/Windows/Fonts/malgunbd.ttf"
  ],
  "title_subtitle_font_candidates": [
    "C:/Windows/Fonts/Montserrat-Bold.ttf",
    "C:/Windows/Fonts/Lato-Bold.ttf",
    "NotoSansKR-Bold.otf"
  ],
  "title_gradient_palettes": [
    ["#16265E", "#B8293D"],
    ["#1E2559", "#147A8A"],
    ["#4A1959", "#C4366F"],
    ["#1F2937", "#2653B8"],
    ["#124B42", "#1F8A5B"],
    ["#6B1835", "#D15145"],
    ["#3D231B", "#A67519"],
    ["#2D1D66", "#8836B5"],
    ["#12355B", "#1F75B8"],
    ["#262B38", "#A84266"]
  ],
  "title_dark_bg_gradient_palettes": [
    ["#F8FAFC", "#93C5FD"],
    ["#FFF7ED", "#FDBA74"],
    ["#FDF2F8", "#F9A8D4"],
    ["#ECFEFF", "#67E8F9"],
    ["#F5F3FF", "#C4B5FD"],
    ["#ECFDF5", "#6EE7B7"],
    ["#FEFCE8", "#FDE047"],
    ["#FFE4E6", "#FDA4AF"],
    ["#F0F9FF", "#7DD3FC"],
    ["#FAF5FF", "#E879F9"]
  ],
  "title_max_font_ratio": 0.42,
  "title_min_font_ratio": 0.04,
  "title_subtitle_font_ratio": 0.062,
  "title_subtitle_tracking_ratio": 0.07,
  "title_subtitle_gap_px": 36,
  "title_padding_x_ratio": 0.04,
  "title_area_top_padding_px": 36,
  "title_area_bottom_padding_px": 36,
  "title_extrude_depth_px": 7,
  "title_shadow_offset_px": 12,
  "title_shadow_blur_px": 14,
  "title_shadow_opacity": 0.28,
  "subtitle_extrude_depth_px": 3,
  "subtitle_shadow_offset_px": 6,
  "subtitle_shadow_blur_px": 7,
  "subtitle_shadow_opacity": 0.26
};

/**
 * make_eng_pop.py의 전용 설정. MAKE_K_POP_LYRICS_CONFIG를 공유하고 아래 속성만 덮어써요.
 * input_folder/output_folder는 make_mp4 기준 입력/결과 경로이며 바꾸면 파일 검색·저장 위치가 달라져요.
 * merge_input_folder/merge_output_folder는 make_mp4 기준 합치기 입력/결과 상대 경로이며 바꾸면 하위 폴더 검색·저장 위치가 달라져요.
 * source_language/target_language는 영어 인식·한글 번역 방향, source_label/target_label은 안내 언어 이름이에요.
 * translation_model은 로컬 영어→한국어 번역 모델 ID예요. 바꾸면 번역 품질·다운로드 용량이 달라져요.
 * translation_family는 번역 모델 종류(marian/nllb), translation_source_tag/translation_target_tag는 NLLB 원문/번역 언어 태그예요. 바꾸면 불러올 모델 구조와 번역 언어가 달라져요.
 * context_slot_gap_ratio는 가사 한 칸 높이 대비 묶음 사이에 비워 둘 여백 비율(0~1)이에요. 높이면 이전·현재·다음 가사가 더 뚜렷하게 떨어져 보여요.
 * language_gap_ratio는 원문 글자 크기 대비 영어·한글 사이 간격 비율(0 이상)이에요. 낮추면 두 언어가 한 가사 묶음으로 모이고 묶음 사이 여백을 더 확보할 수 있어요.
 * auto_wrap_languages는 자동 줄바꿈할 언어 코드 목록이에요. en을 빼면 영어도 한 줄에 맞춰 축소하며 원문과 시간 정보는 바꾸지 않아요.
 * auto_wrap_min_font_scale은 자동 줄바꿈 언어의 기본 글자 크기 대비 최소 비율(0~1)이에요. 0.8이면 기본 크기의 80% 아래로 줄이지 않아요. 높이면 읽기 쉬워지지만 공간이 부족할 때 주변 가사가 더 자주 생략돼요.
 * 나머지 글자 크기 비율·색상·투명도·무음 길이·반복 기준은 공통 설정과 같은 단위와 효과를 가져요.
 * Python에서 JSON으로 읽으므로 큰따옴표와 JSON 문법을 유지해요.
 */
export const MAKE_ENG_POP_LYRICS_CONFIG = {
  "input_folder": "eng_pop",
  "output_folder": "result/eng_pop",
  "merge_input_folder": "eng_pop_merge",
  "merge_output_folder": "result/eng_pop_merge",
  "source_language": "en",
  "target_language": "ko",
  "romanization_language": null,
  "source_label": "영어",
  "target_label": "한글",
  "deduplicate_same_translation": false,
  "context_slot_gap_ratio": 0.2,
  "language_gap_ratio": 0.4,
  "auto_wrap_languages": ["en"],
  "auto_wrap_min_font_scale": 0.8,
  "translation_model": "facebook/nllb-200-distilled-600M",
  "translation_family": "nllb",
  "translation_source_tag": "eng_Latn",
  "translation_target_tag": "kor_Hang"
};

/**
 * 합치기 영상의 일본어 곡 설정. 나머지 값은 MAKE_K_POP_LYRICS_CONFIG를 공유해요.
 * source_language/target_language는 원문과 번역의 언어 코드이며, 바꾸면 인식과 표시 순서가 달라져요.
 * source_label/target_label은 안내에 표시할 언어 이름이에요.
 * source_font_candidates는 일본어 원문 폰트 경로 목록이에요. 앞에서부터 존재하는 폰트를 사용해요.
 * translation_model은 로컬 번역 모델 ID, translation_family는 모델 종류예요. 바꾸면 번역 품질과 다운로드 용량이 달라져요.
 * translation_source_tag/translation_target_tag는 NLLB 원문/번역 언어 태그예요. 바꾸면 모델에서 사용하는 언어가 달라져요.
 * Python에서 JSON으로 읽으므로 큰따옴표와 JSON 문법을 유지해요.
 */
export const MAKE_JA_POP_LYRICS_CONFIG = {
  "source_language": "ja",
  "target_language": "ko",
  "romanization_language": null,
  "source_label": "일본어",
  "target_label": "한글",
  "deduplicate_same_translation": false,
  "source_font_candidates": ["C:/Windows/Fonts/YuGothM.ttc", "C:/Windows/Fonts/msgothic.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"],
  "translation_model": "facebook/nllb-200-distilled-600M",
  "translation_family": "nllb",
  "translation_source_tag": "jpn_Jpan",
  "translation_target_tag": "kor_Hang"
};

/**
 * make_total_merge.py의 합치기 설정. 나머지 값은 MAKE_K_POP_LYRICS_CONFIG를 공유해요.
 * merge_input_folder/merge_output_folder는 macro/make_mp4 기준 상대 경로예요. 바꾸면 검색할 MP3와 저장할 MP4의 위치가 달라져요.
 * merge_timestamp_output은 macro/make_mp4 기준 상대 경로예요. 바꾸면 --timestamp 보고서의 저장 위치가 달라져요.
 * merge_flat_input은 입력 폴더에 바로 있는 곡을 한 묶음으로 처리할지 정해요(불리언). false면 하위 폴더별로 묶어요.
 * merge_track_profiles는 가사 JSON의 원문 언어 코드와 가사 설정 이름을 연결해요. 바꾸면 언어별 표시 순서, 글꼴, 번역이 달라져요.
 * Python에서 JSON으로 읽으므로 큰따옴표와 JSON 문법을 유지해요.
 */
export const MAKE_TOTAL_MERGE_LYRICS_CONFIG = {
  "merge_input_folder": "total_merge",
  "merge_output_folder": "result/total_merge",
  "merge_timestamp_output": "result/total_merge_timestamp_result.txt",
  "merge_flat_input": true,
  "merge_track_profiles": { "ko": "k_pop", "en": "eng_pop", "ja": "ja_pop" }
};

/**
 * make_k_pop_color.py의 멤버별 컬러 코디드 가사 영상 설정이에요.
 * 나머지 공통 항목(글꼴, 인코딩, 반복, 언어)은 MAKE_K_POP_LYRICS_CONFIG를 공유해요.
 * - input_folder/output_folder: macro/make_mp4 기준 입력·결과 폴더 경로예요. 바꾸면 음원 검색과 MP4 저장 위치가 달라져요.
 * - members_images_folder: 입력 폴더 아래에서 멤버 사진 파일을 찾는 하위 폴더 이름이에요. 바꾸면 멤버 사진 검색 위치가 달라져요.
 * - width/height: 16:9 출력 영상 해상도(짝수 픽셀)예요. 높이면 선명도와 렌더링 시간이 함께 늘어요.
 * - top_half_ratio: 전체 높이 중 상단 멤버 사진 영역이 차지하는 비율(0~1)이에요. 0.5이면 위아래를 정확히 절반으로 나눠요.
 * - member_grid_max_columns: 사진 한 줄에 배치할 최대 멤버 수(명)예요. 이 수를 넘으면 여러 줄에 고르게 나눠요. 값을 낮추면 같은 인원에서도 줄이 더 많아져요.
 * - divider_bar_height_px: 상단 사진 바로 아래에 표시하는 가로 강조 바의 높이(픽셀)예요. 늘리면 경계선이 두꺼워져요.
 * - active_tab_extension_px: 노래 중인 멤버 사진의 테두리가 가로 강조 바 아래로 내려오는 길이(픽셀)예요. 0이면 가로 바에 딱 맞게 정렬돼요.
 * - active_border_width_px: 노래 중인 멤버 사진 둘레에 그리는 컬러 테두리 두께(픽셀)예요. 늘리면 강조 테두리가 더 뚜렷해져요.
 * - active_border_highlight_mix: 활성 테두리의 블링블링한 광택 그라데이션에서 흰빛으로 밝아지는 최대 비율(0~1)이에요. 높이면 광택이 더 화사해져요.
 * - active_border_shadow_scale: 활성 테두리 그라데이션의 깊은 음영 구간 밝기 배율(0~1)이에요. 낮추면 입체감 있는 대비가 커져요.
 * - active_border_inner_rim_opacity: 활성 테두리 안쪽 경계에 그리는 얇은 하이라이트 선의 불투명도(0~1)예요.
 * - active_inner_glow_px/active_inner_glow_opacity: 노래 중인 멤버 사진 안쪽 가장자리에 번지는 은은한 광채의 너비(픽셀)와 불투명도(0~1)예요.
 * - active_sparkle_count/active_sparkle_opacity: 활성 테두리 위에 배치하는 반짝이(4각 별빛) 개수와 불투명도(0~1)예요. 0이면 별빛을 그리지 않아요.
 * - divider_bar_gloss_mix: 가로 강조 바의 상단·대각 광택 그라데이션 밝기 비율(0~1)이에요. 높이면 바가 더 반짝여 보여요.
 * - member_divider_width_px: 멤버 사진의 행과 열 사이를 나누는 구분선 두께(픽셀)예요. 0이면 빈틈없이 이어 붙여요.
 * - portrait_crop_center_y: 멤버 사진을 세로로 자를 때 기준이 되는 세로 중심 비율(0~1)이에요. 0.25처럼 낮추면 얼굴과 머리가 위쪽으로 잘리지 않아요.
 * - bottom_gradient_height_px: 가로 강조 바 아래로 퍼지는 은은한 그라데이션 높이(픽셀)예요. 늘리면 색 번짐이 아래로 더 길어져요.
 * - bottom_gradient_opacity/multi_gradient_opacity: 단독 멤버/다수(또는 all) 구간에서 그라데이션 시작 불투명도(0~1)예요. 높이면 상단 색 번짐이 진해져요.
 * - background_color/multi_member_color/idle_bar_color: 하단 배경, 2명 이상·all 가사 및 바, 대기 구간 바의 RGB 색상 문자열이에요.
 * - member_name_vignette_ratio/member_name_vignette_opacity: 멤버 이름 가독성을 위해 사진 하단에 까는 어두운 그라데이션의 높이 비율(0~1)과 최대 불투명도(0~1)예요.
 * - member_ko_font_ratio/member_en_font_ratio: 캔버스 높이 대비 멤버 한글·영어 이름 글자 크기 비율(0~1)이에요.
 * - member_name_min_font_px: 멤버 수가 많을 때 이름 글자가 줄어드는 최소 크기(픽셀)예요.
 * - member_name_gap_ratio: 한글 이름과 아래 영어 이름 사이의 세로 간격 비율(한글 글자 크기 대비)이에요.
 * - member_name_bottom_margin_px: 멤버 사진 하단 경계에서 이름까지의 여백(픽셀)이에요.
 * - member_name_stroke_ratio/member_name_min_stroke_px: 멤버 이름 외곽선 두께의 글자 크기 대비 비율과 최소 픽셀 값이에요.
 * - member_name_fill_color: 멤버 이름 글자 내부 색상 문자열이에요. 외곽선에는 각 멤버의 고유 색상을 적용해요.
 * - member_color_saturation_range: 멤버 색상 생성 시 사용하는 HSV 채도 [최소, 최대] 범위(0~1)예요. 높을수록 선명하고 회색·검은색과 멀어져요.
 * - member_color_luminance_range: 흰 배경 가독성과 검은색 구분을 함께 지키기 위한 상대 휘도 [최소, 최대] 범위(0~1)예요.
 * - member_color_hue_jitter_ratio: 색상환을 멤버 수로 나눈 구간 안에서 허용하는 색상 흔들림 비율(0~0.5)이에요. 낮추면 멤버 간 색상 간격이 더 균일해져요.
 * - lyric_padding_x_ratio: 하단 가사 영역의 좌우 여백 비율(전체 너비 대비 0~0.5)이에요.
 * - lyric_padding_top_px/lyric_padding_bottom_px: 하단 가사 영역의 위·아래 여백(픽셀)이에요.
 * - font_ratio/min_font_ratio: 캔버스 높이 대비 하단 한글 가사 기본·최소 크기 비율이에요.
 * - romanization_font_scale/translation_font_scale: 한글 가사 대비 로마자 발음(rom)·영어 번역(en) 크기 비율이에요.
 * - language_gap_ratio/romanization_language_gap_ratio/line_gap_ratio: 언어 묶음 사이와 줄바꿈 줄 사이의 세로 간격 비율이에요.
 * - idle_gap_threshold_seconds: 이전 가사 종료(end)와 다음 가사 시작(start) 사이 간격이 이 시간(초) 이상이면 모든 멤버를 흑백 대기 화면으로 돌려요. 0이면 모든 빈 구간을 대기 화면으로 처리해요.
 * - all_member_tokens: 모든 멤버가 함께 부르는 구간으로 인식할 문자열 목록(대소문자 무시)이에요.
 * - member_image_extensions: 멤버 이름으로 사진 파일을 찾을 때 우선 확인하는 확장자 목록이에요.
 * - sign_image_path: 영상 오른쪽 아래에 넣을 싸인 이미지 경로(저장소 루트 기준 상대 경로, null이면 넣지 않음)예요.
 * - sign_width_ratio: 캔버스 전체 너비 대비 싸인 이미지 가로 비율(0~1)이에요. 늘리면 싸인이 더 크게 보여요.
 * - sign_margin_right_px/sign_margin_bottom_px: 영상 오른쪽·아래쪽 가장자리에서 싸인까지의 여백(픽셀)이에요.
 * - sign_opacity: 싸인 이미지의 불투명도(0~1)예요. 낮추면 은은한 워터마크처럼 보여요.
 * - title_subtitle_text: 최초 가사 시작 전 인트로 화면에서 노래 제목 아래에 표시할 부제 문구예요.
 * - title_min_duration_seconds: 노래 제목(인트로 화면)을 최소한 보여 줄 시간(단위: 초)이에요. 첫 가사가 이 시간보다 일찍 시작하거나 0초에 시작해도 이 시간만큼 제목을 보여 준 뒤 가사를 표시해요. 0이면 첫 가사 시작 시각까지만 보여 줘요.
 * - title_latin_fonts_folder/title_korean_fonts_folder: 영문·한글 노래 제목 전용으로 내려받은 폰트 폴더(macro/make_mp4 기준 상대 경로)예요. 이 폴더 안의 .ttf/.otf 파일 중에서 곡별 시드로 랜덤 선택해요.
 * - title_latin_font_candidates/title_korean_font_candidates: 전용 폰트 폴더가 비어 있을 때 대신 쓸 예비 글꼴 경로 목록이에요.
 * - title_subtitle_font_candidates: 부제(COLOR CODED LYRICS)에 사용할 깔끔한 산세리프 글꼴 후보 목록이에요.
 * - title_gradient_palettes: 인트로 노래 제목과 상단 바에 랜덤으로 적용할 2색 그라데이션 조합 목록이에요.
 * - title_max_font_ratio/title_min_font_ratio: 캔버스 높이 대비 인트로 노래 제목의 최대·최소 글자 크기 비율(0~1)이에요.
 * - title_subtitle_font_ratio: 캔버스 높이 대비 부제 글자 크기 비율(0~1)이에요.
 * - title_subtitle_tracking_ratio: 부제 글자 사이의 추가 자간 비율(부제 글자 크기 대비)이에요.
 * - title_subtitle_gap_px: 노래 제목과 아래 부제 사이의 세로 간격(픽셀)이에요.
 * - title_padding_x_ratio: 인트로 제목 영역의 좌우 여백 비율(전체 너비 대비 0~0.5)이에요.
 * - title_area_top_padding_px/title_area_bottom_padding_px: 하단 영역에서 인트로 제목·부제 묶음의 위·아래 최소 여백(픽셀)이에요.
 * - title_sign_safe_margin_px: 인트로 제목·부제가 오른쪽 아래 싸인과 겹치지 않도록 확보하는 최소 여유 간격(픽셀)이에요.
 * - title_extrude_depth_px: 인트로 제목에 입체감을 주는 얇은 3D 음영 깊이(픽셀)예요.
 * - title_shadow_offset_px/title_shadow_blur_px/title_shadow_opacity: 인트로 제목 아래에 드리우는 부드러운 그림자의 이동(픽셀), 블러 반경(픽셀), 불투명도(0~1)예요.
 * - subtitle_extrude_depth_px/subtitle_shadow_offset_px/subtitle_shadow_blur_px/subtitle_shadow_opacity: 부제(COLOR CODED LYRICS)에 적용하는 3D 음영 깊이와 부드러운 그림자 설정이에요.
 * Python에서 JSON으로 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const MAKE_K_POP_COLOR_LYRICS_CONFIG = {
  "input_folder": "k_pop_color",
  "output_folder": "result/k_pop_color",
  "members_images_folder": "images",
  "width": 1920,
  "height": 1080,
  "top_half_ratio": 0.5,
  "member_grid_max_columns": 12,
  "divider_bar_height_px": 16,
  "active_tab_extension_px": 0,
  "active_border_width_px": 12,
  "active_border_highlight_mix": 0.68,
  "active_border_shadow_scale": 0.72,
  "active_border_inner_rim_opacity": 0.72,
  "active_inner_glow_px": 18,
  "active_inner_glow_opacity": 0.28,
  "active_sparkle_count": 5,
  "active_sparkle_opacity": 0.92,
  "divider_bar_gloss_mix": 0.45,
  "member_divider_width_px": 3,
  "portrait_crop_center_y": 0.25,
  "bottom_gradient_height_px": 72,
  "bottom_gradient_opacity": 0.30,
  "multi_gradient_opacity": 0.14,
  "background_color": "#ffffff",
  "multi_member_color": "#000000",
  "idle_bar_color": "#c8c8c8",
  "member_name_vignette_ratio": 0.26,
  "member_name_vignette_opacity": 0.38,
  "member_ko_font_ratio": 0.036,
  "member_en_font_ratio": 0.024,
  "member_name_min_font_px": 14,
  "member_name_gap_ratio": 0.16,
  "member_name_bottom_margin_px": 22,
  "member_name_stroke_ratio": 0.14,
  "member_name_min_stroke_px": 3,
  "member_name_fill_color": "#ffffff",
  "member_color_saturation_range": [0.76, 0.90],
  "member_color_luminance_range": [0.09, 0.24],
  "member_color_hue_jitter_ratio": 0.14,
  "lyric_padding_x_ratio": 0.05,
  "lyric_padding_top_px": 56,
  "lyric_padding_bottom_px": 44,
  "font_ratio": 0.050,
  "min_font_ratio": 0.014,
  "romanization_font_scale": 0.78,
  "translation_font_scale": 0.98,
  "language_gap_ratio": 0.70,
  "romanization_language_gap_ratio": 0.62,
  "line_gap_ratio": 0.25,
  "idle_gap_threshold_seconds": 1.0,
  "all_member_tokens": ["all", "전체"],
  "member_image_extensions": [".png", ".jpg", ".jpeg", ".webp"],
  "sign_image_path": "public/sign/sign-blood-eng1.png",
  "sign_width_ratio": 0.18,
  "sign_margin_right_px": 32,
  "sign_margin_bottom_px": 24,
  "sign_opacity": 1.0,
  "title_subtitle_text": "COLOR CODED LYRICS",
  "title_min_duration_seconds": 0.5,
  "title_latin_fonts_folder": "title_fonts/en",
  "title_korean_fonts_folder": "title_fonts/ko",
  "title_latin_font_candidates": [
    "C:/Windows/Fonts/Montserrat-Black.ttf",
    "C:/Windows/Fonts/BarlowCondensed-Black.ttf",
    "C:/Windows/Fonts/BebasNeue-Regular.ttf",
    "C:/Windows/Fonts/Oswald-Bold.ttf",
    "C:/Windows/Fonts/Raleway-Black.ttf",
    "C:/Windows/Fonts/Lato-Black.ttf",
    "C:/Windows/Fonts/RobotoSlab-Black.ttf",
    "C:/Windows/Fonts/Dosis-ExtraBold.ttf",
    "C:/Windows/Fonts/BAUHS93.TTF"
  ],
  "title_korean_font_candidates": [
    "NotoSansKR-Bold.otf",
    "C:/Windows/Fonts/NanumGothicExtraBold.ttf",
    "C:/Windows/Fonts/KoPubDotumBold.ttf",
    "C:/Windows/Fonts/NanumMyeongjoExtraBold.ttf",
    "C:/Windows/Fonts/KoPubBatangBold.ttf",
    "C:/Windows/Fonts/malgunbd.ttf"
  ],
  "title_subtitle_font_candidates": [
    "C:/Windows/Fonts/Montserrat-Bold.ttf",
    "C:/Windows/Fonts/Lato-Bold.ttf",
    "NotoSansKR-Bold.otf"
  ],
  "title_gradient_palettes": [
    ["#16265E", "#B8293D"],
    ["#1E2559", "#147A8A"],
    ["#4A1959", "#C4366F"],
    ["#1F2937", "#2653B8"],
    ["#124B42", "#1F8A5B"],
    ["#6B1835", "#D15145"],
    ["#3D231B", "#A67519"],
    ["#2D1D66", "#8836B5"],
    ["#12355B", "#1F75B8"],
    ["#262B38", "#A84266"]
  ],
  "title_max_font_ratio": 0.25,
  "title_min_font_ratio": 0.045,
  "title_subtitle_font_ratio": 0.056,
  "title_subtitle_tracking_ratio": 0.13,
  "title_subtitle_gap_px": 32,
  "title_padding_x_ratio": 0.06,
  "title_area_top_padding_px": 36,
  "title_area_bottom_padding_px": 36,
  "title_sign_safe_margin_px": 24,
  "title_extrude_depth_px": 5,
  "title_shadow_offset_px": 10,
  "title_shadow_blur_px": 11,
  "title_shadow_opacity": 0.28,
  "subtitle_extrude_depth_px": 3,
  "subtitle_shadow_offset_px": 6,
  "subtitle_shadow_blur_px": 7,
  "subtitle_shadow_opacity": 0.26
};

/**
 * make_eng_pop_color.py의 영어 곡 멤버별 컬러 코디드 가사 영상 전용 설정이에요.
 * 화면 구성·테두리·반짝이·인트로 제목·싸인 등 나머지 공통 항목은 MAKE_K_POP_COLOR_LYRICS_CONFIG와 MAKE_K_POP_LYRICS_CONFIG를 공유해요.
 * - input_folder/output_folder: macro/make_mp4 기준 입력·결과 폴더 경로예요. 바꾸면 음원 검색과 MP4 저장 위치가 달라져요.
 * - source_language/target_language: 화면 상단 원문(en)과 하단 번역(ko)의 가사 JSON 키 이름이에요. 바꾸면 가사 표시 순서가 달라져요.
 * - romanization_language: 원문(en)과 번역(ko) 사이에 표시할 발음 표기 가사 JSON 키 이름(pron)이에요. null이면 발음 줄을 표시하지 않아요.
 * - source_label/target_label: 안내·오류 메시지에 표시할 원문·번역 언어 이름이에요.
 * - deduplicate_same_translation: 원문(en)과 번역(ko)이 같은 구간에서 중복되는 번역 줄을 생략할지 여부(불리언)예요. true여도 pron이 원문과 다르면 발음 줄은 함께 표시해요.
 * Python에서 JSON으로 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const MAKE_ENG_POP_COLOR_LYRICS_CONFIG = {
  "input_folder": "eng_pop_color",
  "output_folder": "result/eng_pop_color",
  "source_language": "en",
  "target_language": "ko",
  "romanization_language": "pron",
  "source_label": "영어",
  "target_label": "한글",
  "deduplicate_same_translation": true
};

/**
 * Threads, Instagram, TikTok, 네이버 클립의 웹 게시·예약 요청 뒤 완료 확인 설정이에요.
 * timeout_seconds는 기본 확인 제한 시간(초), platform_timeout_seconds는 플랫폼별 확인 제한 시간(초)이에요.
 * 값을 늘리면 느린 완료 화면도 더 오래 확인하고, 다음 작업을 시작하기까지 더 오래 걸릴 수 있어요.
 * Instagram은 완료를 먼저 확인해도 버튼을 누른 뒤 설정 시간까지 브라우저를 열어둬요.
 * poll_interval_ms는 화면 확인 간격(ms)이며, 줄이면 완료를 더 빨리 감지하고 화면 검사 횟수가 늘어요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const MACRO_POST_SUBMIT_CONFIG = {
  "timeout_seconds": 10,
  "platform_timeout_seconds": { "Instagram": 45, "Threads": 30 },
  "poll_interval_ms": 1000
} as const;

/**
 * 유튜브 일괄 업로드의 파일 경로·입력 형식 설정 (단위: 경로/문자열).
 * 경로는 macro 폴더 기준이며, 바꾸면 읽을 입력 파일과 영상 폴더가 바뀌어요.
 * sections는 게시물마다 필요한 태그 순서이고 separator는 게시물 구분선이에요.
 * video_suffix는 업로드 대상 확장자, time_format은 로컬 예약 시각 형식이에요.
 * retry_delay_seconds는 업로드 실패 반환 후 재시도까지 기다리는 시간(단위: 초, 기본 20초)이에요.
 * post_submit_wait_seconds는 게시·예약 버튼을 누른 뒤 서버 처리를 기다리는 시간(단위: 초, 기본 10초)이에요.
 * 값을 늘리면 완료 화면을 확인하고 다음 영상을 시작하기까지 더 오래 걸려요.
 * completion_wait_seconds는 완료 모달 후 추가 대기(단위: 초)예요.
 * max_retries는 영상당 추가 시도 횟수(단위: 회, 기본 1회)이며, 늘리면 실패 시 시도 횟수가 늘어나요.
 * 대기 시간을 늘리면 재시도가 늦어지고, 횟수를 늘리면 중복 게시 가능성도 커질 수 있어요.
 * second_account는 두 번째 실행 파일의 세션·캡처 경로(단위: macro 기준 경로)와
 * 브라우저 업로드·자동 로그인 차단 플래그(문자열 "1": 활성화)예요.
 * auto_upload2.py와 같은 값이며, 경로를 바꾸면 사용하는 로그인 계정도 바뀔 수 있어요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const YOUTUBE_BATCH_CONFIG = {
  "input_file": "youtube_input.txt",
  "upload_directory": "youtube_upload",
  "video_suffix": ".mp4",
  "sections": ["[TITLE]", "[CONTENT]", "[TIME]"],
  "separator": "---",
  "time_format": "%Y-%m-%d %H:%M",
  "retry_delay_seconds": 20,
  "completion_wait_seconds": 0,
  "post_submit_wait_seconds": 10,
  "max_retries": 1,
  "second_account": {
    "session_directory": "sessions2",
    "screenshot_directory": "screenshot2",
    "force_browser_upload": "1",
    "disable_auto_login": "1"
  }
} as const;


/**
 * SNS 일괄 업로드 설정이에요. 경로는 macro 폴더 기준이며 바꾸면 입력·계정이 바뀌어요.
 * accounts의 키는 실행 계정 이름이고 값은 환경 변수별 경로·플래그(문자열)예요.
 * skip_hotkey.id는 프로세스 내 단축키 등록 ID, modifiers는 Ctrl+반복 방지 Win32 비트 플래그,
 * virtual_key는 D의 Win32 키 코드예요. 바꾸면 건너뛰기 단축키가 바뀌어요.
 * poll_seconds는 종료 요청 검사 간격(단위: 초)이며 줄이면 반응 속도와 검사 빈도가 늘어요.
 * minimum_media_count는 실행에 필요한 최소 미디어 수(단위: 개)이며 줄이면 단일 파일도 실행해요.
 * separator는 한 줄 전체가 일치할 때 게시물을 나누는 구분 문자열이에요.
 * sections는 허용하는 입력 태그와 메타데이터 필드 이름이며 바꾸면 입력 해석이 바뀌어요.
 * platforms는 기본 업로드 순서예요. disabled_platforms는 선택해도 건너뛰는 플랫폼이에요.
 * video_only_platforms는 사진을 건너뛰는 플랫폼이에요. 바꾸면 미디어 전송 대상이 바뀌어요.
 * Threads, Instagram, TikTok, 네이버 클립의 게시·예약 완료 확인에는 MACRO_POST_SUBMIT_CONFIG를 사용해요.
 * youtube_post_submit_wait_seconds는 YouTube 게시·예약 버튼을 누른 뒤 서버 처리 대기(단위: 초)예요.
 * 값을 늘리면 완료 화면을 확인하고 다음 영상을 시작하기까지 더 오래 걸려요.
 * youtube_interval_seconds는 파일 사이 추가 대기, youtube_completion_wait_seconds는 완료 모달 후 추가 대기(단위: 초)예요.
 * 두 값은 0으로 두며, 값을 늘리면 해당 단계에서 다음 작업이 늦어져요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const AUTO_BULK_UPLOAD_CONFIG = {
  "minimum_media_count": 2,
  "skip_hotkey": { "id": 2, "modifiers": 16386, "virtual_key": 68, "poll_seconds": 0.1 },
  "separator": "---",
  "sections": { "[TITLE]": "title", "[CONTENT]": "content", "[TAGS]": "tags", "[RATIO]": "ratio", "[TIME]": "time" },
  "platforms": ["naver", "instagram", "threads", "tiktok", "youtube"],
  "disabled_platforms": ["facebook"],
  "video_only_platforms": ["youtube", "naver"],
  "youtube_post_submit_wait_seconds": 10,
  "youtube_interval_seconds": 0,
  "youtube_completion_wait_seconds": 0,
  "accounts": {
    "first": { "MACRO_INPUT_FILE": "input_bulk1.txt", "MACRO_UPLOAD_DIR": "upload" },
    "second": {
      "MACRO_INPUT_FILE": "input_bulk2.txt",
      "MACRO_UPLOAD_DIR": "upload2",
      "MACRO_SESSION_DIR": "sessions2",
      "MACRO_SCREENSHOT_DIR": "screenshot2",
      "MACRO_FORCE_BROWSER_UPLOAD": "1",
      "MACRO_DISABLE_AUTO_LOGIN": "1"
    }
  }
} as const;

/**
 * profile_directory는 계정별 세션 경로 아래의 Chromium 프로필 폴더 이름이에요.
 * 바꾸면 YouTube 업로드와 재생목록 정리가 새 폴더를 열어 다시 로그인해야 할 수 있어요.
 * launch_args는 Chromium에 넘기는 시작 옵션 문자열 목록이에요. 바꾸면 브라우저의 시작 동작이 바뀌어요.
 * schedule_time_timeout_ms는 Studio 예약 시간 항목을 찾고 입력값이 반영되기를 기다리는 단계별 한도(ms)예요.
 * 값을 늘리면 느린 화면에서 선택을 더 오래 기다리고, 목록에 없는 시각을 직접 입력하기까지도 더 오래 걸려요.
 */
export const YOUTUBE_BROWSER_CONFIG = {
  "profile_directory": "browser_youtube",
  "schedule_time_timeout_ms": 1500,
  "launch_args": ["--disable-blink-features=AutomationControlled", "--start-maximized"]
} as const;

/**
 * studio_origin과 playlist_path_pattern, channel_playlists_path_pattern은 허용할 Studio 출처와
 * 개별 재생목록 동영상 탭·채널 재생목록 목록 경로(정규식)예요.
 * channel_playlist_link_pattern은 목록의 Studio 링크에서 재생목록 ID를 찾는 정규식이에요.
 * public_playlist_hosts는 목록에 공개 재생목록 주소가 있을 때 허용하는 YouTube 호스트 이름 목록이에요.
 * playlist_videos_path_template은 찾은 ID를 동영상 탭 경로로 바꾸는 형식 문자열이에요.
 * 바꾸면 입력할 수 있는 주소의 범위가 달라져요. login_host는 로그인을 기다릴 Google 호스트 이름이에요.
 * login_timeout_ms는 수동 로그인, ui_timeout_ms는 목록 표시·제거·페이지 이동 대기 한도예요(단위: ms).
 * 값을 늘리면 느린 접속을 더 오래 기다려요. poll_interval_ms는 화면 확인 간격(단위: ms)이며
 * 줄이면 변경을 빨리 감지하지만 브라우저 검사 횟수가 늘어요.
 * page_settle_ms는 페이지 이동과 영상 제거 후에 목록·범위·마지막 페이지 상태가 안정되기를 기다리는 시간(단위: ms)이에요.
 * 값을 늘리면 늦게 바뀌는 목록이나 페이지 버튼을 더 오래 기다려요.
 * removal_notice_clear_ms는 직전 제거 알림이 화면에서 사라지기를 기다리는 최대 시간(단위: ms)이에요.
 * 값을 늘리면 같은 영상이 즉시 채워지는 경우에도 이전 알림과 새 알림을 구분하기 쉬워져요.
 * playlist_item_id_attributes는 Studio 행이나 제목 링크에 있는 재생목록 항목 식별 속성 이름 목록이에요.
 * 값을 바꾸면 같은 영상의 여러 항목을 구분할 때 읽는 HTML 속성이 달라져요.
 * selectors는 영상 행·제목·채널 재생목록 링크·페이지 이동·행 메뉴·제거 항목을 찾는 CSS 선택자와,
 * 한국어·영어 화면 문구를 찾는 정규식이에요. Studio 화면이 바뀌면 여기에 맞춰 조정해요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const YOUTUBE_PLAYLIST_DEDUPE_CONFIG = {
  "studio_origin": "https://studio.youtube.com",
  "playlist_path_pattern": "/playlist/[A-Za-z0-9_-]+/videos/?",
  "channel_playlists_path_pattern": "/channel/[A-Za-z0-9_-]+/content/playlists/?",
  "channel_playlist_link_pattern": "/playlist/([A-Za-z0-9_-]+)(?:/(?:edit|videos|details|analytics|translations))?/?",
  "public_playlist_hosts": ["www.youtube.com", "youtube.com", "m.youtube.com"],
  "playlist_videos_path_template": "/playlist/{playlist_id}/videos",
  "login_host": "accounts.google.com",
  "login_timeout_ms": 180000,
  "ui_timeout_ms": 30000,
  "poll_interval_ms": 150,
  "page_settle_ms": 900,
  "removal_notice_clear_ms": 6000,
  "playlist_item_id_attributes": ["data-playlist-item-id", "playlist-item-id", "data-set-video-id", "set-video-id", "data-playlist-set-video-id", "playlist-set-video-id"],
  "selectors": {
    "row": "ytcp-playlist-video-row, ytcp-playlist-video-list-item, ytcp-playlist-video-list-row, ytcp-playlist-video-item, ytcp-video-playlist-row, ytcp-video-row, [role='row'], tr",
    "title": "#video-title, #video-title-link, a#title, .video-title",
    "video_link": "a[href*='/video/'], a[href*='/watch?'], a[href*='/shorts/'], a[href*='youtu.be/']",
    "channel_playlist_link": ":is(ytcp-playlist-row, ytcp-playlist-list-row, [role='row'], tr, ytcp-playlist-section, ytcp-playlist-list, ytcp-content-section, main, [role='main']) :is(a[href^='/playlist/'], a[href*='studio.youtube.com/playlist/'], a[href*='youtube.com/playlist?'][href*='list='])",
    "channel_empty_text": "^(?:No (?:matching )?playlists(?: found)?|There are no playlists|You (?:have no playlists|haven['’]t created any playlists(?: yet)?)|재생목록이 (?:없습니다|없어요)|재생목록 없음|(?:일치하는|아직 만든) 재생목록이 (?:없습니다|없어요))[.!]?$",
    "next": "#navigate-after, #navigate-after-button, #next-page, #next-page-button, ytcp-pagination #next-button, [rel='next']",
    "next_text": "^(?:(?:Go to |Navigate to )?(?:the )?next(?: page)?|다음(?: 페이지(?:로)?(?: 이동| 보기| 가기)?)?)(?:\\s*\\([^)]*\\))?$",
    "pagination": "ytcp-pagination, ytcp-paginator, #pagination, #page-info, #pagination-info, #page-range, [aria-label='Pagination'], [aria-label='페이지 탐색']",
    "pagination_loading": "ytcp-pagination[aria-busy='true'], main[aria-busy='true'], :is(ytcp-playlist-video-list, ytcp-playlist-list, ytcp-playlist-section)[aria-busy='true'], :is(ytcp-playlist-video-list, ytcp-playlist-list, ytcp-playlist-section) tp-yt-paper-spinner[active]",
    "menu": "#options-menu, #options-menu-button, #overflow-menu, #overflow-menu-button, #more-options, #action-menu-button, #menu-button, [aria-haspopup='menu']",
    "menu_text": "^(?:More(?: actions| options)?|Options|Actions|더\\s*보기|옵션|작업)\\s*$",
    "direct_remove": "^\\s*(?:(?:Remove|Delete) from (?:this |the )?playlist|(?:이 )?재생목록에서 (?:동영상 )?(?:제거|삭제)(?:하기)?)[\\s.…]*$",
    "menu_item": "[role='menuitem'], tp-yt-paper-item, ytcp-menu-service-item, yt-list-item-view-model",
    "remove_dialog": "[role='dialog'], tp-yt-paper-dialog[opened], ytcp-confirmation-dialog",
    "remove_dialog_text": "(?:\\b(?:remove|delete)\\b[\\s\\S]*?\\bfrom (?:this |the )?playlist\\b|재생목록에서[\\s\\S]*?(?:제거|삭제|제외))",
    "remove_confirm_button": "button, [role='button'], ytcp-button, tp-yt-paper-button",
    "confirm_text": "^(?:Remove(?: video)?|Delete(?: video)?|Confirm|제거(?:하기)?|삭제(?:하기)?|제외(?:하기)?|확인)$",
    "removal_notice": "ytcp-toast, tp-yt-paper-toast, [role='status'], [role='alert'], [aria-live='polite'], [aria-live='assertive']",
    "removal_notice_text": "(?:\\b(?:removed|deleted) from (?:this |the )?playlist\\b|^\\s*(?:Video removed|동영상(?:을|이)?\\s*(?:삭제|제거)(?:됨|했어요|했습니다|되었어요|되었습니다))[\\s.!]*(?:Undo|실행\\s*취소)?\\s*$|재생목록에서[\\s\\S]*?(?:(?:삭제|제거|제외)\\s*(?:했|됐|됨|되었)|뺐어요))",
    "empty_text": "^(?:No videos(?: in (?:this|the) playlist)?|This playlist (?:is empty|has no videos)|재생목록에 동영상이 없어요|(?:이 )?재생목록에 동영상이 없습니다|동영상이 (?:없습니다|없어요))[.!]?$"
  }
} as const;

/**
 * change_thumnail1.py와 change_thumnail2.py에서 재생목록 영상의 썸네일을 가장 왼쪽 프레임으로 바꿀 때 쓰는 설정이에요.
 * - video_edit_path_template: 영상 ID를 YouTube Studio 세부정보 편집 경로로 바꾸는 형식 문자열이에요.
 * - ui_timeout_ms: 세부정보 화면과 프레임 선택 대화상자 요소를 기다리는 최대 시간(단위: ms)이에요. 늘리면 느린 화면을 더 오래 기다려요.
 * - save_timeout_ms: 저장 요청이 끝날 때까지 기다리는 최대 시간(단위: ms)이에요. 늘리면 느린 저장 응답을 더 오래 기다려요.
 * - poll_interval_ms: 화면 상태 변화(대화상자·저장 완료 등)를 확인하는 간격(단위: ms)이에요. 줄이면 반응이 빨라지지만 검사 횟수가 늘어요.
 * - frame_settle_ms: 프레임 선택 대화상자가 열린 뒤 썸네일 후보 목록이 안정되기를 기다리는 시간(단위: ms)이에요.
 * - after_frame_click_ms: 가장 왼쪽 프레임을 클릭한 뒤 완료 버튼이 활성화되기를 기다리는 시간(단위: ms)이에요.
 * - after_done_wait_ms: 완료 버튼을 누른 뒤 저장 버튼이 활성화되기를 기다리는 시간(단위: ms)이에요.
 * - after_done_delay_ms: 완료 버튼을 눌러 창이 닫힌 뒤 저장 전에 추가로 기다리는 시간(단위: ms)이에요.
 * - save_settle_ms: 저장 버튼을 누른 뒤 완료 판정 전에 기다리는 최소 안정 시간(단위: ms)이에요.
 * - after_save_delay_ms: 저장을 마친 뒤 다음 영상으로 이동하기 전에 추가로 기다리는 시간(단위: ms)이에요.
 * - frame_min_width_px, frame_min_height_px: 대화상자 안에서 썸네일 후보로 인정할 최소 너비·높이(단위: px)예요.
 * - frame_max_dialog_ratio: 썸네일 후보가 대화상자 전체 너비·높이 대비 차지할 수 있는 최대 비율(0.0~1.0)이에요.
 * - frame_dedupe_px: 같은 위치로 묶어 중복 제거할 썸네일 후보 좌표 오차(단위: px)예요.
 * - selectors: 세부정보 화면의 '동영상에서 선택', 프레임 선택 대화상자, 완료/취소/저장 버튼과 알림 문구를 찾는 CSS 선택자 및 정규식이에요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const YOUTUBE_THUMBNAIL_CONFIG = {
  "video_edit_path_template": "/video/{video_id}/edit",
  "ui_timeout_ms": 30000,
  "save_timeout_ms": 30000,
  "poll_interval_ms": 150,
  "frame_settle_ms": 700,
  "after_frame_click_ms": 1200,
  "after_done_wait_ms": 1500,
  "after_done_delay_ms": 3000,
  "save_settle_ms": 600,
  "after_save_delay_ms": 10000,
  "frame_min_width_px": 60,
  "frame_min_height_px": 40,
  "frame_max_dialog_ratio": 0.7,
  "frame_dedupe_px": 12,
  "selectors": {
    "select_from_video_text": "^(?:동영상에서\\s*선택|Select\\s+from\\s+(?:your\\s+)?video)$",
    "select_from_video_container": "ytcp-thumbnails-compact-editor, ytcp-thumbnail-editor, ytcp-thumbnail-uploader, #thumbnail-section, ytcp-video-metadata-editor-basics",
    "frame_dialog": "[role='dialog'], tp-yt-paper-dialog[opened], ytcp-dialog[opened], ytcp-dialog",
    "frame_dialog_text": "(?:동영상에서\\s*프레임\\s*선택|Select\\s+(?:a\\s+)?frame\\s+from\\s+(?:your\\s+)?video|Pick\\s+(?:a\\s+)?frame)",
    "interactive_frame_selector": "[role='radio'], [role='option'], ytcp-thumbnail-picker-item, button, [role='button'], ytcp-still-cell, [tabindex]",
    "dialog_button": "button, [role='button'], ytcp-button, tp-yt-paper-button",
    "done_text": "^(?:완료|Done)$",
    "cancel_text": "^(?:취소|Cancel)$",
    "save_button": "ytcp-button#save, #save",
    "save_text": "^(?:저장|Save)$",
    "save_toast": "ytcp-toast, tp-yt-paper-toast, [role='status'], [role='alert'], [aria-live='polite'], [aria-live='assertive']",
    "save_toast_text": "(?:변경\\s*사항이?\\s*저장|저장됨|저장했어요|Changes\\s+saved|\\bSaved\\b)"
  }
} as const;

/**
 * macro/capture_thumnail/make_capture.py에서 MP4의 특정 시점 프레임을 이미지로 저장할 때 쓰는 설정이에요.
 * - target_dir: 원본 MP4 파일을 읽는 하위 폴더 이름이에요. make_capture.py가 있는 폴더를 기준으로 해요.
 * - result_dir: 캡처한 이미지를 저장하는 하위 폴더 이름이에요. 폴더가 없으면 실행할 때 자동으로 만들어요.
 * - default_time: --time 옵션을 생략했을 때 캡처할 기본 시점(형식: HH:MM:SS)이에요. 바꾸면 기본 캡처 시점이 함께 바뀌어요.
 * - output_extension: 저장할 이미지 확장자예요. png는 화질 손실 없이 저장해요.
 * - video_extensions: target_dir에서 처리할 동영상 확장자 목록이에요. 소문자로 비교해 대소문자를 구분하지 않아요.
 * Python에서도 읽으므로 객체 내부는 주석과 후행 쉼표 없이 JSON 문법을 유지해요.
 */
export const CAPTURE_THUMBNAIL_CONFIG = {
  "target_dir": "target",
  "result_dir": "result",
  "default_time": "00:00:00",
  "output_extension": ".png",
  "video_extensions": [".mp4"]
} as const;
