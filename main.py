"""Entry point for the Sekiro Save Manager & Binary Save Analyzer."""

from __future__ import annotations

import os
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from sekiro_manager import APP_NAME, __version__, APP_ORG
from sekiro_manager.logging_setup import install_excepthook, setup_logging
from sekiro_manager.ui import MainWindow, create_app_icon
from sekiro_manager.ui.theme import build_stylesheet


def _run_asset_selftest() -> int:
    """Render every packaged asset offscreen and report what came out."""
    os.environ["SEKIRO_DISABLE_HOTKEYS"] = "1"
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)

    from sekiro_manager.ui import icons

    failures: list[str] = []
    checked = 0
    for boss_id, filename in sorted(icons.BOSS_PORTRAIT_FILES.items()):
        path = icons.PORTRAITS_DIR / filename
        checked += 1
        if not path.exists():
            failures.append(f"missing boss portrait {boss_id}: {filename}")
            continue
        image = icons._load_image_cached(path)
        if image is None or image.isNull():
            failures.append(f"undecodable boss portrait {boss_id}: {filename}")
    for elite_id, filename in sorted(icons.ELITE_PORTRAIT_FILES.items()):
        path = icons.PORTRAITS_DIR / filename
        checked += 1
        if not path.exists():
            failures.append(f"missing elite portrait {elite_id}: {filename}")
            continue
        image = icons._load_image_cached(path)
        if image is None or image.isNull():
            failures.append(f"undecodable elite portrait {elite_id}: {filename}")

    for art_rel in (
        "washi_paper.png",
        "library_maple_tl.png",
        "library_castle_tr.png",
        "library_wolf_bl.png",
        "detail_hero_art.png",
        "detail_maple_br.png",
        "scenes/scene_outskirts.png",
        "scenes/scene_castle.png",
        "scenes/scene_mibu.png",
        "scenes/scene_palace.png",
    ):
        checked += 1
        art_path = icons.ART_DIR / art_rel
        if not art_path.exists():
            failures.append(f"missing art asset: {art_rel}")
        elif (image := icons._load_image_cached(art_path)) is None or image.isNull():
            failures.append(f"undecodable art asset: {art_rel}")

    font_path = icons.ASSETS_DIR / "fonts" / "MaShanZheng-Regular.ttf"
    checked += 1
    if not font_path.exists():
        failures.append("missing font: fonts/MaShanZheng-Regular.ttf")

    hero = icons.ASSETS_DIR / "wolf_hero_fandom.png"
    checked += 1
    if not hero.exists():
        failures.append("missing hero image wolf_hero_fandom.png")
    elif (image := icons._load_image_cached(hero)) is None or image.isNull():
        failures.append("undecodable hero image wolf_hero_fandom.png")

    items_dir = icons.ASSETS_DIR / "items"
    for item_name in (
        "healing_gourd.png",
        "spirit_emblem.png",
        "prayer_bead_necklace.png",
        "kusabimaru.png",
        "sen.png",
        "homeward_idol.png",
        "lapis_lazuli.png",
        "divine_confetti.png",
    ):
        checked += 1
        item_path = items_dir / item_name
        if not item_path.exists():
            failures.append(f"missing item icon: items/{item_name}")
        elif (image := icons._load_image_cached(item_path)) is None or image.isNull():
            failures.append(f"undecodable item icon: items/{item_name}")

    from sekiro_manager.core import is_sekiro_running

    running, pid = is_sekiro_running()
    lines = [
        f"assets checked: {checked}",
        f"game_running: {running} (pid={pid})",
    ]
    lines += [f"FAIL {failure}" for failure in failures]
    if failures:
        lines.append(f"selftest FAILED ({len(failures)} problem(s))")
    else:
        lines.append("selftest OK")
    report = "\n".join(lines)
    print(report)
    try:
        from pathlib import Path

        Path(os.environ.get("SEKIRO_SELFTEST_REPORT", "selftest.txt")).write_text(
            report, encoding="utf-8"
        )
    except OSError:
        pass
    return 1 if failures else 0


def main() -> int:
    if "--selftest" in sys.argv:
        return _run_asset_selftest()

    setup_logging()
    install_excepthook()

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ORG)
    app.setWindowIcon(create_app_icon(64))
    # Build stylesheet after QApplication exists so bundled calligraphy fonts register first.
    app.setStyleSheet(build_stylesheet())

    window = MainWindow(app=app)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
