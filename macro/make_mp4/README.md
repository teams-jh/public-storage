# MP3와 이미지로 영상 만들기

만들 영상에 맞는 스크립트를 실행해요.

- `make_mp4.py`: `merge_1hour` 폴더의 MP3·이미지로 가사 없는 `result/이름.mp4`를 만들어요. 기본으로 1시간을 넘도록 재생하고, `--option`으로 재생 횟수를 지정할 수 있어요.
- `make_k_pop.py`: `k_pop` 폴더의 MP3·이미지로 한영 가사 영상과 1시간 반복 영상을 만들어요. 결과는 `result/k_pop`에 저장해요.
- `make_k_pop_color.py`: `k_pop_color` 폴더의 MP3·가사 JSON과 `k_pop_color/images`의 멤버 사진으로 16:9 멤버별 컬러 코디드 가사 영상을 만들어요. 결과는 `result/k_pop_color`에 저장해요.
- `make_eng_pop_color.py`: `eng_pop_color` 폴더의 MP3·가사 JSON과 `eng_pop_color/images`의 멤버 사진으로 `en` → `pron` → `ko` 순서의 16:9 멤버별 컬러 코디드 가사 영상을 만들어요. 결과는 `result/eng_pop_color`에 저장해요.
- `make_eng_pop.py`: `eng_pop` 폴더의 MP3·이미지로 영어 또는 일본어 가사와 한글 번역을 넣어요. 결과는 `result/eng_pop`에 저장해요.
- `make_dreamcore.py`는 `dreamcore` 폴더의 사진과 MP3로 드림코어 영상을 만들어요. 결과는 `result/dreacore`에 저장해요.

`make_k_pop.py`와 `make_eng_pop.py`로 새로 만드는 영상은 합치기 영상과 같은 방식으로 곡 전체의 음량을 측정해 맞춰요. 곡 안의 강약은 유지하고, 목표 음량은 -16 LUFS, 오디오 인코딩 전 피크 상한은 -2 dBTP예요. 피크가 큰 곡은 목표 음량보다 작게 들릴 수 있어요. 두 값은 `src/constants/global_constants.ts`의 `MAKE_POP_MERGE_TARGET_LOUDNESS_LUFS`, `MAKE_POP_MERGE_MAX_TRUE_PEAK_DBTP`에서 함께 조절해요. 반복 영상도 보정한 한 곡 영상을 사용해요.

기존 영상까지 음량을 맞추려면 `python .\make_k_pop.py --force` 또는 `python .\make_eng_pop.py --force`로 한 곡과 반복 영상을 다시 만들어 주세요. 옵션 2만 실행할 때 이미 한 곡 영상이 있으면 그 영상의 음량을 그대로 사용해요. 가사 JSON만 준비할 때는 음량을 보정하지 않아요.

## 멤버별 컬러 코디드 가사 영상 만들기

`macro/make_mp4/k_pop_color` 폴더에 `[앨범명] 곡이름.mp3`와 같은 이름의 `.lyrics.json`(또는 `.json`)을 넣고, `k_pop_color/images/앨범명` 폴더에 JSON의 `members` 이름과 같은 PNG(또는 JPG/WebP) 멤버 사진을 넣어요. 실행 시작 시 모든 곡의 `[앨범명]`과 `images/앨범명` 폴더·멤버 사진을 먼저 검사해 하나라도 없으면 영상을 만들지 않고 바로 중단해요. `make_mp4` 폴더에서 아래처럼 실행해요.

```powershell
python .\make_k_pop_color.py              # 한 곡 16:9 컬러 코디드 MP4를 만들어요
python .\make_k_pop_color.py --dry-run    # 연결된 곡과 멤버별 배정 색상만 확인해요
python .\make_k_pop_color.py --force      # 이미 만든 MP4를 다시 만들어요
python .\make_k_pop_color.py --seed 1234  # 멤버 색상 랜덤 시드를 직접 지정해요
python .\make_k_pop_color.py 2            # 1시간 반복 영상을 만들어요
```

- 1920×1080 16:9 가로 화면을 위아래 절반으로 나눠 위에는 멤버 사진과 한글·영어 이름(`한글 - 영어` 형식), 아래에는 `ko` → `rom` → `en` 가사를 표시해요. `ko`와 `en`이 같은 구간은 한 줄만 표시해요. 영어 곡용 `make_eng_pop_color.py`는 `eng_pop_color` 폴더에서 `en` → `pron` → `ko` 순서로 표시하고 결과를 `result/eng_pop_color`에 저장해요(`MAKE_ENG_POP_COLOR_LYRICS_CONFIG`).
- 최초 가사가 시작되기 전 인트로 구간에는 파일명에서 `[앨범명]` 등을 제외한 노래 제목과 `COLOR CODED LYRICS` 문구를 2색 그라데이션과 입체 그림자로 표시해요. 제목 글꼴은 `title_fonts/en`(영문)과 `title_fonts/ko`(한글) 폴더 안의 폰트 중 곡별 랜덤 시드로 골라 적용해요(가사·멤버 이름 폰트는 고정 유지).
- 곡마다 고유 랜덤 시드로 멤버별 고유 색상(검은색 제외)을 배정해요. 노래하는 멤버 사진은 컬러와 테두리로 강조하고, 쉬는 멤버는 흑백으로 처리해요.
- 단독 파트는 해당 멤버 색상으로 가사를 표시하고, 2명 이상이 함께 부르거나 `all` 구간은 가사를 검은색으로 표시해요. `all` 구간에서는 모든 멤버 사진이 컬러로 나와요.
- 오른쪽 아래에 `public/sign/sign-blood-eng1.png` 싸인을 함께 넣어요(`--sign`으로 다른 이미지 지정 가능).
- 결과는 `result/k_pop_color/곡이름.mp4`에 저장해요. 해상도·여백·색상 범위·대기 전환 간격은 [global_constants.ts](../../src/constants/global_constants.ts)의 `MAKE_K_POP_COLOR_LYRICS_CONFIG`에서 조절해요.

## 드림코어 영상 만들기

Python 3.10 이상을 사용해요. 사진과 음원을 기본 폴더에 넣고 `macro/make_mp4`에서 아래 명령을 실행하면 모든 곡을 한 번에 처리해요.

```powershell
python -m pip install numpy Pillow opencv-python imageio-ffmpeg
python .\make_dreamcore.py
```

- `dreamcore/images`에 16:9 사진을 넣어 주세요. PNG, JPG, JPEG, WebP를 지원해요. 파일명 순서로 보여 주므로, 원하는 순서가 있으면 `01-오아시스.png`처럼 번호를 앞에 붙여 주세요.
- `dreamcore/mp3`에 MP3를 넣어 주세요. 곡마다 같은 사진 목록을 사용해 `result/dreacore/곡이름.mp4`를 만들어요. 같은 이름의 영상이 있으면 새 영상이 완성된 뒤 교체해요. 기존 파일이 열려 있어 교체할 수 없으면 같은 폴더에 새 이름으로 저장해요.
- 수면 효과를 쓰려면 `dreamcore/masks`에 `01-오아시스.png`처럼 원본과 확장자 앞 이름이 같은 PNG 마스크를 넣어 주세요. 원본과 같은 비율로 만들고 물은 흰색, 튜브와 나무 등 나머지 영역은 검은색이나 투명으로 칠해 주세요.

아래처럼 사진 폴더, 한 곡의 MP3, 출력 파일, 수면 마스크 폴더를 직접 지정할 수도 있어요. 여러 곡을 처리하려면 `--mp3`에 폴더를 넣고 `--output`에 저장할 폴더를 지정해 주세요.

```powershell
python .\make_dreamcore.py --images .\dreamcore\images --mp3 '.\dreamcore\mp3\Desert Oasis Loop.mp3' --output '.\result\dreacore\Oasis.mp4' --masks .\dreamcore\masks
```

1920×1080, 30fps, H.264와 AAC로 저장해요. 3분짜리 곡에 사진 10장을 넣으면 전환을 포함해 약 18초 간격으로 장면이 바뀌어요. 마지막 장면은 첫 사진으로 이어지고, 오디오는 원본 재생 길이로 AAC 인코딩해요. 확대율, 필름 질감, 수면 효과와 디졸브 시간은 [global_constants.ts](../../src/constants/global_constants.ts)의 `MAKE_DREAMCORE_CONFIG`에서 조절해요.

VHS 질감을 위해 사진을 가로 960픽셀로 줄였다가 1080p로 부드럽게 확대해요. 밝은 반사광에는 은은하게 빛이 번지고, 어두운 곳에서는 흑백 노이즈가 조금 더 보여요. 가끔 얇은 가로 띠 안의 화면만 2~4프레임 동안 좌우로 1~3픽셀 움직여요.

## 여러 곡을 이어 붙이고 반복하기

`k_pop_merge` 또는 `eng_pop_merge` 아래에 묶음마다 하위 폴더를 만들고, 곡별로 이름이 같은 MP3와 PNG 또는 JPG를 넣어요. 각 하위 폴더에서 파일명 순서대로 곡을 이어 붙여요. 예를 들어 솔지 → 장혜리 → 최유리 순서라면, 이 세 곡 순서를 한 묶음으로 반복해요. 곡이 바뀌면 해당 이미지와 가사가 표시돼요.

```powershell
python .\make_k_pop_merge.py             # 음원 옆에 없는 가사 JSON만 만들어요
python .\make_k_pop_merge.py --merge     # 기존 가사 JSON으로 1시간 이상 재생되는 영상을 만들어요
python .\make_k_pop_merge.py --merge 2   # 곡 묶음을 2회 반복해요
python .\make_eng_pop_merge.py --merge   # 영어 또는 일본어 가사와 한글 번역으로 영상을 만들어요
```

두 스크립트의 옵션은 같아요. `--merge`로 영상을 만들려면 묶음의 모든 곡에 이미지와 가사 JSON이 있어야 해요. 곡 사이에 무음을 추가하지 않아요. 이미지 크기가 다르면 첫 곡의 이미지 크기에 맞춰 비율을 유지하고 남는 공간을 검게 채워요.

곡을 준비할 때 음원·가사 JSON·배경 이미지의 전체 경로를 보여줘요. 오류가 나면 같은 경로와 원인을 함께 표시해요.

가사 목록이 빈 JSON(`"cues": []` 또는 `[]`)은 `instrumental` 표시가 없어도 음원 전체에 배경 이미지만 표시하고 다음 곡으로 이어져요. 빈 가사 파일의 경로는 로그에 남겨요. 원본 해시는 계속 확인하며, 깨진 JSON이나 일부 문장·번역만 빈 가사는 오류를 알려줘요.

횟수 없이 `--merge`를 쓰면 하위 폴더마다 1시간 이상을 채우는 최소 횟수만큼 곡 묶음을 반복해요. 한 묶음이 20분이면 3회, 1시간 이상이면 1회 재생해요. 최소 재생 시간은 `MAKE_POP_MERGE_MIN_DURATION_SECONDS`에서 조절해요.

하위 폴더별 결과는 `result/k_pop_merge/폴더이름.mp4` 또는 `result/eng_pop_merge/폴더이름.mp4`에 저장해요. 같은 폴더의 영상을 다시 만들면 새 영상이 완성된 뒤 기존 파일을 교체해요.

## 한국어·영어·일본어 곡을 한 영상으로 만들기

`total_merge` 폴더에 곡별로 이름이 같은 MP3, PNG 또는 JPG, `.lyrics.json`을 넣어요. 파일명 순서대로 이어 붙여 `result/total_merge/total_merge.mp4`에 저장해요. 한국어 곡은 한국어·영어, 영어 곡은 영어·한국어, 일본어 곡은 일본어·한국어 순서로 가사를 표시해요. 가사 JSON의 `source_language`로 원문 언어를 고르고, 일본어 원문은 `ja`에서 읽어요. `source_language`가 없으면 한국어 원문으로 처리해요.

```powershell
python .\make_total_merge.py --merge --dry-run  # 곡 순서와 반복 횟수를 확인해요
python .\make_total_merge.py --merge             # 곡 묶음을 1시간 이상 반복해요
python .\make_total_merge.py --merge 1           # 곡 묶음을 한 번 이어 붙여요
python .\make_total_merge.py --timestamp        # 첫 재생의 곡별 시작 시각을 저장해요
```

가사 JSON이 없는 곡은 `--source-language ko`, `--source-language en`, `--source-language ja` 중 하나를 골라 실행해요. 이 옵션은 한 번 실행할 때 새로 만드는 가사 JSON에 적용돼요. 같은 언어의 곡만 모아 `--folder`로 지정할 수 있어요. 일본어 곡은 기본 설정에서 일본어 원문용 폰트와 한글 번역용 폰트를 각각 사용해요. `--font`로 직접 지정하면 한글과 일본어를 모두 지원하는 폰트를 사용해 주세요.

## 영어 음악 만들기

`macro/make_mp4/eng_pop`에 이름이 같은 MP3와 PNG/JPG를 넣어요. `make_mp4` 폴더에서 아래처럼 실행해요.

```powershell
python .\make_eng_pop.py      # 한 곡 + 1시간을 넘기는 반복 영상
python .\make_eng_pop.py 1    # 한 곡 영상만
python .\make_eng_pop.py 2    # 반복 영상만
python .\make_eng_pop.py 3    # 없는 가사 JSON만
```

영어 음성을 인식하고 한글로 번역해요. 영어를 위에, 한글을 영어 크기의 85%로 아래에 표시해요. 이전·현재·다음 최대 3개 가사, 주변 가사 불투명도 0.25, 줄바꿈 없이 글자 축소, 다음 발화 시작 시 전환, 곡 사이 3초 무음, 기본 글꼴은 한국어 음악과 같아요. 미리보기 PNG는 만들지 않아요.

기본 실행은 `result/eng_pop/곡이름.mp4`와 `result/eng_pop/곡이름_1hour.mp4`를 만들어요. 가사 JSON은 음원 옆의 `eng_pop/곡이름.lyrics.json`에 `en`(원문), `ko`(번역), `start`, `end`로 저장해요. `--offline`, `--force`, `--prepare-only`, `--dry-run`, `--folder`, `--font`, `--rect`, `--translation-backend` 등 나머지 옵션도 같아요.

`make_eng_pop.py`와 `make_eng_pop_merge.py`에 일본어 가사 JSON을 넣으면 일본어(`ja`)를 위에, 한국어(`ko`)를 아래에 표시해요. `display_languages`에서 두 언어의 순서가 달라도 화면에는 일본어부터 나와요. 일본어는 전용 글꼴로 표시해요. `--font`로 직접 지정하는 경우 한글과 일본어를 모두 지원하는 글꼴을 사용해 주세요.

음성 인식 모델은 기존 캐시를 재사용해요. 영어→한글 번역에는 [facebook/nllb-200-distilled-600M](https://huggingface.co/facebook/nllb-200-distilled-600M)을 사용하며 첫 실행에는 별도로 내려받아 캐시에 보관해요. `MAKE_ENG_POP_LYRICS_CONFIG`에서 입력·출력 폴더와 언어·번역 모델을 관리하고 나머지 모양과 반복 설정은 `MAKE_K_POP_LYRICS_CONFIG`를 공유해요.

`macro/make_mp4/merge_1hour` 폴더를 만들고 이름이 같은 MP3와 PNG/JPG를 넣어요. 폴더 바로 아래 파일만 처리하고, 결과는 `macro/make_mp4/result/이름.mp4`에 저장해요. 입력 폴더는 `src/constants/global_constants.ts`의 `MAKE_MP4_INPUT_FOLDER`에서 조절해요.

기본 실행은 1시간을 넘도록 재생해요. 재생 횟수를 직접 정하려면 `--option` 뒤에 1 이상의 정수를 넣어 주세요.

```powershell
python -m pip install imageio-ffmpeg
python macro/make_mp4/make_mp4.py
python macro/make_mp4/make_mp4.py --option 1
```

파일 연결과 재생 횟수만 확인하려면 `--dry-run`을 붙여 주세요. 같은 이름의 MP4가 결과 폴더에 있으면 건너뛰어요. 기존 영상의 FPS는 `MAKE_MP4_VIDEO_FPS`, 가사 영상의 FPS는 `MAKE_K_POP_VIDEO_FPS`로 따로 관리해요.

# 한글·영어 가사가 나오는 MP4 만들기

`macro/make_mp4/k_pop` 폴더에 이름이 같은 `이름.mp3`와 `이름.png` 또는 `이름.jpg`를 넣고 실행해요. `make_k_pop.py`와 폰트 파일은 `make_mp4` 폴더에 그대로 둬요.
오른쪽 빈 공간에 한글 가사와 영어 번역이 함께 나오고 음원 시간에 따라 문장이 바뀌어요. 첫 가사의 음성이 시작되기 전에는 원본 이미지만 보여요. 가사는 발화가 끝나도 유지하고 다음 가사의 음성이 시작될 때 교체해요. 마지막 가사는 곡이 끝날 때까지 유지해요. 가사는 영상에 직접 넣으므로 자막을 따로 켜지 않아도 돼요.

```powershell
python -m pip install -r macro/make_mp4/requirements.txt
python macro/make_mp4/make_k_pop.py
```

프로젝트 루트에서 실행하는 예시예요. Python 3.11 이상과 한글 폰트가 필요해요. 기본 폰트는 같은 폴더의 `Cafe24DongdongRegular.ttf`이며 한글·영어 모두 획을 확장해 굵게 표시해요. 이 파일이 없으면 Windows에서는 맑은 고딕을 찾아요. `make_k_pop.py`는 옵션이 없으면 한 곡 영상과 그 결과를 1시간 반복한 영상을 모두 만들어요. 결과는 `make_mp4/result/k_pop`에 저장해요.

첫 실행에는 Whisper 모델을 내려받아 CPU에서 한글 가사를 인식해요. 기본 모델 `large-v3`는 용량이 크고 처리 시간이 길어요. `--model small`로 작은 모델을 선택하거나 CUDA 환경에서 `--device cuda --compute-type float16`을 사용할 수 있어요.

음성 인식·번역 모델은 한 번 내려받으면 Hugging Face의 디스크 캐시에 계속 남아요. Windows 기본 위치는 `%USERPROFILE%/.cache/huggingface/hub`이며 `HF_HOME` 등의 환경 설정에 따라 달라질 수 있어요. 캐시가 있으면 인터넷에 접속하지 않고 먼저 불러오며, 파일이 없을 때만 다운로드를 안내해요. 모델을 메모리에 불러오는 시간은 실행할 때마다 필요해요. 한 번 실행하는 동안에는 곡 사이에도 모델을 재사용해요. 캐시를 지우거나 다른 모델을 선택하면 필요한 파일을 다시 내려받아요.

음성 인식용 음원은 FFmpeg로 모노 파형으로 변환해서 Whisper에 전달해요. `faster-whisper 1.2.1`과 `PyAV 19` 조합에서 생기는 `metadata_errors` 오류를 피하므로 PyAV를 내릴 필요는 없어요. 영상에 넣는 원래 음원의 채널과 음질 설정은 그대로 사용해요.

영어는 기본으로 PC에서 `Helsinki-NLP/opus-mt-ko-en` 모델로 번역해요. 첫 실행에는 번역 모델을 내려받으므로 인터넷 연결이 필요해요. 이후 번역은 로컬에서 처리하며 가사는 외부로 보내지 않아요. 완료한 문장은 저장하므로 다시 실행하면 빈 영어 문장부터 이어서 번역해요. 한글 인식 결과가 있으면 음성 인식도 다시 하지 않아요.

기존 환경에서 번역 패키지가 빠졌다면 `python -m pip install -r macro/make_mp4/requirements.txt`로 설치해 주세요. 로컬 번역 모델은 프로그램 실행 중 한 번 준비하고 곡 사이에도 재사용해요.

Google 번역을 선택하려면 `--translation-backend google`을 붙여요. 이 경우 **가사 문장을 Google 번역으로 전송해요.** 요청 제한(429), 네트워크 오류, 응답 시간 초과가 발생하면 실제 원인을 표시해요. 요청 제한 때문에 실행되지 않으면 옵션을 빼거나 `--translation-backend local`로 실행해 주세요.

노래는 반주·발음·코러스 때문에 가사와 시간이 틀릴 수 있어요. 게시 전 가사 JSON과 실제 재생을 확인해 주세요. 단어마다 색이 채워지는 효과가 아니라 구간별 한영 가사 교체 방식이에요.

## 생성 옵션

`make_mp4` 폴더에서 아래처럼 실행해요.

```powershell
python .\make_k_pop.py      # 한 곡 + 1시간 반복 모두 만들어요
python .\make_k_pop.py 1    # 한 곡 영상만 만들어요
python .\make_k_pop.py 2    # 1시간 반복 영상만 만들어요
python .\make_k_pop.py 3    # 없는 가사 JSON만 만들어요
```

`--option 1`, `--option 2`, `--option 3`도 같은 동작이에요. 기존 `--single-pass`는 옵션 1, `--repeat-hour`는 옵션 2와 같아요. 숫자와 이름 옵션을 함께 넣으면 한 가지만 선택해 달라는 메시지가 나와요.

`make_k_pop.py`와 `make_eng_pop.py`는 MP3 옆에 `곡이름.lyrics.json`이 없으면 이미지와 음원으로 가사 없는 MP4를 만들어요. 기본 실행, 옵션 1·2, `--offline`에서 모두 같은 방식으로 동작해요. 가사 JSON을 만들려면 옵션 3이나 `--prepare-only`를 사용해 주세요.

옵션 3은 MP3 옆에 `곡이름.lyrics.json`만 만들어요. 원문·번역·시각을 함께 저장하며 이미지나 폰트는 필요하지 않아요. MP4와 미리보기, 결과 폴더는 만들지 않아요. **이미 JSON이 있으면 내용을 읽거나 수정하지 않고 건너뛰며 `--force`를 붙여도 그대로 둬요.** 미완성 JSON도 건너뛰어요. 기존 JSON의 빈 번역을 이어 채우려면 `--prepare-only`를 사용해 주세요.

한 곡과 반복 영상은 파일별로 존재 여부를 확인해요. 한 곡 영상만 있으면 기본 실행에서 반복 영상만 추가로 만들어요. 반복 영상만 새로 만들 때 한 곡 영상이나 가사 JSON이 없으면 반복에 쓸 한 곡 영상을 임시로 만들어요. `--force`는 선택한 결과물을 다시 만들어요. 반복 영상은 무음을 붙인 한 곡 구간을 한 번 인코딩한 뒤 이어 붙여요.

## 가사 확인과 수정

먼저 가사 JSON만 준비할 수 있어요.

```powershell
python macro/make_mp4/make_k_pop.py --prepare-only
```

- `k_pop/이름.lyrics.json`: 음원 옆에 저장하는 한영 가사와 시작·종료 시각이에요.
- `result/k_pop/이름.mp4`: 한 곡 길이의 가사 영상이에요.
- `result/k_pop/이름_1hour.mp4`: 곡 전체를 반복해 **1시간을 초과**하는 영상이에요. 곡 사이에는 **3초 무음**을 넣고 마지막 화면을 유지해요. 첫 곡 앞과 마지막 곡 뒤에는 무음을 붙이지 않아요. 한 곡 영상에는 무음을 넣지 않아요. 무음을 포함해 반복 횟수를 계산하며 마지막 곡을 중간에 자르지 않아요. 예를 들어 3분 곡은 20회와 무음 19개를 이어 약 60분 57초가 돼요. 한 곡이 정확히 1시간이어도 2회 반복해요.

이전에 만든 1시간 영상도 새 방식으로 다시 만들려면 `python .\make_k_pop.py 2 --force`를 실행해 주세요.

JSON을 수정하고 다시 실행하면 수정한 가사를 사용해요. `start`, `end`는 **곡 시작 기준 초**이고 오름차순으로 겹치지 않아야 해요. `start`는 가사가 표시되는 시각이에요. `end`는 발화 종료 시각으로 보관하고, 화면에서는 다음 가사의 `start`까지 이전 가사를 유지해요. 전환이 빠르거나 늦으면 다음 가사의 `start`를 음성이 시작되는 시각으로 수정해 주세요. 한글·영어 모두 줄바꿈하지 않고 한 줄에 들어갈 때까지 글자를 줄여요. 원문에 있는 줄바꿈도 공백으로 합쳐요. 최소 크기로도 들어가지 않으면 구간을 나눠 달라는 메시지가 나와요.

직접 아래 형식의 `이름.lyrics.json`을 만들 수도 있어요. 예시는 실제 곡 가사가 아니에요.

```json
{
  "cues": [
    {"start": 3.2, "end": 6.5, "ko": "오늘도 함께 걸어요", "rom": "Oneuldo hamkke georeoyo", "en": "Let's walk together today"},
    {"start": 8.0, "end": 11.4, "ko": "햇살을 따라가요", "en": "Follow the sunlight"},
    {"start": 12.0, "end": 14.2, "ko": "Yeah, we go up", "en": "Yeah, we go up"}
  ]
}
```

`make_k_pop.py`에서는 구간에 `"rom"`이 채워져 있으면 `ko` → `rom` → `en` 순서로 세 줄을 표시해요. `"rom"`이 없거나 비어 있으면 기존처럼 `ko` → `en` 두 줄을 표시해요. 영어만 부르는 구간처럼 `ko`와 `en` 문장이 같으면 `"rom"` 유무와 상관없이 `ko` 한 줄만 표시해요.

한영 가사가 모두 있는 JSON에 `--offline`을 사용하면 모델 다운로드·인식·외부 번역 없이 만들어요. `source_language`는 실제 음원의 원문 언어예요. 스페인어 곡이라면 `es`를 유지하고 `en`·`ko`에 번역을 넣어요. 설정과 원문 언어가 달라도 두 언어가 모두 채워져 있으면 저장된 가사를 그대로 표시해요. 이 경우 빈 번역은 자동으로 채우지 않으므로 JSON에서 먼저 보완해 주세요. 자동 생성 JSON에는 원본 음원 SHA-256이 있어 음원을 교체하면 알려줘요. 새로 인식하려면 기존 JSON을 다른 이름으로 보관해 주세요. `--force`는 MP4만 다시 만들고 가사 JSON은 유지해요.

```powershell
python macro/make_mp4/make_k_pop.py --single-pass --offline --force
```

## 가사 위치와 글꼴

한글·영어 가사는 기본으로 Noto Sans KR Bold(700)를 써요. 카페24 동동체로 바꾸려면 [global_constants.ts](../../src/constants/global_constants.ts)의 `MAKE_MP4_LYRICS_FONT` 값을 `"cafe24_dongdong"`으로 바꿔 주세요. Noto Sans KR Bold로 돌아가려면 `"noto_sans_kr_bold"`를 넣어 주세요. [Noto Sans KR 원본](https://github.com/notofonts/noto-cjk/blob/main/Sans/SubsetOTF/KR/NotoSansKR-Bold.otf) · [글꼴 라이선스](NotoSansKR-OFL.txt)

현재 가사의 강조 띠는 원본 사진 위에 사진에서 뽑은 색을 입혀요. 가사 영역의 나머지 부분에는 반투명 검은 배경이 깔리고, 가사는 테두리 없는 흰색 글자로 표시해요. 검은 배경과 강조 띠의 불투명도는 `MAKE_K_POP_LYRICS_CONFIG`의 `panel_opacity`와 `highlight_opacity`에서 조절해요.

긴 문장의 글자 크기는 가사와 언어별로 따로 줄여요. A·B·C 중 B만 길다면 B의 긴 줄만 작아지고 A·C와 B의 다른 언어는 원래 크기를 유지해요. 원문과 번역의 기본 크기 비율은 유지하되, 너비를 넘는 줄에만 축소를 적용해요.

현재 가사는 가운데에 선명하게 표시하고, 위에는 이전 가사, 아래에는 다음 가사를 함께 보여요. 한글·영어 한 쌍을 한 가사로 봤을 때 최대 3개이며 이전·다음 가사의 불투명도는 0.25로 흐리게 표시해요. 첫 가사에서는 현재·다음, 마지막에서는 이전·현재만 보여요. 영어 크기는 한글의 85%로 줄였어요. 긴 문장이 있으면 세 묶음이 영역 안에 들어가도록 글자 크기를 줄여 한글·영어 각각 한 줄로 표시해요. 다음 발화가 시작되면 표시하는 가사 묶음도 한 칸씩 바뀌어요.

`--rect`는 가사 영역의 `왼쪽,위쪽,너비,높이`를 이미지 전체에 대한 0~1 비율로 지정해요. 기본값은 이 폴더 이미지의 오른쪽 빈 공간에 맞췄어요. 패널은 가사 영역의 상하좌우로 이미지 높이의 1.8%만큼 넓어져요. 여백은 `panel_padding_ratio`에서 조절해요.

```powershell
python macro/make_mp4/make_k_pop.py --single-pass --rect 0.42,0.16,0.54,0.68 --font C:/Windows/Fonts/malgun.ttf
```

`--folder`로 다른 입력 폴더를 지정할 수 있어요. 결과 폴더는 `make_mp4/result/k_pop`을 사용해요. 입력 폴더의 바로 아래 파일만 처리하고 하위 폴더는 검색하지 않아요.

파일 연결과 만들 결과물만 확인하려면 다음처럼 실행해요. 다운로드·번역·파일 저장은 하지 않아요.

```powershell
python macro/make_mp4/make_k_pop.py --dry-run
```

이름이 맞지 않는 파일은 건너뛰어요. 대소문자는 구분하지 않고 같은 이름의 PNG와 JPG가 모두 있으면 PNG를 사용해요. 기존 MP4는 `--force`가 없으면 건너뛰어요. 만들던 중 오류가 나도 기존 완성 MP4는 유지하고 다음 곡을 처리해요.

영상 길이와 인코딩 설정, 가사 위치·색상·크기·모델 기본값은 `src/constants/global_constants.ts`의 `MAKE_K_POP_` 상수 (음질은 공용 `MAKE_MP4_` 상수)에서 조절해요. 가사 설정 객체는 Python이 JSON으로 읽으므로 큰따옴표와 JSON 문법을 유지해 주세요.

구현 참고: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [deep-translator](https://github.com/nidhaloff/deep-translator), [FFmpeg](https://ffmpeg.org/ffmpeg.html).
