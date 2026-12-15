# -*- coding: utf-8 -*-
"""v4 回归: 菜单栏结构 / 三个对话框 / 七语言切换 / 版权 EXIF / 输出位置跟随。"""
import os
import shutil
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel
from mov_gps_exporter import (create_app, read_exif_summary, output_name,
                              ORG_NAME, APP_NAME)
from i18n import (T, LANGS, LANGUAGE_NAMES, current_language,
                  DEFAULT_COPYRIGHT, set_language)
from dialogs import (AuthorDialog, LanguageDialog, DonateDialog,
                     SoftwareInfoDialog, EMAIL, WEBSITE, INS, X_URL)

MOV = os.path.join(HERE, 'sample_drone.mov')
SUB = os.path.join(HERE, 'v4_subdir')
MOV_SUB = os.path.join(SUB, 'clip_in_subdir.mov')
SRT_SUB = os.path.join(SUB, 'clip_in_subdir.srt')
OUT = os.path.join(HERE, 'v4_out')
MULTI = os.path.join(HERE, 'v44_multi')


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def wait_frame(app, w, timeout=5.0):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        app.processEvents()
        if w.frame_index >= 0:
            return
        time.sleep(0.005)
    raise AssertionError('等待解码帧超时')


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def dialog_texts(dlg):
    return ' '.join(x.text() for x in dlg.findChildren(QLabel))


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    shutil.rmtree(SUB, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.rmtree(MULTI, ignore_errors=True)
    os.makedirs(SUB, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    shutil.copyfile(MOV, MOV_SUB)
    shutil.copyfile(os.path.join(HERE, 'sample_drone.srt'), SRT_SUB)

    app, w = create_app()
    check(current_language() == 'zh', '默认语言为中文')

    # ---- 1. 菜单栏结构 ----
    acts = w.menuBar().actions()
    titles = [a.text() for a in acts]
    check(titles == [T('menu_file'), T('menu_language'), T('menu_srt_help'),
                     T('menu_donate'), T('menu_about')],
          f'五个顶级菜单项按新顺序排列: {titles}')
    file_menu = acts[0].menu()
    file_items = [a.text() for a in file_menu.actions() if not a.isSeparator()]
    check(file_items == [T('act_add_files'), T('act_add_folder'),
                         T('act_export_track'), T('act_view_map'), T('act_exit')],
          f'文件菜单五项: {file_items}')
    about_items = [a.text() for a in acts[4].menu().actions() if not a.isSeparator()]
    check(about_items == [T('act_author'), T('act_software')],
          f'关于菜单含作者信息与软件功能介绍: {about_items}')
    check(acts[2].menu() is None and acts[2].text() == T('menu_srt_help'),
          '字幕帮助为直接点击的顶级动作')
    check(acts[3].menu() is None and acts[3].text() == T('menu_donate'),
          '打赏为直接点击的顶级动作')
    lang_menu = acts[1].menu()
    lang_items = [a.text() for a in lang_menu.actions() if not a.isSeparator()]
    check(lang_items == list(LANGUAGE_NAMES) + [T('act_switch_lang')],
          f'语言菜单含 7 种语言 + 切换项: {lang_items}')
    check(all(a.isCheckable() for a in lang_menu.actions()[:7]), '语言动作可勾选')
    check(w._lang_actions['zh'].isChecked(), '当前语言动作已勾选')
    set_language('en')
    check(T('menu_donate') == 'Buy me a coffee', '打赏英文翻译为 Buy me a coffee')
    set_language('zh')
    check(T('menu_donate') == '给作者打赏', '打赏中文文案不变')

    # ---- 2. 三个对话框 ----
    author = AuthorDialog(w)
    txt = dialog_texts(author)
    check(all(s in txt for s in (EMAIL, WEBSITE, INS, X_URL)), '作者信息框含 4 个链接')
    check('Getty Images' in txt, '作者信息含职业描述')
    icons = [x for x in author.findChildren(QLabel) if x.pixmap() is not None
             and not x.pixmap().isNull()]
    check(len(icons) >= 4, f'链接配图标 ({len(icons)} 个)')
    author.close()

    donate = DonateDialog(w)
    dtxt = dialog_texts(donate)
    check('czqs2000@ah163.com' not in dtxt and 'PayPal' not in dtxt,
          '打赏框已去掉支付宝/PayPal 文字打赏信息')
    check(T('donate_tip') in dtxt, '打赏框含提示词')
    check(T('donate_kofi') in dtxt and T('donate_alipay_qr') in dtxt,
          '打赏框仍保留两张二维码及标注')
    donate.close()

    soft = SoftwareInfoDialog(w)
    stxt = dialog_texts(soft)
    check(all(T('software_feature%d' % i) in stxt for i in range(1, 5)),
          '软件功能介绍含四项功能(含导出轨迹)')
    check(T('software_why_head') in stxt and T('software_why_text') in stxt,
          '软件功能介绍含「为什么会有这个软件」说明')
    nums = [x.text() for x in soft.findChildren(QLabel, 'stepno')]
    check(nums == ['1', '2', '3', '4'], '四项功能使用编号徽章')
    soft.close()

    dlg = LanguageDialog(w, 'ja')
    check(dlg.selected_lang() == 'ja', '语言对话框默认选中项')
    dlg.radios['ko'].setChecked(True)
    check(dlg.selected_lang() == 'ko', '语言对话框可改选')
    dlg.close()

    # 用定时器自动关闭模态框, 验证菜单动作确实会弹框
    seen = []
    def auto_close():
        for top in QApplication.topLevelWidgets():
            if isinstance(top, QDialog) and top.isVisible():
                seen.append(top.windowTitle())
                top.accept()
    QTimer.singleShot(60, auto_close)
    w.show_donate_dialog()
    check(T('dlg_donate_title') in seen, '打赏菜单动作弹出对话框')
    seen.clear()
    QTimer.singleShot(60, auto_close)
    w.show_author_dialog()
    check(T('dlg_author_title') in seen, '作者信息菜单动作弹出对话框')
    seen.clear()
    QTimer.singleShot(60, auto_close)
    w.show_language_dialog()      # 默认取消? auto_close -> accept, 会应用当前语言
    check(len(seen) == 1, '切换语言动作弹出对话框')
    seen.clear()
    QTimer.singleShot(60, auto_close)
    w.show_software_dialog()
    check(T('dlg_software_title') in seen, '关于菜单功能介绍动作弹出对话框')

    # ---- 3. 七语言切换 ----
    zh_file = T('menu_file')
    w.load_video(MOV)
    wait_frame(app, w)
    w.fmt_combo.setCurrentIndex(1)   # 先选 PNG, 验证切换语言后不丢
    for lang in LANGS:
        w.apply_language(lang)
        check(current_language() == lang and w._lang_actions[lang].isChecked(),
              f'切换到 {lang} 并更新勾选')
        check(w.menuBar().actions()[0].text() == T('menu_file'), f'{lang} 菜单文字已翻译')
        check(w._lbl_cr.text() == T('label_copyright') and
              w._lbl_q.text() == T('label_quality'), f'{lang} 导出设置文字已翻译')
        check(w.fmt_combo.currentData() == 'png' and w.fmt_combo.count() == 2,
              f'{lang} 切换后格式选择不丢失')
        check(w.ns_combo.currentData() == 'N' and w.ew_combo.currentData() == 'E',
              f'{lang} 切换后经纬方向不丢失')
        pm = w.video_label.pixmap()
        check(pm is not None and not pm.isNull(), f'{lang} 切换语言后画面不丢失')
        expected_dir = (Qt.RightToLeft if lang == 'ar' else Qt.LeftToRight)
        check(QApplication.layoutDirection() == expected_dir, f'{lang} 布局方向正确')
        check(not w.chk_no_exif.isChecked() and not w.chk_no_gps.isChecked(),
              f'{lang} 两个 EXIF 选项保持未勾选')
        check(w.chk_no_exif.text() == T('chk_no_exif') and
              w.chk_no_gps.text() == T('chk_no_gps'),
              f'{lang} 两个选项文案已翻译')
        check(T('menu_file') != zh_file if lang != 'zh' else T('menu_file') == zh_file,
              f'{lang} 文案与中文不同')
    w.apply_language('zh')
    check(T('menu_file') == zh_file, '切回中文')
    w.fmt_combo.setCurrentIndex(0)   # 回到 JPG
    print('七语言切换 OK')

    # ---- 4. 输出位置跟随选中文件 ----
    w.add_files([MOV, MOV_SUB])
    check(w.file_list.count() == 2, '加入两个不同目录的视频')
    check(os.path.normcase(w.out_dir_edit.text()) == os.path.normcase(HERE),
          '加载后输出位置 = 当前视频所在目录')
    w.file_list.itemClicked.emit(w.file_list.item(1))
    wait_frame(app, w)
    check(os.path.normcase(w.out_dir_edit.text()) == os.path.normcase(SUB),
          '切换列表项后输出位置跟随到新目录')
    w.file_list.itemClicked.emit(w.file_list.item(0))
    wait_frame(app, w)
    check(os.path.normcase(w.out_dir_edit.text()) == os.path.normcase(HERE),
          '切回后输出位置再次跟随')
    print('输出位置跟随 OK')

    # ---- 5. 添加文件夹 ----
    w.add_files([SUB])
    check(any(os.path.normcase(w.file_list.item(i).data(Qt.UserRole)) ==
              os.path.normcase(MOV_SUB) for i in range(w.file_list.count())),
          '添加文件夹可展开其中的视频')
    print('添加文件夹 OK')

    # ---- 5b. 添加文件多选 ----
    import mov_gps_exporter as mge
    shutil.rmtree(MULTI, ignore_errors=True)
    os.makedirs(MULTI, exist_ok=True)
    picks = []
    for name in ('a.mov', 'b.mov', 'c.mp4'):
        p = os.path.join(MULTI, name)
        shutil.copyfile(MOV, p)
        picks.append(p)

    class FakeDialog:
        AcceptOpen = 'open'
        ExistingFiles = 'existingfiles'
        List = 'list'
        Accepted = 1
        mode = None
        accept_mode = None

        def __init__(self, *args, **kwargs):
            pass

        def setAcceptMode(self, v):
            FakeDialog.accept_mode = v

        def setFileMode(self, v):
            FakeDialog.mode = v

        def setViewMode(self, v):
            pass

        def exec(self):
            return FakeDialog.Accepted

        def selectedFiles(self):
            return list(picks)

        @staticmethod
        def getOpenFileNames(*args, **kwargs):
            return list(picks), ''

    old_fd = mge.QFileDialog
    mge.QFileDialog = FakeDialog
    try:
        before = w.file_list.count()
        w.choose_files()
        check(FakeDialog.mode == 'existingfiles' and
              FakeDialog.accept_mode == 'open',
              '添加文件对话框使用 ExistingFiles 多选模式')
        check(w.file_list.count() == before + 3, '一次多选可添加 3 个文件')
        added_paths = [w.file_list.item(i).data(Qt.UserRole)
                       for i in range(w.file_list.count())]
        check(all(p in added_paths for p in picks), '多选文件路径全部进入列表')
        w.choose_mov()
        wait_frame(app, w)
        check(w.video_path == picks[0], '打开视频多选后加载第一个')
    finally:
        mge.QFileDialog = old_fd
    w.load_video(MOV)          # 回到带同名 SRT 的样本, 供后续导出测试
    wait_frame(app, w)
    print('添加文件多选 OK')

    # ---- 6. 版权写入 EXIF (JPG/PNG/自定义) ----
    w.out_dir_edit.setText(OUT)
    check(w.copyright_edit.text() == DEFAULT_COPYRIGHT, '版权默认值')
    w.decoder.seek(40)
    end = time.perf_counter() + 5
    while time.perf_counter() < end and w.frame_index != 40:
        app.processEvents()
        time.sleep(0.005)
    assert w.frame_index == 40
    w.export_frame()
    jpg = os.path.join(OUT, output_name('sample_drone', 1600.0, 'jpg'))
    check(os.path.isfile(jpg), '导出 JPG')
    check(read_exif_summary(jpg)['copyright'] == DEFAULT_COPYRIGHT, 'JPG 版权写入 EXIF')

    w.fmt_combo.setCurrentIndex(1)
    w.export_frame()
    png = os.path.join(OUT, output_name('sample_drone', 1600.0, 'png'))
    check(read_exif_summary(png)['copyright'] == DEFAULT_COPYRIGHT, 'PNG 版权写入 eXIf')

    custom = '© 2026 Test / 测试版权'
    w.copyright_edit.setText(custom)
    w.fmt_combo.setCurrentIndex(0)
    w.export_frame()
    check(read_exif_summary(jpg)['copyright'] == custom, '自定义中文版权写入并读回')
    w.copyright_edit.setText('')
    w.export_frame()
    check(read_exif_summary(jpg)['copyright'] == '', '清空版权后不写入')
    w.copyright_edit.setText(DEFAULT_COPYRIGHT)
    print('版权 EXIF OK')

    # ---- 6b. 两个 EXIF 开关 ----
    check(not w.chk_no_exif.isChecked() and not w.chk_no_gps.isChecked(),
          '两个选项默认都不选择')
    w.chk_no_exif.setChecked(True)
    check(w.export_btn.text() == T('btn_export_no_exif', ext='JPG'),
          '选中不写入EXIF后按钮文案同步变化')
    w.export_frame()
    s = read_exif_summary(jpg)
    check(s['lat'] is None and s['lon'] is None and s['ns'] == '' and
          s['datetime_original'] == '' and s['iso'] is None and
          s['exposure_time'] is None and s['copyright'] == '',
          '不写入EXIF信息: 拍摄参数/位置/版权全部不写')
    check(T('bits_no_exif') in w.info_label.text(), '状态提示已跳过 EXIF')
    w.chk_no_exif.setChecked(False)

    w.chk_no_gps.setChecked(True)
    w.export_frame()
    s = read_exif_summary(jpg)
    check(s['lat'] is None and s['lon'] is None and s['ns'] == '',
          '不写入位置信息: 经纬度不写')
    check(s['datetime_original'] and s['iso'] is not None and
          s['exposure_time'] is not None and s['copyright'] == DEFAULT_COPYRIGHT,
          '不写入位置信息: 拍摄参数与版权仍写入')
    check(T('bits_no_gps') in w.info_label.text(), '状态提示已跳过位置信息')
    w.chk_no_gps.setChecked(False)
    w.export_frame()
    check(read_exif_summary(jpg)['lat'] is not None, '取消勾选后恢复写入经纬度')

    w.fmt_combo.setCurrentIndex(1)   # PNG 路径同样验证
    w.chk_no_exif.setChecked(True)
    w.export_frame()
    sp = read_exif_summary(png)
    check(sp['lat'] is None and sp['datetime_original'] == '' and sp['copyright'] == '',
          'PNG: 不写入EXIF信息时无 eXIf 数据')
    w.chk_no_exif.setChecked(False)
    w.chk_no_gps.setChecked(True)
    w.export_frame()
    sp = read_exif_summary(png)
    check(sp['lat'] is None and sp['datetime_original'] and
          sp['copyright'] == DEFAULT_COPYRIGHT,
          'PNG: 不写入位置信息时参数与版权仍在')
    w.chk_no_gps.setChecked(False)
    w.fmt_combo.setCurrentIndex(0)
    print('EXIF 开关 OK')

    # ---- 7. 设置记忆 ----
    w.apply_language('es')
    w._save_settings()
    s = QSettings(ORG_NAME, APP_NAME)
    check(s.value('lang') == 'es' and s.value('copyright') == DEFAULT_COPYRIGHT,
          '语言与版权记忆')
    w.close()
    QSettings(ORG_NAME, APP_NAME).clear()
    shutil.rmtree(SUB, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.rmtree(MULTI, ignore_errors=True)
    print('\nv4 回归测试通过。')


if __name__ == '__main__':
    main()
