# -*- coding: utf-8 -*-
"""界面多语言词典与取值函数。

每种译文用 '|' 分隔, 顺序固定为 LANGS。占位符用 {name}, 由 T() 格式化。
"""
LANGS = ('zh', 'en', 'ko', 'ja', 'es', 'pt', 'ar')
LANGUAGE_NAMES = ('中文', 'English', '한국어', '日本語',
                  'Español', 'Português', 'العربية')
DEFAULT_LANG = 'zh'
DEFAULT_COPYRIGHT = 'Xiaolu Chu / 初晓璐'

# key: 中文 | 英文 | 韩文 | 日文 | 西班牙文 | 葡萄牙文 | 阿拉伯文
RAW = {
    # ---- 菜单 ----
    'menu_file': '文件|File|파일|ファイル|Archivo|Arquivo|ملف',
    'menu_about': '关于|About|정보|情報|Acerca de|Sobre|حول',
    'menu_language': '语言选项|Language|언어 옵션|言語オプション|Idioma|Idioma|اللغة',
    'menu_donate': '给作者打赏|Buy me a coffee|작가 후원|作者を支援|Apoyar al autor|Apoiar o autor|دعم المؤلف',
    'act_add_files': '添加文件|Add Files|파일 추가|ファイルを追加|Añadir archivos|Adicionar arquivos|إضافة ملفات',
    'act_add_folder': '添加文件夹|Add Folder|폴더 추가|フォルダーを追加|Añadir carpeta|Adicionar pasta|إضافة مجلد',
    'act_exit': '退出|Exit|종료|終了|Salir|Sair|خروج',
    'act_author': '作者信息|About the Author|작가 정보|作者情報|Información del autor|Sobre o autor|معلومات المؤلف',
    'act_software': '软件功能介绍|Software Features|소프트웨어 기능 소개|ソフトウェア機能紹介|Funciones del software|Recursos do software|مميزات البرنامج',
    'act_switch_lang': '切换语言…|Switch Language…|언어 전환…|言語を切り替え…|Cambiar idioma…|Mudar idioma…|تغيير اللغة…',
    # ---- 文件区 ----
    'group_file': '当前文件|Current File|현재 파일|現在のファイル|Archivo actual|Arquivo atual|الملف الحالي',
    'btn_open_mov': '打开 MOV/MP4…|Open MOV/MP4…|MOV/MP4 열기…|MOV/MP4 を開く…|Abrir MOV/MP4…|Abrir MOV/MP4…|فتح MOV/MP4…',
    'ph_mov': '选择 .mov / .mp4 视频文件|Select a .mov / .mp4 video file|.mov / .mp4 비디오 파일 선택|.mov / .mp4 動画ファイルを選択|Seleccione un archivo .mov / .mp4|Selecione um arquivo .mov / .mp4|اختر ملف فيديو .mov / .mp4',
    'btn_srt': '手动选 SRT…|Choose SRT…|SRT 직접 선택…|SRT を選択…|Elegir SRT…|Escolher SRT…|اختيار SRT…',
    'ph_srt': '自动查找同名 .srt|Auto-find matching .srt|같은 이름의 .srt 자동 찾기|同名 .srt を自動検索|Buscar .srt coincidente|Localizar .srt correspondente|البحث التلقائي عن .srt المطابق',
    'ph_srt_missing': '未找到同名 .srt, 请手动选择|No matching .srt found, choose manually|같은 이름의 .srt 없음, 직접 선택|同名 .srt が見つかりません。手動で選択|No se encontró .srt, elija manualmente|.srt não encontrado, escolha manualmente|لم يتم العثور على .srt مطابق، اختر يدويًا',
    # ---- 列表区 ----
    'group_list': '1 · 素材列表|1 · Media List|1 · 미디어 목록|1 · メディア一覧|1 · Lista de archivos|1 · Lista de mídia|١ · قائمة الملفات',
    'list_hint': '把多个 MOV 直接拖进来；\n单击列表项即加载播放。\n选中后按 Delete 可移除。|Drop multiple MOV files here;\nclick an item to load it.\nPress Delete to remove selected.|여러 MOV 파일을 끌어다 놓으세요;\n항목을 클릭하면 로드됩니다.\nDelete 키로 삭제합니다.|複数の MOV をここにドロップ;\n項目をクリックで読み込み;\nDelete キーで削除。|Arrastra varios archivos MOV;\nhaz clic en un elemento para cargarlo;\nSuprimir para quitar.|Arraste vários arquivos MOV;\nclique em um item para carregar;\nDelete para remover.|اسحب عدة ملفات MOV هنا؛\nانقر على عنصر لتحميله؛\nاضغط Delete للإزالة.',
    'btn_add': '添加文件…|Add Files…|파일 추가…|ファイルを追加…|Añadir archivos…|Adicionar arquivos…|إضافة ملفات…',
    'btn_clear': '清空列表|Clear List|목록 비우기|一覧をクリア|Vaciar lista|Limpar lista|مسح القائمة',
    'list_remove': '移除选中|Remove Selected|선택 항목 삭제|選択項目を削除|Quitar seleccionados|Remover selecionados|إزالة المحدد',
    # ---- 播放器 ----
    'video_idle': '未加载视频|No video loaded|비디오 없음|動画が未読み込み|Sin vídeo cargado|Nenhum vídeo carregado|لم يتم تحميل فيديو',
    'btn_play': '▶ 播放|▶ Play|▶ 재생|▶ 再生|▶ Reproducir|▶ Reproduzir|▶ تشغيل',
    'btn_pause': '⏸ 暂停|⏸ Pause|⏸ 일시정지|⏸ 一時停止|⏸ Pausar|⏸ Pausar|⏸ إيقاف مؤقت',
    'btn_prev': '◀ 上一帧|◀ Prev Frame|◀ 이전 프레임|◀ 前のフレーム|◀ Fotograma anterior|◀ Quadro anterior|◀ الإطار السابق',
    'btn_next': '下一帧 ▶|Next Frame ▶|다음 프레임 ▶|次のフレーム ▶|Siguiente fotograma ▶|Próximo quadro ▶|الإطار التالي ▶',
    # ---- 导出设置 ----
    'group_export': '2 · 导出图片设置|2 · Export Image Settings|2 · 이미지 내보내기 설정|2 · 画像書き出し設定|2 · Ajustes de exportación de imágenes|2 · Configurações de exportação de imagens|٢ · إعدادات تصدير الصور',
    'label_ns': '纬度方向|Latitude|위도 방향|緯度方向|Latitud|Latitude|خط العرض',
    'label_ew': '经度方向|Longitude|경도 방향|経度方向|Longitud|Longitude|خط الطول',
    'label_fmt': '输出格式|Format|출력 형식|出力形式|Formato|Formato|التنسيق',
    'label_out_dir': '输出位置|Output Folder|출력 폴더|出力先| Carpeta de salida|Pasta de saída|مجلد الإخراج',
    'ph_out_dir': '输出图片的文件夹 (随选中文件自动变化)|Output folder (follows the selected file)|출력 폴더 (선택한 파일을 따라감)|出力先 (選択ファイルに連動)|Carpeta de salida (sigue al archivo seleccionado)|Pasta de saída (segue o arquivo selecionado)|مجلد الإخراج (يتبع الملف المحدد)',
    'btn_browse': '浏览…|Browse…|찾아보기…|参照…|Examinar…|Procurar…|تصفح…',
    'label_quality': '输出质量|Quality|출력 품질|出力品質|Calidad|Qualidade|الجودة',
    'label_name': '文件名预览|Filename|파일 이름 미리보기|ファイル名プレビュー|Vista previa del nombre|Prévia do nome|معاينة اسم الملف',
    'label_copyright': '版权|Copyright|저작권|著作権|Copyright|Copyright|حقوق النشر',
    'ph_copyright': '写入 EXIF 的版权信息|Copyright text written into EXIF|EXIF 에 기록할 저작권|EXIF に書き込む著作権|Copyright escrito en EXIF|Copyright gravado no EXIF|حقوق النشر المكتوبة في EXIF',
    'btn_export': '导出当前帧为 {ext}(写入 EXIF)|Export Current Frame as {ext} (with EXIF)|현재 프레임을 {ext}(으)로 내보내기 (EXIF 포함)|現在のフレームを {ext} で書き出し (EXIF 付き)|Exportar fotograma actual como {ext} (con EXIF)|Exportar quadro atual como {ext} (com EXIF)|تصدير الإطار الحالي كـ {ext} (مع EXIF)',
    'btn_export_no_exif': '导出当前帧为 {ext}(不写入 EXIF)|Export Current Frame as {ext} (no EXIF)|현재 프레임을 {ext}(으)로 내보내기 (EXIF 없음)|現在のフレームを {ext} で書き出し (EXIF なし)|Exportar fotograma actual como {ext} (sin EXIF)|Exportar quadro atual como {ext} (sem EXIF)|تصدير الإطار الحالي كـ {ext} (بدون EXIF)',
    'label_exif_opts': 'EXIF 选项|EXIF Options|EXIF 옵션|EXIF オプション|Opciones EXIF|Opções EXIF|خيارات EXIF',
    'label_decode': '解码方式|Decode Mode|디코딩 방식|デコード方式|Modo de decodificación|Modo de decodificação|وضع فك التشفير',
    'decode_auto': '自动 (优先 GPU)|Auto (GPU preferred)|자동 (GPU 우선)|自動 (GPU 優先)|Automático (GPU preferido)|Automático (GPU preferencial)|تلقائي (GPU أولاً)',
    'decode_gpu': 'GPU 硬件解码|GPU hardware decode|GPU 하드웨어 디코딩|GPU ハードウェアデコード|Decodificación GPU|Decodificação por GPU|فك تشفير GPU',
    'decode_cpu': '软件解码|Software decode|소프트웨어 디코딩|ソフトウェアデコード|Decodificación software|Decodificação por software|فك تشفير برمجي',
    'decode_active': '当前: {backend} · {hw}|Active: {backend} · {hw}|현재: {backend} · {hw}|現在: {backend} · {hw}|Actual: {backend} · {hw}|Atual: {backend} · {hw}|الحالي: {backend} · {hw}',
    'decode_hw_label': 'GPU ({name})|GPU ({name})|GPU ({name})|GPU ({name})|GPU ({name})|GPU ({name})|GPU ({name})',
    'decode_sw_label': '软件解码|Software|소프트웨어|ソフトウェア|Software|Software|برمجي',
    'decode_fallback': '未找到可用 GPU 解码后端，已回退软件解码|No GPU decoder available, fell back to software|사용 가능한 GPU 디코더가 없어 소프트웨어로 전환|利用可能な GPU デコーダがないためソフトウェアに切替|Sin decodificador GPU disponible, se usa software|Sem decodificador GPU, usado software|لا يوجد مفكك GPU متاح، تم الرجوع للبرمجي',
    'decode_mode_changed': '解码方式已切换为 {name}|Decode mode: {name}|디코딩 방식: {name}|デコード方式: {name}|Modo de decodificación: {name}|Modo de decodificação: {name}|وضع فك التشفير: {name}',
    'chk_no_exif': '不写入EXIF信息|Do not write EXIF data|EXIF 정보 쓰지 않기|EXIF 情報を書き込まない|No escribir datos EXIF|Não gravar dados EXIF|عدم كتابة معلومات EXIF',
    'chk_no_gps': '不写入位置信息|Do not write location data|위치 정보 쓰지 않기|位置情報を書き込まない|No escribir datos de ubicación|Não gravar dados de localização|عدم كتابة معلومات الموقع',
    'ns_n': '北纬 (N)|North (N)|북위 (N)|北緯 (N)|Norte (N)|Norte (N)|شمال (N)',
    'ns_s': '南纬 (S)|South (S)|남위 (S)|南緯 (S)|Sur (S)|Sul (S)|جنوب (S)',
    'ew_e': '东经 (E)|East (E)|동경 (E)|東経 (E)|Este (E)|Leste (E)|شرق (E)',
    'ew_w': '西经 (W)|West (W)|서경 (W)|西経 (W)|Oeste (W)|Oeste (W)|غرب (W)',
    'fmt_jpg': 'JPG (有损, 支持 EXIF)|JPG (lossy, EXIF)|JPG (손실, EXIF 지원)|JPG (非可逆, EXIF 対応)|JPG (con pérdida, EXIF)|JPG (com perdas, EXIF)|JPG (فقدان، يدعم EXIF)',
    'fmt_png': 'PNG (无损, eXIf)|PNG (lossless, eXIf)|PNG (무손실, eXIf)|PNG (可逆, eXIf)|PNG (sin pérdida, eXIf)|PNG (sem perdas, eXIf)|PNG (بدون فقدان، eXIf)',
    'quality_lossless': '无损 · 压缩 {c}/9|Lossless · compression {c}/9|무손실 · 압축 {c}/9|可逆 · 圧縮 {c}/9|Sin pérdida · compresión {c}/9|Sem perdas · compressão {c}/9|بدون فقدان · ضغط {c}/9',
    'quality_jpeg': '{q} (越高越清晰)|{q} (higher = sharper)|{q} (높을수록 선명)|{q} (高いほど鮮明)|{q} (mayor = más nítido)|{q} (maior = mais nítido)|{q} (كلما زاد كان أوضح)',
    # ---- 状态栏 / 信息 ----
    'ready_status': '就绪 · 空格播放/暂停, ←/→ 逐帧, E 导出当前帧, Delete 移除列表项|Ready · Space play/pause, ←/→ frame step, E export, Delete remove item|준비 · Space 재생/일시정지, ←/→ 프레임, E 내보내기, Delete 삭제|準備 · Space 再生/一時停止, ←/→ コマ送り, E 書き出し, Delete 削除|Listo · Espacio reproducir/pausar, ←/→ fotograma, E exportar, Supr quitar| pronto · Espaço reproduzir/pausar, ←/→ quadro, E exportar, Delete remover|جاهز · مسافة تشغيل/إيقاف، ←/→ إطار، E تصدير، Delete إزالة',
    'name_preview_idle': '—  (原始文件名_mmsstt, mm 分钟 / ss 秒 / tt 毫秒两位=10ms)|—  (originalname_mmsstt, mm min / ss sec / tt 10ms)|—  (원본파일_mmsstt, mm 분 / ss 초 / tt 10ms)|—  (元ファイル名_mmsstt, mm 分 / ss 秒 / tt 10ms)|—  (nombreoriginal_mmsstt, mm min / ss seg / tt 10ms)|—  (nomeoriginal_mmsstt, mm min / ss seg / tt 10ms)|—  (الاسمالأصلي_mmsstt، mm دقيقة / ss ثانية / tt 10ms)',
    'info_none': '当前帧 SRT 信息: 未加载字幕或无可匹配区段|Current frame SRT info: no subtitle loaded or no matching cue|현재 프레임 SRT 정보: 자막 없음 또는 일치 구간 없음|現在のフレーム SRT 情報: 字幕なし／一致する区間なし|Info SRT del fotograma: sin subtítulos o sin segmento|Info SRT do quadro: sem legenda ou sem trecho|معلومات SRT للإطار: لا ترجمة أو لا مقطع مطابق',
    'info_fmt': '当前帧 {t} · 帧号 {idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · 拍摄时间 {dt} · {params}|Frame {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · shot at {dt} · {params}|프레임 {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · 촬영 {dt} · {params}|フレーム {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · 撮影 {dt} · {params}|Fotograma {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · captura {dt} · {params}|Quadro {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · captura {dt} · {params}|الإطار {t} · #{idx} · SRT [{cue}] · latitude {lat} · longitude {lon} · التقطت {dt} · {params}',
    'status_loaded': '已加载 {name} {w}x{h} @ {fps:.2f}fps, {n} 帧 · 硬件解码 {hw} · 显示降采样至 {dw}x{dh}{srt}|Loaded {name} {w}x{h} @ {fps:.2f}fps, {n} frames · HW decode {hw} · display {dw}x{dh}{srt}|{name} {w}x{h} @ {fps:.2f}fps, {n} 프레임 로드 · 하드웨어 디코딩 {hw} · 표시 {dw}x{dh}{srt}|{name} {w}x{h} @ {fps:.2f}fps, {n} フレーム読込 · HW デコード {hw} · 表示 {dw}x{dh}{srt}|Cargado {name} {w}x{h} @ {fps:.2f}fps, {n} fotogramas · decod. HW {hw} · pantalla {dw}x{dh}{srt}|Carregado {name} {w}x{h} @ {fps:.2f}fps, {n} quadros · decod. HW {hw} · exibição {dw}x{dh}{srt}|تم تحميل {name} {w}x{h} @ {fps:.2f}fps، {n} إطار · فك تشفير HW {hw} · العرض {dw}x{dh}{srt}',
    'hw_on': '开启|On|켜짐|オン|Activada|Ativada|مفعل',
    'hw_off': '关闭(软件解码)|Off (software)|꺼짐(소프트웨어)|オフ(ソフトウェア)|Desactivada (software)|Desativada (software)|معطل (برمجي)',
    'no_srt': ' · 未找到同名 SRT| · no matching SRT| · 같은 이름의 SRT 없음| · 同名 SRT なし| · sin SRT coincidente| · sem SRT correspondente| · لا يوجد SRT مطابق',
    'status_srt': 'SRT 已加载: {a} 个时间段, {b} 个含经纬度, {c} 个含拍摄参数|SRT loaded: {a} cues, {b} with coordinates, {c} with camera params|SRT 로드: {a} 구간, {b} 좌표 포함, {c} 촬영 파라미터 포함|SRT 読込: {a} 区間, {b} 座標あり, {c} 撮影パラメータあり|SRT cargado: {a} segmentos, {b} con coordenadas, {c} con parámetros|SRT carregado: {a} trechos, {b} com coordenadas, {c} com parâmetros|تم تحميل SRT: {a} مقاطع، {b} بإحداثيات، {c} بمعلمات الكاميرا',
    'status_added': '已加入 {n} 个视频{srt}|Added {n} video(s){srt}|비디오 {n}개 추가{srt}|動画 {n} 件追加{srt}|Se añadieron {n} vídeo(s){srt}|Adicionados {n} vídeo(s){srt}|تمت إضافة {n} ملف فيديو{srt}',
    'status_srt_from_drop': ' · 已加载字幕 {name}| · subtitle loaded: {name}| · 자막 로드: {name}| · 字幕読込: {name}| · subtítulo cargado: {name}| · legenda carregada: {name}| · تم تحميل الترجمة: {name}',
    'status_ended': '播放结束|Playback ended|재생 종료|再生終了|Reproducción finalizada|Reprodução concluída|انتهى التشغيل',
    'status_warn_fps': '警告: 无法读取帧率, 按 25 fps 处理|Warning: FPS unavailable, assuming 25 fps|경고: FPS 를 읽을 수 없어 25 fps 로 처리|警告: FPS を取得できず 25 fps として処理|Advertencia: FPS no disponible, se asume 25 fps|Aviso: FPS indisponível, assumindo 25 fps|تحذير: تعذر قراءة FPS، سيُفترض 25 إطارًا',
    'status_exported': '已导出 {path} · {ext} 质量 {q} · {bits}|Exported {path} · {ext} quality {q} · {bits}|내보냄 {path} · {ext} 품질 {q} · {bits}|書き出し {path} · {ext} 品質 {q} · {bits}|Exportado {path} · {ext} calidad {q} · {bits}|Exportado {path} · {ext} qualidade {q} · {bits}|تم التصدير {path} · {ext} الجودة {q} · {bits}',
    'no_exif_info': '无 EXIF 信息|no EXIF info|EXIF 정보 없음|EXIF 情報なし|sin info EXIF|sem info EXIF|لا توجد معلومات EXIF',
    'copy_label': '版权 {c}|Copyright {c}|저작권 {c}|著作権 {c}|Copyright {c}|Copyright {c}|حقوق النشر {c}',
    'bits_gps': '纬度 {lat}° {ns} 经度 {lon}° {ew}|Lat {lat}° {ns} Lon {lon}° {ew}|위도 {lat}° {ns} 경도 {lon}° {ew}|緯度 {lat}° {ns} 経度 {lon}° {ew}|Lat {lat}° {ns} Lon {lon}° {ew}|Lat {lat}° {ns} Lon {lon}° {ew}|خط العرض {lat}° {ns} خط الطول {lon}° {ew}',
    'bits_shot': '拍摄时间 {dt}|Shot at {dt}|촬영 {dt}|撮影 {dt}|Captura {dt}|Captura {dt}|التقطت {dt}',
    'bits_no_exif': '已跳过 EXIF|EXIF skipped|EXIF 생략|EXIF をスキップ|EXIF omitido|EXIF ignorado|تم تخطي EXIF',
    'bits_no_gps': '已跳过位置信息|Location skipped|위치 정보 생략|位置情報をスキップ|Ubicación omitida|Localização ignorada|تم تخطي الموقع',
    'title_suffix': '帧导出与 GPS/拍摄参数写入|Frame Export with GPS & Camera EXIF|GPS·촬영 EXIF 프레임 내보내기|GPS・撮影 EXIF フレーム書き出し|Exportación con EXIF GPS y cámara|Exportação com EXIF GPS e câmera|تصدير الإطارات مع GPS و EXIF',
    # ---- 消息框 ----
    'title_error': '错误|Error|오류|エラー|Error|Erro|خطأ',
    'title_warning': '警告|Warning|경고|警告|Advertencia|Aviso|تحذير',
    'title_info': '提示|Info|알림|お知らせ|Información|Informação|معلومات',
    'msg_no_video': '请先加载 MOV 视频。|Please load a MOV video first.|먼저 MOV 비디오를 로드하세요。|先に MOV 動画を読み込んでください。|Cargue primero un vídeo MOV.|Carregue um vídeo MOV primeiro.|يرجى تحميل فيديو MOV أولاً。',
    'msg_export_first': '请先加载视频并暂停在要导出的帧。|Load a video and pause on the frame to export.|비디오를 로드하고 내보낼 프레임에서 정지하세요。|動画を読み込み、書き出すフレームで一時停止してください。|Cargue un vídeo y pause en el fotograma a exportar.|Carregue um vídeo e pause no quadro a exportar.|حمّل الفيديو وأوقفه عند الإطار المطلوب تصديره。',
    'msg_set_out_dir': '请先设置输出图片的位置。|Please set the output folder.|출력 폴더를 지정하세요。|出力先を指定してください。|Indique la carpeta de salida.|Defina a pasta de saída.|يرجى تحديد مجلد الإخراج。',
    'msg_open_fail': '无法打开视频文件:\n{path}\n\n请确认编码受支持。|Cannot open video:\n{path}\n\nCheck that the codec is supported.|비디오를 열 수 없습니다:\n{path}\n\n코덱을 확인하세요。|動画を開けません:\n{path}\n\nコーデックを確認してください。|No se puede abrir el vídeo:\n{path}\n\nCompruebe el códec.|Não é possível abrir o vídeo:\n{path}\n\nVerifique o codec.|تعذر فتح الفيديو:\n{path}\n\nتحقق من الترميز。',
    'msg_no_frames': '该视频无法读取总帧数, 进度条与 SRT 时间匹配可能不准确。|Cannot read the frame count; seeking and SRT matching may be inaccurate.|총 프레임 수를 읽을 수 없어 탐색과 SRT 매칭이 부정확할 수 있습니다。|総フレーム数を取得できません。シークと SRT 照合が不正確な場合があります。|No se puede leer el número de fotogramas; la búsqueda y el SRT pueden ser inexactos.|Não é possível ler o número de quadros; a busca e o SRT podem ser imprecisos.|تعذر قراءة عدد الإطارات؛ قد يكون التنقل ومطابقة SRT غير دقيقين。',
    'msg_srt_fail': '读取 SRT 失败:\n{e}|Failed to read SRT:\n{e}|SRT 읽기 실패:\n{e}|SRT 読み込み失敗:\n{e}|Error al leer SRT:\n{e}|Falha ao ler SRT:\n{e}|فشل قراءة SRT:\n{e}',
    'msg_dir_fail': '无法创建输出文件夹:\n{e}|Cannot create output folder:\n{e}|출력 폴더를 만들 수 없습니다:\n{e}|出力先を作成できません:\n{e}|No se puede crear la carpeta de salida:\n{e}|Não é possível criar a pasta de saída:\n{e}|تعذر إنشاء مجلد الإخراج:\n{e}',
    'msg_no_srt_info': '当前帧对应的 SRT 区段中没有读到经纬度或拍摄参数。\n是否仍要导出 {ext}(不含 EXIF 信息)?|No coordinates or camera params found in the SRT cue for this frame.\nExport {ext} anyway (without EXIF)?|현재 프레임 SRT 구간에 좌표/촬영 파라미터가 없습니다.\n그래도 {ext} 로 내보낼까요 (EXIF 없음)?|このフレームの SRT 区間に座標・撮影パラメータがありません。\nEXIF なしで {ext} を書き出しますか?|No hay coordenadas ni parámetros en el segmento SRT de este fotograma.\n¿Exportar {ext} de todos modos (sin EXIF)?|Sem coordenadas ou parâmetros no trecho SRT deste quadro.\nExportar {ext} assim mesmo (sem EXIF)?|لا توجد إحداثيات أو معلمات في مقطع SRT لهذا الإطار.\nهل تريد تصدير {ext} على أي حال (بدون EXIF)؟',
    'title_no_srt_info': '未找到 SRT 信息|No SRT Info|SRT 정보 없음|SRT 情報なし|Sin info SRT|Sem info SRT|لا توجد معلومات SRT',
    'msg_full_frame_fail': '无法按原始分辨率读取当前帧。|Cannot read the current frame at full resolution.|원본 해상도로 현재 프레임을 읽을 수 없습니다。|現在のフレームを元の解像度で読み込めません。|No se puede leer el fotograma a resolución completa.|Não é possível ler o quadro na resolução original.|تعذر قراءة الإطار بالدقة الأصلية。',
    'msg_export_fail': '导出失败:\n{e}|Export failed:\n{e}|내보내기 실패:\n{e}|書き出し失敗:\n{e}|Error al exportar:\n{e}|Falha ao exportar:\n{e}|فشل التصدير:\n{e}',
    'msg_decoder_fail': '解码线程无法打开视频:\n{path}|Decoder thread cannot open video:\n{path}|디코더 스레드가 비디오를 열 수 없습니다:\n{path}|デコードスレッドが動画を開けません:\n{path}|El hilo de decodificación no puede abrir el vídeo:\n{path}|O thread de decodificação não pode abrir o vídeo:\n{path}|تعذر على خيط فك التشفير فتح الفيديو:\n{path}',
    'dlg_mov_title': '选择 MOV/MP4 视频(可多选)|Select MOV/MP4 Videos (multiple)|MOV/MP4 비디오 선택(다중)|MOV/MP4 動画を選択(複数可)|Seleccionar vídeos MOV/MP4|Selecionar vídeos MOV/MP4|اختيار فيديوهات MOV/MP4',
    'dlg_files_title': '选择视频文件(可多选)|Select Video Files (multiple)|비디오 파일 선택(다중)|動画ファイルを選択(複数可)|Seleccionar archivos de vídeo|Selecionar arquivos de vídeo|اختيار ملفات الفيديو',
    'dlg_folder_title': '选择要添加的文件夹|Select Folder to Add|추가할 폴더 선택|追加するフォルダーを選択|Seleccionar carpeta a añadir|Selecionar pasta a adicionar|اختيار مجلد لإضافته',
    'dlg_srt_title': '选择 SRT 字幕|Select SRT Subtitle|SRT 자막 선택|SRT 字幕を選択|Seleccionar subtítulo SRT|Selecionar legenda SRT|اختيار ترجمة SRT',
    'dlg_out_title': '选择图片输出文件夹|Select Output Folder|출력 폴더 선택|出力先フォルダーを選択|Seleccionar carpeta de salida|Selecionar pasta de saída|اختيار مجلد الإخراج',
    'filter_mov': 'MOV/MP4 视频 (*.mov *.MOV *.mp4 *.MP4)|MOV/MP4 Video (*.mov *.MOV *.mp4 *.MP4)|MOV/MP4 비디오 (*.mov *.MOV *.mp4 *.MP4)|MOV/MP4 動画 (*.mov *.MOV *.mp4 *.MP4)|Vídeo MOV/MP4 (*.mov *.MOV *.mp4 *.MP4)|Vídeo MOV/MP4 (*.mov *.MOV *.mp4 *.MP4)|فيديو MOV/MP4 (*.mov *.MOV *.mp4 *.MP4)',
    'filter_videos': '视频文件 (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|Video files (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|비디오 파일 (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|動画ファイル (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|Archivos de vídeo (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|Arquivos de vídeo (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)|ملفات الفيديو (*.mov *.MOV *.mp4 *.m4v *.avi *.mkv)',
    'filter_srt': 'SRT 字幕 (*.srt *.SRT)|SRT Subtitle (*.srt *.SRT)|SRT 자막 (*.srt *.SRT)|SRT 字幕 (*.srt *.SRT)|Subtítulo SRT (*.srt *.SRT)|Legenda SRT (*.srt *.SRT)|ترجمة SRT (*.srt *.SRT)',
    'filter_all': '所有文件 (*)|All files (*)|모든 파일 (*)|すべてのファイル (*)|Todos los archivos (*)|Todos os arquivos (*)|كل الملفات (*)',
    # ---- 对话框 ----
    'dlg_author_title': '作者信息|About the Author|작가 정보|作者情報|Información del autor|Sobre o autor|معلومات المؤلف',
    'author_name': '初晓璐（Xiaolu Chu）|Xiaolu Chu (初晓璐)|초샤오루 (Xiaolu Chu)|初暁璐（Xiaolu Chu）|Xiaolu Chu (初晓璐)|Xiaolu Chu (初晓璐)|شياولو تشو (Xiaolu Chu)',
    'author_role': 'Getty Images 摄影师，越野爱好者，中国双语导游。|Getty Images photographer, off-road enthusiast, bilingual tour guide in China.|Getty Images 사진가, 오프로드 애호가, 중국 이중 언어 가이드。|Getty Images 写真家、オフロード愛好家、中国のバイリンガルガイド。|Fotógrafo de Getty Images, entusiasta del todoterreno, guía bilingüe en China.|Fotógrafo da Getty Images, entusiasta off-road, guia bilíngue na China.|مصور في Getty Images، من محبي الطرق الوعرة، مرشد ثنائي اللغة في الصين。',
    'section_contact': '联系方式|Contact|연락처|連絡先|Contacto|Contato|التواصل',
    'label_email': '邮箱|Email|이메일|メール|Correo|E-mail|البريد الإلكتروني',
    'label_website': '网站|Website|웹사이트|ウェブサイト|Sitio web|Site|الموقع',
    'label_ins': 'INS|Instagram|INS|INS|INS|INS|INS',
    'label_x': 'X|X|X|X|X|X|X',
    'dlg_language_title': '切换语言|Switch Language|언어 전환|言語の切り替え|Cambiar idioma|Mudar idioma|تغيير اللغة',
    'dlg_language_desc': '选择界面语言：|Choose interface language:|인터페이스 언어 선택:|インターフェース言語を選択:|Elija el idioma de la interfaz:|Escolha o idioma da interface:|اختر لغة الواجهة:',
    'btn_ok': '确定|OK|확인|OK|Aceptar|OK|موافق',
    'btn_cancel': '取消|Cancel|취소|キャンセル|Cancelar|Cancelar|إلغاء',
    'status_lang': '界面语言已切换为 {name}|Interface language: {name}|인터페이스 언어: {name}|インターフェース言語: {name}|Idioma de interfaz: {name}|Idioma da interface: {name}|لغة الواجهة: {name}',
    'dlg_donate_title': '打赏信息|Buy me a coffee|후원 정보|作者支援|Apoyar al autor|Apoiar o autor|دعم المؤلف',
    'donate_tip': '如果你觉得这个软件好用，可以给作者打赏一点|If you find this software useful, consider a small tip to the author|이 소프트웨어가 유용하다면 작가에게 작은 후원을|このソフトが役に立ったら、作者に少しご支援を|Si este programa le resulta útil, puede hacer una pequeña donación al autor|Se este software foi útil, considere uma pequena doação ao autor|إذا وجدت هذا البرنامج مفيدًا، يمكنك تقديم دعم بسيط للمؤلف',
    'label_alipay': '支付宝|Alipay|알리페이|Alipay|Alipay|Alipay|أليباي',
    'label_paypal': 'PayPal|PayPal|PayPal|PayPal|PayPal|PayPal|PayPal',
    # ---- 打赏二维码 ----
    'donate_kofi': '打赏到 Ko-Fi|Tip via Ko-Fi|Ko-Fi 로 후원하기|Ko-Fi で支援する|Apoyar por Ko-Fi|Apoiar via Ko-Fi|دعم عبر Ko-Fi',
    'donate_alipay_qr': '打赏到 支付宝|Tip via Alipay|알리페이로 후원하기|Alipay で支援する|Apoyar por Alipay|Apoiar via Alipay|دعم عبر أليباي',
    'donate_qr_missing': '未找到 {name}|{name} not found|{name} 없음|{name} が見つかりません|No se encontró {name}|{name} não encontrado|لم يتم العثور على {name}',
    # ---- 如何获得大疆无人机字幕 ----
    'menu_srt_help': '如何获得大疆无人机字幕|How to Get DJI Drone Subtitles|DJI 드론 자막 얻는 법|DJI ドローンの字幕を取得する方法|Cómo obtener subtítulos de drones DJI|Como obter legendas de drones DJI|كيفية الحصول على ترجمات طائرات DJI',
    'dlg_srt_help_title': '如何获得大疆无人机字幕|How to Get DJI Drone Subtitles|DJI 드론 자막 얻는 법|DJI ドローンの字幕を取得する方法|Cómo obtener subtítulos de drones DJI|Como obter legendas de drones DJI|كيفية الحصول على ترجمات طائرات DJI',
    'srt_help_desc': '按以下步骤在 DJI FLY 中开启视频字幕|Follow these steps to enable video subtitles in DJI FLY|DJI FLY에서 다음 순서로 비디오 자막을 켜세요|DJI FLY で次の手順に従って動画字幕を有効にします|Sigue estos pasos para activar los subtítulos de vídeo en DJI FLY|Siga estes passos para ativar as legendas de vídeo no DJI FLY|اتبع هذه الخطوات لتفعيل ترجمات الفيديو في DJI FLY',
    'srt_step1': '第一步 在大疆的DJI FLY里进入飞行界面|Step 1: Open DJI FLY and enter the flight interface|1단계 DJI FLY에서 비행 화면으로 들어가기|ステップ1 DJI FLY で飛行画面に入る|Paso 1: Abre DJI FLY y entra en la interfaz de vuelo|Passo 1: Abra o DJI FLY e entre na interface de voo|الخطوة ١: افتح DJI FLY وادخل إلى واجهة الطيران',
    'srt_step2': '第二步 把拍摄模式切换为视频拍摄|Step 2: Switch the shooting mode to Video|2단계 촬영 모드를 비디오로 전환|ステップ2 撮影モードを動画に切り替える|Paso 2: Cambia el modo de grabación a Vídeo|Passo 2: Mude o modo de captura para Vídeo|الخطوة ٢: بدّل وضع التصوير إلى الفيديو',
    'srt_step3': '第三步 点屏幕右上角的"..."|Step 3: Tap "..." in the top-right corner|3단계 화면 오른쪽 위의 "..." 누르기|ステップ3 画面右上の「…」をタップ|Paso 3: Toca "..." en la esquina superior derecha|Passo 3: Toque em "..." no canto superior direito|الخطوة ٣: اضغط "..." في الزاوية العلوية اليمنى',
    'srt_step4': '第四步 选中"拍摄"界面（英文版为Camera界面）|Step 4: Open the "Camera" tab|4단계 "촬영" 화면 선택 (영문판 Camera)|ステップ4「撮影」画面を選択（英語版は Camera）|Paso 4: Abre la pestaña "Cámara" (Camera en inglés)|Passo 4: Abra a aba "Câmera" (Camera em inglés)|الخطوة ٤: اختر واجهة "التصوير" (Camera في النسخة الإنجليزية)',
    'srt_step5': '第五步 打开"视频字幕"（英文版为Video Subtitles选项）|Step 5: Turn on "Video Subtitles"|5단계 "비디오 자막" 켜기 (영문판 Video Subtitles)|ステップ5「動画字幕」をオン（英語版は Video Subtitles）|Paso 5: Activa "Subtítulos de vídeo" (Video Subtitles en inglés)|Passo 5: Ative "Legendas de vídeo" (Video Subtitles em inglés)|الخطوة ٥: فعّل "ترجمات الفيديو" (Video Subtitles في النسخة الإنجليزية)',
    'srt_help_result': '在拍摄视频后，就会多出一个与视频同名的.srt字幕文件|After recording, an .srt subtitle file with the same name as the video will be created|촬영 후 영상과 같은 이름의 .srt 자막 파일이 생깁니다|撮影後、動画と同名の .srt 字幕ファイルが作成されます|Después de grabar, se creará un archivo .srt con el mismo nombre que el vídeo|Após a gravação, será criado um arquivo .srt com o mesmo nome do vídeo|بعد التصوير، سيظهر ملف .srt بنفس اسم الفيديو',
    'srt_help_img_cap': 'DJI FLY 中的视频字幕设置示意|DJI FLY video subtitle setting|DJI FLY 비디오 자막 설정 화면|DJI FLY の動画字幕設定画面|Ajuste de subtítulos de vídeo en DJI FLY|Configuração de legendas de vídeo no DJI FLY|إعداد ترجمات الفيديو في DJI FLY',
    # ---- 软件功能介绍 ----
    'dlg_software_title': '软件功能介绍|About This Software|소프트웨어 기능 소개|ソフトウェアについて|Acerca de este software|Sobre este software|حول هذا البرنامج',
    'software_feature_head': '主要功能|Main Features|주요 기능|主な機能|Funciones principales|Principais recursos|الميزات الرئيسية',
    'software_feature1': '截取大疆无人机拍摄视频中的单帧画面|Extract a single frame from a DJI drone video|DJI 드론 영상에서 한 프레임 추출|DJI ドローン動画から 1 フレームを切り出す|Extraer un fotograma de un vídeo de dron DJI|Extrair um quadro de um vídeo de drone DJI|استخراج إطار واحد من فيديو طائرة DJI',
    'software_feature2': '把相应视频字幕文件中的EXIF信息和位置信息写入截取的画面|Write the EXIF and location data from the matching subtitle file into the extracted frame|해당 자막 파일의 EXIF 및 위치 정보를 추출한 프레임에 기록|対応する字幕ファイルの EXIF 情報と位置情報を切り出したフレームに書き込む|Escribir los datos EXIF y de ubicación del archivo de subtítulos en el fotograma|Gravar os dados EXIF e de localização do arquivo de legendas no quadro|كتابة معلومات EXIF والموقع من ملف الترجمة في الإطار المستخرج',
    'software_feature3': '把截取的画面生成为JPG或PNG的照片|Save the extracted frame as a JPG or PNG photo|추출한 프레임을 JPG 또는 PNG 사진으로 저장|切り出したフレームを JPG または PNG 写真として保存|Guardar el fotograma como foto JPG o PNG|Salvar o quadro como foto JPG ou PNG|حفظ الإطار المستخرج كصورة JPG أو PNG',
    'software_feature4': '根据字幕中的GPS位置和时间码，导出KML或GPX飞行轨迹|Export the GPS positions and timecodes from the subtitle as a KML or GPX flight track|자막의 GPS 위치와 타임코드로 KML 또는 GPX 비행 경로 내보내기|字幕の GPS 位置とタイムコードから KML / GPX 飛行軌跡を書き出す|Exportar la ruta de vuelo KML o GPX a partir de las posiciones GPS y códigos de tiempo de los subtítulos|Exportar a trilha de voo KML ou GPX a partir das posições GPS e códigos de tempo das legendas|تصدير مسار الرحلة KML أو GPX من مواقع GPS ورموز الوقت في الترجمة',
    'software_why_head': '为什么会有这个软件？|Why This Software?|이 소프트웨어를 만든 이유|なぜこのソフトが必要なのか|¿Por qué existe este software?|Por que este software existe?|لماذا هذا البرنامج؟',
    'software_why_text': '因为大疆无人机拍摄的视频分辨率越来越高，完全可以使用视频抽帧生成高分辨率的照片，这样拍视频时就不需要单独拍摄照片，节省飞机电池、增加飞行时间。|DJI drone video resolution keeps increasing, so frames extracted from video can serve as high-resolution photos. You no longer need to shoot separate photos while filming, saving battery and extending flight time.|DJI 드론 영상 해상도가 점점 높아져 영상에서 추출한 프레임을 고해상도 사진으로 쓸 수 있습니다. 촬영 중 사진을 따로 찍지 않아도 되어 배터리를 아끼고 비행 시간을 늘립니다.|DJI ドローンの動画は高解像度化しているため、動画から抽出したフレームを高解像度写真として使えます。撮影中に別途写真を撮る必要がなく、バッテリーを節約し飛行時間を延ばせます。|La resolución de los vídeos de drones DJI es cada vez mayor, por lo que los fotogramas extraídos pueden usarse como fotos de alta resolución. No necesita tomar fotos por separado, ahorrando batería y aumentando el tiempo de vuelo.|A resolução dos vídeos de drones DJI aumenta cada vez mais, permitindo usar quadros extraídos como fotos de alta resolução. Não é preciso tirar fotos separadas, economizando bateria e aumentando o tempo de voo.|ترتفع دقة فيديوهات طائرات DJI باستمرار، لذا يمكن استخدام الإطارات المستخرجة كصور عالية الدقة. لن تحتاج إلى التقاط صور منفصلة أثناء التصوير، مما يوفر البطارية ويزيد زمن الطيران.',
    # ---- GPS 轨迹导出 (KML / GPX) ----
    'act_export_track': '导出 GPS 轨迹…|Export GPS Track…|GPS 경로 내보내기…|GPS 軌跡を書き出し…|Exportar ruta GPS…|Exportar trilha GPS…|تصدير مسار GPS…',
    'dlg_track_title': '导出 GPS 轨迹 (KML / GPX)|Export GPS Track (KML / GPX)|GPS 경로 내보내기 (KML / GPX)|GPS 軌跡の書き出し (KML / GPX)|Exportar ruta GPS (KML / GPX)|Exportar trilha GPS (KML / GPX)|تصدير مسار GPS (KML / GPX)',
    'track_desc': '把字幕文件中的 GPS 坐标点与时间码导出为 KML 或 GPX 轨迹文件，可在 Google Earth、奥维地图、GPS 设备中打开。|Export the GPS coordinates and timecodes from the subtitle file as a KML or GPX track for Google Earth, maps and GPS devices.|자막 파일의 GPS 좌표와 타임코드를 KML 또는 GPX 궤적으로 내보냅니다. Google Earth, 지도 앱, GPS 기기에서 열 수 있습니다.|字幕ファイルの GPS 座標とタイムコードを KML / GPX 軌跡として書き出します。Google Earth や地図ソフト、GPS 機器で開けます。|Exporta las coordenadas GPS y los códigos de tiempo del archivo de subtítulos como una ruta KML o GPX para Google Earth, mapas y dispositivos GPS.|Exporta as coordenadas GPS e os códigos de tempo do arquivo de legendas como uma trilha KML ou GPX para Google Earth, mapas e aparelhos GPS.|تصدير إحداثيات GPS ورموز الوقت من ملف الترجمة كمسار KML أو GPX لاستخدامه في Google Earth وبرامج الخرائط وأجهزة GPS.',
    'track_stat': '字幕共 {a} 条，其中 {b} 个含 GPS 坐标点|{a} subtitle cues, {b} with GPS coordinates|자막 {a}개, GPS 좌표 포함 {b}개|字幕 {a} 件、GPS 座標あり {b} 件|{a} líneas de subtítulos, {b} con coordenadas GPS|{a} linhas de legenda, {b} com coordenadas GPS|{a} سطر ترجمة، {b} منها بإحداثيات GPS',
    'track_range': '时间码范围 {s} — {e}|Timecode range {s} — {e}|타임코드 범위 {s} — {e}|タイムコード範囲 {s} — {e}|Rango de tiempo {s} — {e}|Intervalo de tempo {s} — {e}|نطاق التوقيت {s} — {e}',
    'track_time_abs': '含 GPS 拍摄时间 (UTC)，已写入轨迹时间|GPS recording time (UTC) available; saved with the track|GPS 촬영 시간(UTC) 포함, 경로에 시간 정보 기록|GPS 撮影時刻 (UTC) あり、軌跡に時間情報を記録|Incluye hora de grabación GPS (UTC); guardada con la ruta|Inclui horário de gravação GPS (UTC); salvo com a trilha|يتضمن وقت التسجيل GPS (UTC) ومحفوظ مع المسار',
    'track_time_rel': '仅含 SRT 时间码，已写入轨迹描述|Only SRT timecodes available; saved in the track description|SRT 타임코드만 있음, 경로 설명에 기록|SRT タイムコードのみ、軌跡の説明に記録|Solo códigos de tiempo SRT; guardados en la descripción de la ruta|Apenas códigos de tempo SRT; salvos na descrição da trilha|رموز وقت SRT فقط، محفوظة في وصف المسار',
    'track_fmt': '文件格式|File Format|파일 형식|ファイル形式|Formato de archivo|Formato de arquivo|صيغة الملف',
    'track_fmt_kml': 'KML（Google Earth / 地图）|KML (Google Earth / Maps)|KML (Google Earth / 지도)|KML（Google Earth / 地図）|KML (Google Earth / Mapas)|KML (Google Earth / Mapas)|KML (Google Earth / الخرائط)',
    'track_fmt_gpx': 'GPX（GPS 设备 / 轨迹软件）|GPX (GPS devices / track apps)|GPX (GPS 기기 / 경로 앱)|GPX（GPS 機器 / 軌跡アプリ）|GPX (dispositivos GPS / apps de rutas)|GPX (aparelhos GPS / apps de trilha)|GPX (أجهزة GPS / تطبيقات المسارات)',
    'track_out': '保存文件|Save To|저장 파일|保存先|Guardar en|Salvar em|حفظ في',
    'track_btn_export': '导出轨迹|Export Track|경로 내보내기|軌跡を書き出す|Exportar ruta|Exportar trilha|تصدير المسار',
    'track_no_srt': '未加载字幕文件，请先加载带同名 SRT 的视频。|No subtitle file loaded. Please load a video with its matching SRT first.|자막 파일이 없습니다. 같은 이름의 SRT가 있는 영상을 먼저 불러오세요.|字幕ファイルが未読み込みです。同名の SRT がある動画を先に読み込んでください。|No hay archivo de subtítulos cargado. Cargue primero un vídeo con su SRT correspondiente.|Nenhum arquivo de legendas carregado. Carregue primeiro um vídeo com seu SRT correspondente.|لم يتم تحميل ملف الترجمة، حمّل أولًا فيديو مع ملف SRT matching.',
    'track_no_points': '字幕中没有找到带经纬度的 GPS 坐标点。|No GPS coordinates found in the subtitle file.|자막에서 위경도 좌표를 찾지 못했습니다.|字幕ファイルに緯度経度の座標が見つかりません。|No se encontraron coordenadas GPS en el archivo de subtítulos.|Não foram encontradas coordenadas GPS no arquivo de legendas.|لم يتم العثور على إحداثيات GPS في ملف الترجمة.',
    'track_need_path': '请指定保存文件的路径。|Please choose a destination file.|저장할 파일 경로를 지정하세요.|保存先のファイルを指定してください。|Elija un archivo de destino.|Escolha um arquivo de destino.|اختر ملف الوجهة.',
    'track_ok': '已导出 {n} 个坐标点：{path}|Exported {n} GPS points to {path}|{n}개 좌표를 내보냈습니다: {path}|{n} 個の座標を書き出しました: {path}|Exportados {n} puntos GPS a {path}|{n} pontos GPS exportados para {path}|تم تصدير {n} نقطة إلى {path}',
    'track_fail': '轨迹导出失败：{e}|Track export failed: {e}|경로 내보내기 실패: {e}|軌跡の書き出しに失敗: {e}|Error al exportar la ruta: {e}|Falha ao exportar a trilha: {e}|فشل تصدير المسار: {e}',
    'track_filter': 'KML 文件 (*.kml);;GPX 文件 (*.gpx)|KML files (*.kml);;GPX files (*.gpx)|KML 파일 (*.kml);;GPX 파일 (*.gpx)|KML ファイル (*.kml);;GPX ファイル (*.gpx)|Archivos KML (*.kml);;Archivos GPX (*.gpx)|Arquivos KML (*.kml);;Arquivos GPX (*.gpx)|ملفات KML (*.kml);;ملفات GPX (*.gpx)',
    # ---- 主界面轨迹区块 / 打开所在位置 ----
    'group_track': '3 · 导出 GPS 轨迹|3 · Export GPS Track|3 · GPS 경로 내보내기|3 · GPS 軌跡の書き出し|3 · Exportar ruta GPS|3 · Exportar trilha GPS|٣ · تصدير مسار GPS',
    'btn_open_location': '打开文件所在位置|Open File Location|파일 위치 열기|ファイルの場所を開く|Abrir ubicación del archivo|Abrir local do arquivo|فتح موقع الملف',
    'loc_no_file': '列表中没有选中文件|No file selected in the list|목록에서 선택한 파일 없음|一覧でファイルが選択されていません|No hay ningún archivo seleccionado|Nenhum arquivo selecionado na lista|لم يتم تحديد ملف في القائمة',
    'loc_opened': '已打开所在文件夹：{d}|Opened folder: {d}|폴더를 열었습니다: {d}|フォルダーを開きました: {d}|Carpeta abierta: {d}|Pasta aberta: {d}|تم فتح المجلد: {d}',
    'track_path_ph': '留空则保存到视频所在文件夹|Leave empty to save next to the video|비워 두면 영상 폴더에 저장|空欄なら動画のフォルダーに保存|Vacío para guardar junto al vídeo|Vazio para salvar junto ao vídeo|اتركه فارغًا للحفظ بجانب الفيديو',
    'track_hemi_hint': '半球方向沿用上方「导出图片设置」|Hemisphere follows the Image Export settings above|남북·동서 방향은 위 이미지 내보내기 설정을 따름|半球は上の画像書き出し設定に従う|El hemisferio sigue los ajustes de exportación de imágenes|O hemisfério segue as configurações de exportação de imagens|يتبع نصف الكرة إعدادات تصدير الصور أعلاه',
}

TRANSLATIONS = {}
for _k, _v in RAW.items():
    _parts = _v.split('|')
    if len(_parts) != len(LANGS):
        raise ValueError(f'i18n key {_k} has {len(_parts)} translations, expected {len(LANGS)}')
    TRANSLATIONS[_k] = _parts

_LANG = DEFAULT_LANG


def set_language(lang):
    global _LANG
    if lang in LANGS:
        _LANG = lang


def current_language():
    return _LANG


def T(key, **kwargs):
    """取当前语言的译文, 支持 {占位符} 格式化。"""
    parts = TRANSLATIONS.get(key)
    if parts is None:
        return key
    text = parts[LANGS.index(_LANG)]
    try:
        return text.format(**kwargs) if kwargs else text
    except (KeyError, IndexError, ValueError):
        return text
