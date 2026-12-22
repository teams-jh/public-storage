"""두 번째 YouTube 계정의 재생목록 영상 썸네일을 가장 왼쪽 프레임으로 바꿔요."""

import argparse
from dataclasses import dataclass
import re
import sys
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError, Locator, Page, sync_playwright

from global_constants import YOUTUBE_BROWSER_CONFIG, load_macro_settings
from youtube_playlist_dedupe2 import StudioPlaylist, Video, account_profile, playlist_url


@dataclass(frozen=True)
class FrameCandidate:
    x: float
    y: float
    width: float
    height: float
    selected: bool


def collect_playlist_videos(playlist: StudioPlaylist) -> list[Video]:
    current = playlist.wait_for_page(
        lambda state: True,
        "영상 목록을 찾지 못했어요. 재생목록 링크와 계정 권한을 확인해 주세요.",
        settle=True,
    )
    videos: list[Video] = []
    seen_ids: set[str] = set()
    page_number = 1
    while True:
        added_on_page = 0
        for item in current.items:
            if item.video_id and item.video_id not in seen_ids:
                seen_ids.add(item.video_id)
                videos.append(item)
                added_on_page += 1
        print(f"{page_number}페이지에서 영상 {added_on_page}개를 읽었어요. (누적 {len(videos)}개)", flush=True)
        next_page = playlist.next_page(current)
        if next_page is None:
            return videos
        current = next_page
        page_number += 1


def is_control_disabled(locator: Locator) -> bool:
    return bool(
        locator.evaluate(
            """el => {
                const disabledAttr = (node) =>
                    !node ||
                    node.disabled === true ||
                    node.hasAttribute('disabled') ||
                    node.getAttribute('aria-disabled') === 'true' ||
                    node.hasAttribute('inert');
                if (disabledAttr(el)) return true;
                const inner = el.shadowRoot?.querySelector('button, [role="button"]')
                    || el.querySelector?.('button, [role="button"]');
                if (inner && disabledAttr(inner)) return true;
                let current = el;
                for (let depth = 0; depth < 4 && current; depth += 1) {
                    const parent = current.parentElement || current.getRootNode?.()?.host || null;
                    if (!parent) break;
                    if (
                        parent.matches?.('ytcp-button, tp-yt-paper-button, button, [role="button"]') &&
                        disabledAttr(parent)
                    ) {
                        return true;
                    }
                    current = parent;
                }
                return false;
            }"""
        )
    )


def find_visible_button(root: Page | Locator, text_pattern: re.Pattern, selector: str) -> Locator | None:
    role_match = root.get_by_role("button", name=text_pattern)
    for index in range(role_match.count()):
        candidate = role_match.nth(index)
        if candidate.is_visible():
            return candidate
    fallback = root.locator(f":is({selector}):visible").filter(has_text=text_pattern)
    innermost = fallback.filter(has_not=fallback)
    for index in range(innermost.count()):
        candidate = innermost.nth(index)
        if candidate.is_visible():
            return candidate
    return None


def find_select_from_video_button(page: Page, settings: dict) -> Locator | None:
    selectors = settings["selectors"]
    pattern = re.compile(selectors["select_from_video_text"], re.IGNORECASE)
    container = page.locator(selectors["select_from_video_container"])
    if container.count() > 0:
        for index in range(container.count()):
            scope = container.nth(index)
            button = find_visible_button(scope, pattern, selectors["dialog_button"])
            if button is not None:
                return button
    button = find_visible_button(page, pattern, selectors["dialog_button"])
    if button is not None:
        return button
    text_match = page.get_by_text(pattern)
    for index in range(text_match.count()):
        candidate = text_match.nth(index)
        if candidate.is_visible():
            return candidate
    return None


def find_frame_dialog(page: Page, settings: dict) -> Locator | None:
    selectors = settings["selectors"]
    dialog_pattern = re.compile(selectors["frame_dialog_text"], re.IGNORECASE)
    dialogs = page.locator(f":is({selectors['frame_dialog']}):visible").filter(has_text=dialog_pattern)
    innermost = dialogs.filter(has_not=dialogs)
    for index in range(innermost.count()):
        dialog = innermost.nth(index)
        if dialog.is_visible():
            return dialog
    for index in range(dialogs.count()):
        dialog = dialogs.nth(index)
        if dialog.is_visible():
            return dialog
    return None


def wait_for_frame_dialog(page: Page, settings: dict) -> Locator:
    deadline = monotonic() + settings["ui_timeout_ms"] / 1000
    while monotonic() < deadline:
        dialog = find_frame_dialog(page, settings)
        if dialog is not None:
            return dialog
        page.wait_for_timeout(settings["poll_interval_ms"])
    raise RuntimeError("'동영상에서 프레임 선택' 창이 열리지 않았어요.")


def read_frame_candidates(dialog: Locator, settings: dict) -> list[FrameCandidate]:
    raw = dialog.evaluate(
        """(dialog, cfg) => {
            const dialogRect = dialog.getBoundingClientRect();
            const minW = cfg.frame_min_width_px;
            const minH = cfg.frame_min_height_px;
            const maxW = dialogRect.width * cfg.frame_max_dialog_ratio;
            const maxH = dialogRect.height * cfg.frame_max_dialog_ratio;
            const doneRe = new RegExp(cfg.done_text, 'i');
            const cancelRe = new RegExp(cfg.cancel_text, 'i');

            function collectAll(root, out = []) {
                const nodes = root.querySelectorAll ? root.querySelectorAll('*') : [];
                for (const node of nodes) {
                    out.push(node);
                    if (node.shadowRoot) {
                        collectAll(node.shadowRoot, out);
                    }
                }
                return out;
            }

            function isVisible(el) {
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) {
                    return false;
                }
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            }

            function isActionButton(el) {
                const text = (el.innerText || el.textContent || '').trim();
                if (doneRe.test(text) || cancelRe.test(text)) {
                    return true;
                }
                const aria = (el.getAttribute?.('aria-label') || '').trim();
                return /^(?:닫기|close)$/i.test(aria);
            }

            function isThumbnailBox(rect) {
                return (
                    rect.width >= minW &&
                    rect.height >= minH &&
                    rect.width <= maxW &&
                    rect.height <= maxH &&
                    rect.width > rect.height
                );
            }

            function hasVisualMedia(el) {
                const tag = el.tagName?.toLowerCase();
                if (tag === 'img' || tag === 'canvas') {
                    return true;
                }
                const bg = window.getComputedStyle(el).backgroundImage || '';
                return bg !== 'none' && bg.includes('url(');
            }

            function pickWrapper(mediaEl) {
                let current = mediaEl;
                let best = mediaEl;
                while (current && current !== dialog) {
                    const rect = current.getBoundingClientRect();
                    if (!isThumbnailBox(rect)) {
                        break;
                    }
                    if (
                        current.matches?.(cfg.interactive_frame_selector) &&
                        !isActionButton(current)
                    ) {
                        best = current;
                    }
                    current = current.parentElement || current.getRootNode?.()?.host || null;
                }
                return best;
            }

            function isSelected(el) {
                if (
                    el.getAttribute?.('aria-checked') === 'true' ||
                    el.getAttribute?.('aria-selected') === 'true' ||
                    el.getAttribute?.('aria-pressed') === 'true' ||
                    el.hasAttribute?.('selected') ||
                    el.hasAttribute?.('checked')
                ) {
                    return true;
                }
                const style = window.getComputedStyle(el);
                const borderWidth = parseFloat(style.borderTopWidth || '0');
                return borderWidth >= 2 && style.borderTopColor !== 'rgba(0, 0, 0, 0)';
            }

            const allNodes = collectAll(dialog);
            const candidates = [];
            for (const node of allNodes) {
                if (!hasVisualMedia(node) || !isVisible(node)) {
                    continue;
                }
                const target = pickWrapper(node);
                if (!isVisible(target) || isActionButton(target)) {
                    continue;
                }
                const rect = target.getBoundingClientRect();
                if (!isThumbnailBox(rect)) {
                    continue;
                }
                const duplicate = candidates.some(
                    item =>
                        Math.abs(item.x - rect.x) <= cfg.frame_dedupe_px &&
                        Math.abs(item.y - rect.y) <= cfg.frame_dedupe_px
                );
                if (!duplicate) {
                    candidates.push({
                        x: rect.x,
                        y: rect.y,
                        width: rect.width,
                        height: rect.height,
                        selected: isSelected(target),
                    });
                }
            }

            candidates.sort((a, b) => (a.x - b.x) || (a.y - b.y));
            return candidates;
        }""",
        {
            "frame_min_width_px": settings["frame_min_width_px"],
            "frame_min_height_px": settings["frame_min_height_px"],
            "frame_max_dialog_ratio": settings["frame_max_dialog_ratio"],
            "frame_dedupe_px": settings["frame_dedupe_px"],
            "done_text": settings["selectors"]["done_text"],
            "cancel_text": settings["selectors"]["cancel_text"],
            "interactive_frame_selector": settings["selectors"]["interactive_frame_selector"],
        },
    )
    return [FrameCandidate(**item) for item in raw]


def wait_for_frames(page: Page, dialog: Locator, settings: dict) -> list[FrameCandidate]:
    deadline = monotonic() + settings["ui_timeout_ms"] / 1000
    settle_seconds = settings["frame_settle_ms"] / 1000
    last_signature: tuple[tuple[int, int, int, int], ...] | None = None
    unchanged_since = monotonic()
    while monotonic() < deadline:
        frames = read_frame_candidates(dialog, settings)
        if frames:
            signature = tuple((round(f.x), round(f.y), round(f.width), round(f.height)) for f in frames)
            if signature != last_signature:
                last_signature = signature
                unchanged_since = monotonic()
            elif monotonic() - unchanged_since >= settle_seconds:
                return frames
        else:
            last_signature = None
        page.wait_for_timeout(settings["poll_interval_ms"])
    raise RuntimeError("프레임 선택 창에서 썸네일 이미지를 찾지 못했어요.")


def find_save_button(page: Page, settings: dict) -> Locator | None:
    selectors = settings["selectors"]
    save_locator = page.locator(f":is({selectors['save_button']}):visible").first
    if save_locator.count() > 0 and save_locator.is_visible():
        return save_locator
    pattern = re.compile(selectors["save_text"], re.IGNORECASE)
    return find_visible_button(page, pattern, selectors["dialog_button"])


def wait_for_save_complete(page: Page, save_button: Locator, settings: dict) -> None:
    selectors = settings["selectors"]
    toast = page.locator(f":is({selectors['save_toast']}):visible").filter(
        has_text=re.compile(selectors["save_toast_text"], re.IGNORECASE)
    ).first
    deadline = monotonic() + settings["save_timeout_ms"] / 1000
    settle_seconds = settings["save_settle_ms"] / 1000
    completed_since: float | None = None
    while monotonic() < deadline:
        button_disabled = not save_button.is_visible() or is_control_disabled(save_button)
        toast_visible = toast.is_visible()
        if button_disabled or toast_visible:
            if completed_since is None:
                completed_since = monotonic()
            elif monotonic() - completed_since >= settle_seconds:
                return
        else:
            completed_since = None
        page.wait_for_timeout(settings["poll_interval_ms"])
    raise RuntimeError("썸네일 저장이 끝났는지 확인하지 못했어요.")


def open_video_edit(page: Page, video_id: str, dedupe_settings: dict, thumb_settings: dict) -> None:
    edit_url = dedupe_settings["studio_origin"] + thumb_settings["video_edit_path_template"].format(
        video_id=video_id
    )
    page.goto(edit_url, wait_until="domcontentloaded")
    if urlsplit(page.url).hostname == dedupe_settings["login_host"]:
        print("브라우저에서 영상을 관리하는 YouTube 계정에 로그인해 주세요.", flush=True)
        page.wait_for_url(
            dedupe_settings["studio_origin"] + "/**", timeout=dedupe_settings["login_timeout_ms"]
        )
        page.goto(edit_url, wait_until="domcontentloaded")


def wait_for_select_from_video_button(page: Page, settings: dict) -> Locator:
    deadline = monotonic() + settings["ui_timeout_ms"] / 1000
    while monotonic() < deadline:
        button = find_select_from_video_button(page, settings)
        if button is not None:
            return button
        page.wait_for_timeout(settings["poll_interval_ms"])
    raise RuntimeError("'동영상에서 선택' 버튼을 찾지 못했어요.")


def close_dialog_with_cancel(page: Page, dialog: Locator, settings: dict) -> None:
    selectors = settings["selectors"]
    cancel_button = find_visible_button(
        dialog, re.compile(selectors["cancel_text"], re.IGNORECASE), selectors["dialog_button"]
    )
    if cancel_button is not None:
        cancel_button.click()
        deadline = monotonic() + settings["ui_timeout_ms"] / 1000
        while monotonic() < deadline:
            if find_frame_dialog(page, settings) is None:
                return
            page.wait_for_timeout(settings["poll_interval_ms"])


def change_video_thumbnail(page: Page, video: Video, dedupe_settings: dict, thumb_settings: dict) -> str:
    open_video_edit(page, video.video_id, dedupe_settings, thumb_settings)
    select_button = wait_for_select_from_video_button(page, thumb_settings)
    if is_control_disabled(select_button):
        return "skipped_disabled"

    select_button.scroll_into_view_if_needed()
    select_button.click()

    dialog = wait_for_frame_dialog(page, thumb_settings)
    frames = wait_for_frames(page, dialog, thumb_settings)
    leftmost = frames[0]
    click_x = leftmost.x + leftmost.width / 2
    click_y = leftmost.y + leftmost.height / 2

    selectors = thumb_settings["selectors"]
    done_pattern = re.compile(selectors["done_text"], re.IGNORECASE)
    done_button = find_visible_button(dialog, done_pattern, selectors["dialog_button"])
    if done_button is None:
        raise RuntimeError("프레임 선택 창에서 '완료' 버튼을 찾지 못했어요.")

    page.mouse.click(click_x, click_y)
    deadline = monotonic() + thumb_settings["after_frame_click_ms"] / 1000
    while monotonic() < deadline:
        if not is_control_disabled(done_button):
            break
        page.wait_for_timeout(thumb_settings["poll_interval_ms"])

    if is_control_disabled(done_button):
        close_dialog_with_cancel(page, dialog, thumb_settings)
        return "already_leftmost"

    done_button.click()
    close_deadline = monotonic() + thumb_settings["ui_timeout_ms"] / 1000
    while monotonic() < close_deadline:
        if find_frame_dialog(page, thumb_settings) is None:
            break
        page.wait_for_timeout(thumb_settings["poll_interval_ms"])
    else:
        raise RuntimeError("'완료'를 눌렀지만 프레임 선택 창이 닫히지 않았어요.")

    page.wait_for_timeout(thumb_settings["after_done_delay_ms"])

    save_button = find_save_button(page, thumb_settings)
    if save_button is None:
        raise RuntimeError("세부정보 화면에서 '저장' 버튼을 찾지 못했어요.")

    save_ready_deadline = monotonic() + thumb_settings["after_done_wait_ms"] / 1000
    while monotonic() < save_ready_deadline:
        if not is_control_disabled(save_button):
            break
        page.wait_for_timeout(thumb_settings["poll_interval_ms"])

    if is_control_disabled(save_button):
        return "already_leftmost"

    save_button.click()
    wait_for_save_complete(page, save_button, thumb_settings)
    page.wait_for_timeout(thumb_settings["after_save_delay_ms"])
    return "changed"


def process_playlist_thumbnails(page: Page, url: str, dedupe_settings: dict, thumb_settings: dict) -> bool:
    playlist = StudioPlaylist(page, url, dedupe_settings)
    playlist.open()
    videos = collect_playlist_videos(playlist)
    if not videos:
        print("재생목록에 변경할 영상이 없어요.")
        return True

    print(f"\n영상 {len(videos)}개의 썸네일을 가장 왼쪽 프레임으로 바꿀게요.\n", flush=True)
    changed_count = 0
    skipped_count = 0
    failures: list[tuple[Video, str]] = []

    for index, video in enumerate(videos, start=1):
        label = video.title or video.video_id
        print(f"[{index}/{len(videos)}] {label} ({video.video_id})", flush=True)
        try:
            status = change_video_thumbnail(page, video, dedupe_settings, thumb_settings)
            if status == "changed":
                changed_count += 1
                print("  가장 왼쪽 썸네일로 저장했어요.", flush=True)
            elif status == "already_leftmost":
                skipped_count += 1
                print("  이미 가장 왼쪽 썸네일이 선택되어 있어요.", flush=True)
            else:
                skipped_count += 1
                print("  '동영상에서 선택' 버튼이 비활성화되어 건너뛰었어요.", flush=True)
        except (PlaywrightError, RuntimeError) as error:
            if page.is_closed():
                raise
            reason = str(error).splitlines()[0]
            failures.append((video, reason))
            print(f"  썸네일을 바꾸지 못했어요. {reason}", file=sys.stderr, flush=True)

    print(
        f"\n작업을 마쳤어요. 변경 {changed_count}개, 건너뜀 {skipped_count}개, 실패 {len(failures)}개예요."
    )
    if failures:
        print("확인이 필요한 영상이 있어요.", file=sys.stderr)
        for video, reason in failures:
            print(f"  {video.title or video.video_id} ({video.video_id}): {reason}", file=sys.stderr)
    return not failures


def main(argv: list[str] | None = None, *, account: str = "second") -> int:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")

    account_name = "첫 번째" if account == "first" else "두 번째"
    parser = argparse.ArgumentParser(
        description=f"{account_name} YouTube 계정의 재생목록 영상 썸네일을 가장 왼쪽 프레임으로 바꿔요."
    )
    parser.parse_args(argv)

    try:
        dedupe_settings = load_macro_settings("YOUTUBE_PLAYLIST_DEDUPE_CONFIG")
        thumb_settings = load_macro_settings("YOUTUBE_THUMBNAIL_CONFIG")
        prompt = f"{account_name} 계정에서 썸네일을 바꿀 YouTube Studio 재생목록 동영상 탭 링크를 입력해 주세요.\n> "
        url = playlist_url(input(prompt), dedupe_settings)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch_persistent_context(
                user_data_dir=account_profile(account),
                headless=False,
                no_viewport=True,
                args=YOUTUBE_BROWSER_CONFIG["launch_args"],
            )
            try:
                browser.set_default_timeout(thumb_settings["ui_timeout_ms"])
                page = browser.new_page()
                return 0 if process_playlist_thumbnails(page, url, dedupe_settings, thumb_settings) else 1
            finally:
                browser.close()
    except (EOFError, KeyboardInterrupt):
        print("\n썸네일 변경을 멈췄어요.")
        return 130
    except (OSError, ValueError, RuntimeError) as error:
        print(f"썸네일 변경을 멈췄어요. {error}", file=sys.stderr)
        return 1
    except PlaywrightError as error:
        print(
            "브라우저에서 작업을 마치지 못했어요. YouTube Studio 화면과 프로필 사용 여부를 확인해 주세요.",
            file=sys.stderr,
        )
        print(str(error).splitlines()[0], file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
